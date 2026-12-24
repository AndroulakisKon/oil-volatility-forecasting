# Forecasting Crude Oil Volatility: Do Implied Volatility, Fundamentals and Geopolitical Risk Beat the HAR Model?

Semester project, Advanced Data Analytics (HEC Lausanne, autumn 2026). Konstantinos Androulakis.

## Video

[Watch the 15-minute project presentation](https://drive.google.com/file/d/1417v5ZiScF6hBw6n4HJPI6pFKXMjdDRt/view?usp=drive_link)

**Question.** Can OVX, VIX, U.S. crude inventories, the U.S. dollar and geopolitical risk forecast next-month
realized volatility of crude oil (Brent) better than the standard HAR model? And can a Gaussian Process provide
reliable uncertainty around these forecasts?

**Short answer (test period 2020-2026).**

* HAR-X with OVX and VIX together had a lower QLIKE than HAR (0.385 vs 0.488, Diebold-Mariano p = 0.014).
  The evidence has limits: no significant difference on validation (p = 0.72), p = 0.11 after a Holm adjustment
  over eight comparisons, 73% of the gain in ten weeks, and p = 0.055 on WTI.
* With non-overlapping weeks the gain is positive in all five subsamples but significant in only one of them
  (about 69 weeks each).
* Two benchmarks added after the test: OVX and VIX without any HAR terms do as well on test (0.387) but are the
  worst on validation (0.161), and on test HAR is no better than "next month = last month" (0.488 vs 0.489).
* We detected no further improvement from inventories, the dollar or geopolitical risk.
* We found no evidence that the Gaussian Process chosen on validation (8 inputs) beats that linear model
  (0.390 vs 0.385). Without 2020 it is significantly worse. Most of its fits interpolate their training weeks.
* Its uncertainty is not reliable: about 87% coverage for a 95% interval, about the same as HAR, and the intervals
  widen only slightly and late in a crisis. At the onset of the 2020, 2022 and 2026 shocks, coverage was 0% to 50%.

**What is post-test.** The test was first run on 21 Nov 2026 and the main results keep that
specification. The work was developed in an earlier repository and moved to this one on 22 Dec 2026, so the earlier commit history is not included here. `03b_robustness.ipynb`, the GP diagnostics and the cells marked *post-test* in `03_model.ipynb` came
later. They were not used to choose a model. The inventory feature keeps the timing that was tested, which misses
the late EIA release of 29 Dec 2025 (one week). The corrected feature is tested in 03b.

## How to run

Everything runs in the Nuvolos workspace (Python 3.12). From the repository root:

```bash
pip install -r requirements.txt
python code/01_get_data.py                  # skips files already in data/raw/
cd code
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
jupyter nbconvert --to notebook --execute --inplace 02_clean.ipynb
jupyter nbconvert --to notebook --execute --inplace 03_model.ipynb
jupyter nbconvert --to notebook --execute --inplace 03b_robustness.ipynb
jupyter nbconvert --to notebook --execute --inplace 04_figures.ipynb
```

Or open the notebooks and run them top to bottom in this order. Each notebook runs in a fresh kernel.

| Step | What it does | Runtime (Nuvolos, 1 CPU) | Output |
|---|---|---|---|
| `01_get_data.py` | downloads the raw series (no API key) | < 1 min | `data/raw/`, `data/raw/sources.csv` |
| `02_clean.ipynb` | returns, RV target, weekly panel dated by availability | < 1 min | `data/processed/weekly_panel.csv`, `cleaning_log.txt` |
| `03_model.ipynb` | HAR, Ridge, GP, validation, test with DM tests | ~10 min | `data/processed/predictions_*.csv`, `gp_diagnostics_*.csv` |
| `03b_robustness.ipynb` | post-test robustness, crises, error analysis | ~2 min | `data/processed/robust_*.csv` |
| `04_figures.ipynb` | figures and LaTeX tables for the paper | < 1 min | `figures/` |

`code/helpers.py` holds the shared functions. Random seed 42. HAR and Ridge reproduce on every machine we tried.
The GP optimiser gives somewhat different numbers on another platform
(some p-values moved by up to 0.06, none across 5%). The
committed numbers come from Nuvolos. With several BLAS threads the GP can be much slower, hence the export above.

**Raw data are frozen** at the download of 25 Sep 2026 (prices up to 22 Sep 2026) and are included in the repo.
`python code/01_get_data.py --force` downloads fresh copies, which will give different numbers.

## Data

| File | Series | Source | Licence / terms |
|---|---|---|---|
| `brent_price.csv` | DCOILBRENTEU, Brent spot (main series) | FRED, St. Louis Fed (from EIA) | public domain, citation requested |
| `wti_price.csv` | DCOILWTICO, WTI spot (robustness in 03b) | FRED (from EIA) | public domain, citation requested |
| `ovx.csv` | OVXCLS, Cboe crude oil volatility index | FRED (from Cboe) | **copyright Cboe, citation required** |
| `vix.csv` | VIXCLS, Cboe VIX | FRED (from Cboe) | **copyright Cboe, citation required** |
| `usd_index.csv` | DTWEXBGS, broad U.S. dollar index | FRED (Federal Reserve Board, H.10) | public domain, citation requested |
| `crude_inventories.xls` | WCESTUS1, U.S. commercial crude stocks excl. SPR | U.S. Energy Information Administration | U.S. government, public domain |
| `gpr_daily.xls` | daily Geopolitical Risk Index | Caldara & Iacoviello (2022), AER, matteoiacoviello.com/gpr.htm | CC BY, credit the authors |

URLs and retrieval times are in `data/raw/sources.csv`. Every cleaning step is listed in
`data/processed/cleaning_log.txt`.

**Negative WTI price (20 Apr 2020).** Brent is the main series, so the test target is always defined. FRED shows
-36.98 for WTI spot (the futures contract settled at -37.63). In the WTI check, every window that touches that
price is left missing, so that check does not contain the worst weeks of April 2020.

## Repository

```
code/        01_get_data.py, 02_clean, 03_model, 03b_robustness, 04_figures (.ipynb), helpers.py
data/raw/    raw downloads (never modified) and sources.csv
data/processed/  weekly panel, forecasts, diagnostics, robustness results, cleaning log
figures/     figures (pdf, png) and tables (tex, need the booktabs package) used in the paper
```
