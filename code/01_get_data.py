"""
01_get_data.py — Stage 1: download the raw data.
 
Downloads every raw series used in the project into data/raw/ exactly as the
source provides it (no cleaning here — that happens in 02_clean.ipynb), and
writes data/raw/sources.csv recording source, URL, licence and retrieval time.
 
Run from anywhere:
    python code/01_get_data.py            # skips files that already exist
    python code/01_get_data.py --force    # re-download everything
 
Runtime: under a minute. No API keys needed.

AI disclosure: Claude (Anthropic) supported a code review and suggested two safeguards (validating
each download before it is saved, and preserving original retrieval dates in
sources.csv), which I assessed and implemented.
 
"""
 
import csv
import gzip
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
 
# Paths relative to the repository root,
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
 
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
PUBLIC = "Public domain, citation requested (FRED tag; cite the source and FRED)"
CBOE = "Copyright Cboe, citation required (FRED tag: 'Copyrighted: Citation Required')"
 
# (file name, url, description, source, licence)
SOURCES = [
    ("wti_price.csv", FRED_URL.format("DCOILWTICO"),
     "WTI crude oil spot price, Cushing OK, USD/bbl, daily", "FRED (EIA)", PUBLIC),
    ("brent_price.csv", FRED_URL.format("DCOILBRENTEU"),
     "Brent crude oil spot price, USD/bbl, daily", "FRED (EIA)", PUBLIC),
    ("ovx.csv", FRED_URL.format("OVXCLS"),
     "CBOE Crude Oil Volatility Index (OVX), daily close", "FRED (CBOE)", CBOE),
    ("vix.csv", FRED_URL.format("VIXCLS"),
     "CBOE Volatility Index (VIX), daily close", "FRED (CBOE)", CBOE),
    ("usd_index.csv", FRED_URL.format("DTWEXBGS"),
     "Nominal broad U.S. dollar index, daily", "FRED (Federal Reserve Board)", PUBLIC),
    ("crude_inventories.xls", "https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls",
     "Weekly U.S. ending stocks of crude oil excl. SPR, thousand barrels (sheet 'Data 1')",
     "U.S. Energy Information Administration", "U.S. government data, public domain (cite EIA)"),
    ("gpr_daily.xls", "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls",
     "Daily Geopolitical Risk Index (Caldara & Iacoviello, 2022, AER)",
     "matteoiacoviello.com/gpr.htm", "CC BY (credit the authors and the website)"),
]
 
HEADERS = {"User-Agent": "Python-urllib (academic research project)"}
 
 
def download(url: str) -> bytes:
    """Fetch a URL and return its bytes (un-gzipped if needed)."""
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    if data[:2] == b"\x1f\x8b":  # gzip magic number
        data = gzip.decompress(data)
    return data
 
 
def looks_right(fname, data):
    # an error page must never replace a good raw file
    if fname.endswith(".csv"):
        return data.startswith(b"observation_date")
    return data.startswith(b"\xd0\xcf\x11\xe0")  


def quick_check(path: Path) -> str:
    """Short human-readable summary so you can eyeball each file."""
    size_kb = path.stat().st_size / 1024
    if path.suffix == ".csv":
        lines = path.read_text(errors="replace").strip().splitlines()
        return f"{size_kb:7.1f} KB | {len(lines) - 1} rows | first: {lines[1]} | last: {lines[-1]}"
    return f"{size_kb:7.1f} KB | Excel file (parsed in 02_clean.ipynb)"
 
 
def main(force: bool = False) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = []
    failed = []

    # Keep the original retrieval date of files that are not re-downloaded: a fresh
    # git clone resets file times, so st_mtime alone would record the clone date.
    previous = {}
    if (RAW / "sources.csv").exists():
        with open(RAW / "sources.csv", newline="") as f:
            previous = {row["url"]: row["retrieved_utc"] for row in csv.DictReader(f)}
 
    for fname, url, desc, source, licence in SOURCES:
        path = RAW / fname
        if path.exists() and not force:
            print(f"[skip] {fname} already exists (use --force to re-download)")
            retrieved = previous.get(url) or datetime.fromtimestamp(
                path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
        else:
            try:
                data = download(url)
                if not looks_right(fname, data):
                    raise ValueError("the answer is not the expected file")
                path.write_bytes(data)
                retrieved = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
                print(f"[ ok ] {fname}")
            except Exception as err:  # keep going; report at the end
                print(f"[FAIL] {fname}: {err}")
                failed.append((fname, url))
                if not path.exists():
                    continue
                retrieved = previous.get(url, "unknown")   # old file is kept, so keep its date
        print(f"       {quick_check(path)}")
        manifest.append({
            "file": fname, "description": desc, "source": source, "url": url,
            "licence": licence, "retrieved_utc": retrieved,
        })
 
    with open(RAW / "sources.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(manifest[0].keys()) if manifest else ["file"])
        writer.writeheader()
        writer.writerows(manifest)
    print(f"\nWrote {RAW / 'sources.csv'} ({len(manifest)} files).")
 
    if failed:
        print("\nSome downloads failed. Download these by hand into data/raw/ with the same name:")
        for fname, url in failed:
            print(f"  {fname}  <-  {url}")
        sys.exit(1)
 
 
if __name__ == "__main__":
    main(force="--force" in sys.argv)