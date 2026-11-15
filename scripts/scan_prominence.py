"""Choose detection prominence P from the data: short-term noise floor + peak count vs (P, wlen).
Local prominence via find_peaks(wlen=...) so slow drifts don't inflate it. Smoothed signal only
for finding extrema."""
import numpy as np, pandas as pd
from scipy.signal import find_peaks
from scipy.ndimage import median_filter

df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["freq_hz","quality"])
f=df["freq_hz"].to_numpy(); usable=(df["quality"].to_numpy()==0)&~np.isnan(f)
dev=(f-50.0).astype("float64")
# interpolate short gaps (<=5s) so tiny dropouts don't fragment events; long gaps -> NaN (break)
s=pd.Series(np.where(usable,dev,np.nan))
dev_i=s.interpolate(limit=5, limit_area="inside").to_numpy()
valid=~np.isnan(dev_i)
print(f"usable={usable.mean()*100:.1f}%  after short-gap interp valid={valid.mean()*100:.1f}%")

# short-term noise floor = MAD of (dev - 61s median) on valid samples
devf=dev_i.copy(); devf[~valid]=np.nan
med61=median_filter(np.nan_to_num(devf, nan=0.0), size=61)
resid=(devf-med61)[valid]
sigma=1.4826*np.median(np.abs(resid-np.median(resid)))
print(f"short-term noise floor sigma = {sigma*1000:.2f} mHz  (dev std={np.nanstd(devf)*1000:.1f} mHz)")

# smoothed signal for peak-finding only (5s median); features would come from raw (not here)
sm=median_filter(np.nan_to_num(devf, nan=0.0), size=5)
sm[~valid]=0.0   # peaks won't sit on filled zeros meaningfully; valid-gating below

print("\npeak count vs prominence P (distance=120s), at wlen=1200:")
print("  P(Hz)  P/sigma   nadirs   peaks   total")
for P in (0.05,0.06,0.08,0.10,0.12,0.15,0.20):
    pk_lo,_=find_peaks(-sm, prominence=P, distance=120, wlen=1200)
    pk_hi,_=find_peaks( sm, prominence=P, distance=120, wlen=1200)
    pk_lo=pk_lo[valid[pk_lo]]; pk_hi=pk_hi[valid[pk_hi]]
    print(f"  {P:.2f}   {P/sigma:5.1f}x   {len(pk_lo):>6,}  {len(pk_hi):>6,}  {len(pk_lo)+len(pk_hi):>6,}")

print("\nsensitivity to wlen at P=0.10:")
for wl in (600,900,1200,1800,3600):
    a,_=find_peaks(-sm, prominence=0.10, distance=120, wlen=wl)
    b,_=find_peaks( sm, prominence=0.10, distance=120, wlen=wl)
    print(f"  wlen={wl:>4}: total={len(a[valid[a]])+len(b[valid[b]]):,}")
