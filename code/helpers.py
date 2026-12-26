"""
helpers.py - shared functions used by every stage (loading the raw files,
alignment by publication date, models, evaluation).

Import from a notebook in code/:  import helpers as h
# AI disclosure: make_gp() and fit_gp() were implemented with help from Claude (Anthropic).

"""

from pathlib import Path

import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, DotProduct, WhiteKernel
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------- paths & constants
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "figures"

SEED = 42
ANNUAL = 252  # trading days per year
H = 21        # forecast horizon in trading days (about one month)
STEP = 5      # weeks between two rows with non-overlapping targets

HAR = ["har_d", "har_w", "har_m"]
MARKET = HAR + ["ovx", "vix"]
FULL = MARKET + ["inv_dev", "usd_chg21", "gpr"]

# Calendar boundaries of each period (inclusive). Rows whose target window ends
# after the period's last day are purged ("gap"), see 02_clean.ipynb.
SPLITS = {
    "train": ("2007-01-01", "2016-12-31"),
    "val": ("2017-01-01", "2019-12-31"),
    "test": ("2020-01-01", "2026-12-31"),
}


# ---------------------------------------------------------------- loaders
def load_fred(fname: str) -> pd.Series:
    """Read a FRED csv (observation_date, SERIES_ID) as a float Series.
    Missing days (holidays) stay as NaN; callers decide what to do with them."""
    df = pd.read_csv(RAW / fname, parse_dates=["observation_date"])
    s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s.index = pd.DatetimeIndex(df["observation_date"], name="date")
    s.name = df.columns[1]
    return s.sort_index()


def load_eia_inventories() -> pd.Series:
    """Weekly U.S. commercial crude stocks excl. SPR (thousand barrels), dated by
    the Friday that ends the report week."""
    df = pd.read_excel(RAW / "crude_inventories.xls", sheet_name="Data 1", skiprows=2)
    s = pd.Series(df.iloc[:, 1].astype(float).values,
                  index=pd.DatetimeIndex(pd.to_datetime(df.iloc[:, 0]), name="date"),
                  name="WCESTUS1")
    return s.sort_index()


def load_gpr() -> pd.DataFrame:
    """Daily Geopolitical Risk Index (Caldara & Iacoviello, 2022): headline and
    the acts / threats sub-indices."""
    df = pd.read_excel(RAW / "gpr_daily.xls")
    df["date"] = pd.to_datetime(df["date"])
    cols = ["GPRD", "GPRD_ACT", "GPRD_THREAT"]
    return df.set_index("date")[cols].astype(float).sort_index()


# EIA Weekly Petroleum Status Report: normally released on the Wednesday after the
# report week (week-ending Friday + 5 days). Known late releases (week end -> release):
# June 2022 server failure, week ending 17 Jun 2022 published together with the next
# week on 29 Jun 2022 (EIA press statements; S&P Global, 23 Jun 2022).
EIA_LATE_RELEASES = {"2022-06-17": "2022-06-29"}
# Found after the test was run: week ending 19 Dec 2025 came out on 29 Dec (investingLive, 29 Dec 2025).
# Used only in the post-test correction (03b), so the first test stays reproducible.
EIA_LATE_RELEASES_CORRECTED = {**EIA_LATE_RELEASES, "2025-12-19": "2025-12-29"}


def eia_release_dates(week_end, late=EIA_LATE_RELEASES) -> pd.DatetimeIndex:
    """Day each weekly EIA observation became public."""
    week_end = pd.DatetimeIndex(week_end)
    rel = pd.Series(week_end + pd.Timedelta(days=5), index=week_end)
    for wk, day in late.items():
        if pd.Timestamp(wk) in rel.index:
            rel[pd.Timestamp(wk)] = pd.Timestamp(day)
    return pd.DatetimeIndex(rel.values)


# ---------------------------------------------------------------- alignment
def asof(series: pd.Series, dates, lag_days: int = 0, max_stale_days: int = 6,
         return_obs_dates: bool = False):
    """Value of series that is known at each date in dates.

    Takes the last non-missing observation dated on or before (date - lag_days),
    and returns NaN if that observation is more than max_stale_days older than
    (date - lag_days). lag_days encodes publication delays (no look-ahead).
    """
    s = series.dropna().sort_index()
    left = pd.DataFrame({"date": pd.DatetimeIndex(dates)})
    left["key"] = left["date"] - pd.Timedelta(days=lag_days)
    right = pd.DataFrame({"key": s.index, "obs_date": s.index, "value": s.values})
    m = pd.merge_asof(left, right, on="key", direction="backward",
                      tolerance=pd.Timedelta(days=max_stale_days))
    idx = pd.DatetimeIndex(m["date"], name="date")
    values = pd.Series(m["value"].values, index=idx, name=series.name)
    if return_obs_dates:
        return values, pd.Series(m["obs_date"].values, index=idx)
    return values


def five_year_deviation(inv: pd.Series) -> pd.Series:
    """Percent deviation of each weekly stock level from the mean of the same ISO
    week in the previous five calendar years (uses past years only).
    ISO week 53 is treated as week 52."""
    df = inv.to_frame("level")
    iso = df.index.isocalendar()
    df["year"] = iso["year"].values
    df["week"] = iso["week"].clip(upper=52).values
    table = df.pivot_table(index="year", columns="week", values="level", aggfunc="mean")
    table = table.reindex(range(table.index.min(), table.index.max() + 1))
    avg5 = table.shift(1).rolling(5, min_periods=5).mean()  # years y-5 ... y-1
    avg5_long = avg5.stack().rename("avg5")
    df = df.join(avg5_long, on=["year", "week"])
    return (100 * (df["level"] / df["avg5"] - 1)).rename("inv_dev")


