"""Diagnose why overlapping PMU files disagree: constant bias vs clock shift vs different signal.
Reads 2-day aligned windows from each overlap pair, cross-correlates Delta-f (FFT) over +/-6h,
and folds |Delta-f| mod 900s to locate the 15-min block-boundary peak (timezone/offset check)."""
import numpy as np, pandas as pd
from datetime import datetime, timedelta

DIR = "data/pmu_frequency"
FIRST = {  # first timestamp (contiguous 1s rows => row k == first + k seconds)
 "I":  datetime(2020,12,20), "II": datetime(2021,8,1), "III": datetime(2022,1,19),
 "IV": datetime(2022,9,1),   "V":  datetime(2023,1,1),
}
PATH = {"I":"Frequency Data I.csv","II":"Frequency Data II.csv","III":"Frequency Data III.csv",
        "IV":"Frequency Data IV.csv","V":"Frequency Data V.csv"}
VCOL = {"I":6,"II":2,"III":6,"IV":1,"V":6}   # 0-based value column per schema

def load(fkey, t0, n):
    """Read n rows starting at timestamp t0 (uses contiguity for row offset)."""
    k = int((t0 - FIRST[fkey]).total_seconds())
    df = pd.read_csv(f"{DIR}/{PATH[fkey]}", header=None, skiprows=1+k, nrows=n,
                     usecols=[0, VCOL[fkey]], names=["ts","f"],
                     na_values=["", '""'], dtype={"f":"float64"})
    # sanity: first ts must equal t0
    first = pd.to_datetime(df["ts"].iloc[0])
    assert first == pd.Timestamp(t0), f"{fkey}: expected {t0}, got {first}"
    return df["f"].to_numpy()

def xcorr_lag(a, b, maxlag):
    """FFT circular cross-correlation of first-differences; return best lag in [-maxlag,maxlag] and peak corr."""
    da = np.diff(a); db = np.diff(b)
    # fill NaNs with 0 (after demeaning) so dropouts don't dominate
    da = np.nan_to_num(da - np.nanmean(da)); db = np.nan_to_num(db - np.nanmean(db))
    n = len(da)
    f = np.fft.rfft(da); g = np.fft.rfft(db)
    cc = np.fft.irfft(f*np.conj(g), n=n)
    norm = np.sqrt(np.sum(da**2)*np.sum(db**2)) + 1e-12
    cc = cc/norm
    lags = np.arange(n)
    # map to signed lags
    signed = np.where(lags<=n//2, lags, lags-n)
    mask = np.abs(signed) <= maxlag
    idx = np.argmax(cc[mask])
    sl = signed[mask][idx]
    return int(sl), float(cc[mask][idx]), float(cc[0])

def fold900(fkey, t0, n):
    """Fold |Delta f| modulo 900s over n sec from t0; return second-of-block with max mean |Delta f|."""
    a = load(fkey, t0, n)
    da = np.abs(np.diff(a))
    sec = (np.arange(len(da)) + int((t0-FIRST[fkey]).total_seconds())) % 900
    prof = np.array([np.nanmean(da[sec==s]) if np.any(sec==s) else np.nan for s in range(900)])
    return int(np.nanargmax(prof)), prof

PAIRS = [  # (owner, other, 2-day window start inside overlap)
 ("I","II", datetime(2021,8,2)),
 ("II","III", datetime(2022,1,20)),
 ("III","IV", datetime(2022,9,2)),
 ("IV","V", datetime(2023,1,2)),
]
N = 172800  # 2 days
print("pair         lag0_diff_mean  lag0_diff_std   corr@0   best_lag(s)  corr@best   verdict")
for A,B,t0 in PAIRS:
    a = load(A,t0,N); b = load(B,t0,N)
    d = b - a
    lag, cbest, c0 = xcorr_lag(a,b, 21600)
    if abs(lag) <= 2 and cbest > 0.8:
        v = "CONST BIAS" if abs(np.nanmean(d))>1e-3 else "MATCH"
    elif cbest > 0.8:
        v = f"CLOCK SHIFT {lag:+d}s"
    else:
        v = "DIFFERENT SIGNAL"
    print(f"{A:>3} vs {B:<3}  {np.nanmean(d):>13.5f}  {np.nanstd(d):>13.5f}  {c0:>7.3f}  {lag:>10d}  {cbest:>9.3f}   {v}")

print("\n15-min block fold (second-of-block with max |Δf|; expect 0 if aligned to IST blocks):")
for A,B,t0 in PAIRS:
    sA,_ = fold900(A,t0,N); sB,_ = fold900(B,t0,N)
    print(f"  {A}: peak@{sA:>3}s   {B}: peak@{sB:>3}s")
