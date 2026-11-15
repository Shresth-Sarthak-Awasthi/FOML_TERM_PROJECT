"""Event detection (objective i): reduce the 84M-sample series to an event catalogue.
Design (per advisor review):
- extrema of (f-50) with LOCAL prominence (find_peaks wlen) on a 5-s-median-smoothed signal, used
  ONLY to locate events; all features computed from RAW usable samples.
- baseline = local pre-event median (-300..-60 s); recovery measured relative to it; no_recovery flag.
- opposite-sign extremum inside the window linked as an overshoot feature (not a separate event).
- periodicity features: inter-event interval, extremum-time mod 900 s (chained clock).
Outputs: data/processed/events.parquet (catalogue) + data/processed/event_windows.npz (raw -60..+240 s dev).
P and wlen are documented, data-justified (P=0.15 Hz = 62x short-term noise), and tunable.
"""
import numpy as np, pandas as pd
from scipy.signal import find_peaks
from scipy.ndimage import median_filter

P=0.15; WLEN=1200; DIST=120; PRE=(600,60); CAP=300; W_PRE=60; W_POST=240; NMS=60
df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet",
                   columns=["timestamp","freq_hz","quality","source"])
ts=df["timestamp"].to_numpy(); epoch=ts.astype("datetime64[s]").astype("int64")
src=df["source"].to_numpy()
dev=(df["freq_hz"].to_numpy()-50.0).astype("float64")
usable=(df["quality"].to_numpy()==0)&~np.isnan(dev)
# interpolate short gaps (<=5s); longer stay NaN -> excluded
devn=np.where(usable,dev,np.nan)
devi=pd.Series(devn).interpolate(limit=5, limit_area="inside").to_numpy()
valid=~np.isnan(devi)
sm=median_filter(np.nan_to_num(devi,nan=0.0), size=5)
N=len(dev)
raw=devi  # features from the (short-gap-filled) usable level; still 'raw' vs smoothed

def peaks(sig, sign):
    pk,pr=find_peaks(sig, prominence=P, distance=DIST, wlen=WLEN)
    m=valid[pk]; return list(zip(pk[m], [sign]*m.sum(), pr["prominences"][m]))
cand=peaks(-sm,"under")+peaks(sm,"over")
# non-maximum suppression (60s): keep most-prominent; nearer opposite-sign rebounds become overshoot
cand.sort(key=lambda c:-c[2])
acc=[]; acc_idx=np.array([],int)
for idx,sign,pr in cand:
    if acc_idx.size and np.min(np.abs(acc_idx-idx))<NMS: continue
    acc.append((idx,sign,pr)); acc_idx=np.append(acc_idx,idx)
cand=sorted(acc, key=lambda c:c[0])
print(f"candidates after NMS: {len(cand):,}")

def seg(a,b): a=max(0,a); b=min(N,b); return a,b
def rocof5(a,b):
    a,b=seg(a,b);
    if b-a<6: return np.nan
    x=raw[a:b]; r=(x[5:]-x[:-5])/5.0
    return np.nanmax(np.abs(r)) if np.isfinite(r).any() else np.nan

rows=[]; wins=[]
for i,sign0,prom in cand:
    # true raw extremum within +-5s, consistent with detected sign
    a,b=seg(i-5,i+6); loc=raw[a:b]
    if not np.isfinite(loc).any(): continue
    ext = a+int(np.nanargmin(loc)) if sign0=="under" else a+int(np.nanargmax(loc))
    # robust local baseline: percentile toward 50 over a wide pre-window (resists neighbor excursions)
    pa,pb=seg(i-PRE[0], i-PRE[1]); base_s=raw[pa:pb]; base_s=base_s[np.isfinite(base_s)]
    if base_s.size<60: continue
    baseline=np.percentile(base_s, 75 if sign0=="under" else 25)
    ed=raw[ext]; depth=ed-baseline; sign=sign0
    # onset: back to 10% of depth
    onset=ext
    for k in range(ext, max(0,ext-CAP)-1, -1):
        if not np.isfinite(raw[k]): break
        if abs(raw[k]-baseline) <= 0.1*abs(depth): onset=k; break
    else: onset=max(0,ext-CAP)
    # recovery: forward until within 0.05 Hz of baseline, sustained 10s; cap
    rec=min(N-1,ext+CAP); no_rec=True
    for k in range(ext, min(N,ext+CAP)):
        if not np.isfinite(raw[k]): continue
        if abs(raw[k]-baseline)<=0.05 and np.all(np.abs(raw[k:min(N,k+10)]-baseline)<=0.05):
            rec=k; no_rec=False; break
    aa,bb=seg(onset,rec+1); seg_dev=raw[aa:bb]-baseline
    # opposite-sign overshoot within [ext,rec]
    oa,ob=seg(ext,rec+1); os_seg=raw[oa:ob]-baseline
    overshoot = float(np.nanmin(os_seg) if sign=="over" else np.nanmax(os_seg))
    overshoot = overshoot if (overshoot<0)==(sign=="over") else 0.0
    rows.append(dict(
        timestamp=pd.Timestamp(ts[ext]), source=str(src[ext]), sign=sign, prominence_hz=float(prom),
        extremum_hz=float(50.0+ed), baseline_hz=float(50.0+baseline),   # absolute Hz
        extremum_dev_hz=float(ed), depth_hz=float(depth), abs_depth_hz=float(abs(depth)),
        max_rocof_hz_s=float(rocof5(onset,ext+1)),
        time_to_ext_s=int(ext-onset), recovery_time_s=(None if no_rec else int(rec-ext)),
        duration_s=int(rec-onset), no_recovery=bool(no_rec),
        settle_hz=float(50.0+raw[rec]) if np.isfinite(raw[rec]) else np.nan,
        area_hz_s=float(np.nansum(seg_dev)), overshoot_hz=float(overshoot),
        quality_frac=float(np.isfinite(seg_dev).mean()),
        mod900_s=int(epoch[ext]%900), epoch_s=int(epoch[ext])))
    wa,wb=seg(ext-W_PRE, ext+W_POST)
    w=np.full(W_PRE+W_POST, np.nan, "float32")
    w[(wa-(ext-W_PRE)):(wa-(ext-W_PRE))+(wb-wa)]=raw[wa:wb]
    wins.append(w)

ev=pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
ev["inter_event_s"]=ev["epoch_s"].diff()
ev.to_parquet("data/processed/events.parquet", index=False)
np.savez_compressed("data/processed/event_windows.npz",
                    windows=np.array(wins,"float32"), epoch_s=ev["epoch_s"].to_numpy())
print(f"events: {len(ev):,}  (under={int((ev.sign=='under').sum()):,} over={int((ev.sign=='over').sum()):,})")
print(f"no_recovery: {int(ev.no_recovery.sum()):,}  median |depth|={ev.abs_depth_hz.median():.3f} Hz")
print("-> data/processed/events.parquet, event_windows.npz")