# ---------------------------------------------------------------- models
def fit_ols(est, new, cols):
    # forecast and (constant) residual std
    m = sm.OLS(est["y"], sm.add_constant(est[cols])).fit()
    return m.predict(sm.add_constant(new[cols], has_constant="add")), np.sqrt(m.resid.var())


def ridge_alpha(train, cols):
    # alpha from time-ordered CV inside train, 5 week gap
    search = GridSearchCV(make_pipeline(StandardScaler(), Ridge()),
                          {"ridge__alpha": np.logspace(-3, 3, 25)},
                          cv=TimeSeriesSplit(n_splits=5, gap=STEP), scoring="neg_mean_squared_error")
    search.fit(train[cols], train["y"])
    return search.best_params_["ridge__alpha"]


def fit_ridge(est, new, cols, alpha):
    m = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(est[cols], est["y"])
    s2 = (est["y"] - m.predict(est[cols])).var()
    return m.predict(new[cols]), np.sqrt(s2), m


def make_gp(n_inputs):
    kernel = (ConstantKernel(1.0) * RBF(length_scale=np.ones(n_inputs), length_scale_bounds=(1e-2, 1e3))
              + DotProduct(sigma_0=1.0) + WhiteKernel(noise_level=0.1))
    return GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=3, random_state=SEED)


def fit_gp(est, new, cols, step=1):
    """step=1: one GP on all weeks. step=5: five GPs on every 5th week, combined as a mixture.
    Also returns one row of diagnostics per fit, instead of printing the optimiser warnings."""
    scaler = StandardScaler().fit(est[cols])
    X_new = scaler.transform(new[cols])
    means, variances, info = [], [], []
    for k in range(step):
        sub = est.iloc[k::step]
        X = scaler.transform(sub[cols])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            gp = make_gp(len(cols)).fit(X, sub["y"])
        m, sd = gp.predict(X_new, return_std=True)
        means.append(m)
        variances.append(sd ** 2)
        noise = gp.kernel_.k2.noise_level
        info.append({"offset": k, "weeks": len(sub), "noise": noise,
                     "noise_at_bound": noise < 1.1e-5,
                     "train_rmse": np.sqrt(np.mean((sub["y"] - gp.predict(X)) ** 2)),
                     "warnings": len(caught),
                     **{"ls_" + c: v for c, v in zip(cols, gp.kernel_.k1.k1.k2.length_scale)}})
    if step == 1:
        return means[0], sd, pd.DataFrame(info)   # sd, not sqrt(sd**2): same digits as the first run
    means, variances = np.array(means), np.array(variances)
    mean = means.mean(axis=0)
    var = (variances + means ** 2).mean(axis=0) - mean ** 2   # within + between
    return mean, np.sqrt(var), pd.DataFrame(info)


def forecast_years(data, years, fit_predict, split="test"):
    # expanding window: every 1 January refit on weeks whose target has already ended
    parts = []
    for yr in years:
        start, end = pd.Timestamp(f"{yr}-01-01"), pd.Timestamp(f"{yr + 1}-01-01")
        new = data[(data.index >= start) & (data.index < end) & (data["split"] == split)]
        est = data[data["target_end"] < start]
        assert est["target_end"].max() < new["anchor_day"].min()
        parts.append(fit_predict(est, new))
    return pd.concat(parts)


# ---------------------------------------------------------------- evaluation

def load_panel():
    # weekly panel made by 02_clean.ipynb
    p = pd.read_csv(PROCESSED / "weekly_panel.csv", index_col="date",
                    parse_dates=["date", "anchor_day", "target_end"])
    return p


def vol_forecast(yhat, s2):
    # model works with log vol. if log RV = yhat + e with e ~ N(0, s2) then
    # E[RV^2] = exp(2*yhat + 2*s2), so the vol forecast for QLIKE is exp(yhat + s2)
    return np.exp(yhat + s2)


def qlike(rv, rv_hat):
    # QLIKE loss on variances (Patton 2011). rv and rv_hat are vols, not variances
    ratio = rv ** 2 / rv_hat ** 2
    return ratio - np.log(ratio) - 1


def scores(y, yhat, s2):
    # y, yhat in log vol. returns RMSE, MAE (log scale) and mean QLIKE
    err = y - yhat
    rv = np.exp(y)
    rv_hat = vol_forecast(yhat, s2)
    return {"RMSE": np.sqrt(np.mean(err ** 2)),
            "MAE": np.mean(np.abs(err)),
            "QLIKE": np.mean(qlike(rv, rv_hat))}


def interval_check(y, mean, std):
    lo, hi = mean - 1.96 * std, mean + 1.96 * std
    return {"coverage": ((y >= lo) & (y <= hi)).mean(), "avg width": np.mean(hi - lo)}


def qlike_losses(pred, m):
    return qlike(np.exp(pred["y"]), vol_forecast(pred[m], pred[m + "_std"] ** 2)).to_numpy()


def dm_test(loss_a, loss_b, lags=4):
    # Diebold-Mariano, H0: equal expected loss. positive stat = model b has the lower loss.
    # It is just a regression of the loss difference on a constant, with Newey-West errors
    # (overlapping targets), plus the Harvey-Leybourne-Newbold small sample correction.
    d = np.asarray(loss_a) - np.asarray(loss_b)
    T, hh = len(d), lags + 1
    reg = sm.OLS(d, np.ones(T)).fit(cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": False})
    dm = reg.tvalues[0] * np.sqrt((T + 1 - 2 * hh + hh * (hh - 1) / T) / T)
    p = 2 * (1 - stats.t.cdf(abs(dm), df=T - 1))
    return dm, p
