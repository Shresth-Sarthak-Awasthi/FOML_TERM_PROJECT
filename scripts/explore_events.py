"""Orientation for event detection: distributions of frequency deviation and RoCoF on usable data,
and candidate-event counts at a range of thresholds, to ground detector design."""
import numpy as np, pandas as pd

df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["freq_hz","quality"])
f=df["freq_hz"].to_numpy()
usable=(df["quality"].to_numpy()==0)&~np.isnan(f)
print(f"total={len(f):,}  usable={usable.sum():,} ({100*usable.mean():.1f}%)")

fu=f.copy(); fu[~usable]=np.nan
dev=fu-50.0
# RoCoF over 5 s (centered-ish): (f[t]-f[t-5]) / 5, Hz/s
rocof5=(fu[5:]-fu[:-5])/5.0

def pct(x,name,qs=(50,90,99,99.9,99.99,100)):
    x=x[~np.isnan(x)]; ax=np.abs(x)
    print(f"\n{name}: n={len(x):,}")
    for q in qs: print(f"   |.|  p{q:<6}= {np.percentile(ax,q):.4f}")
    print(f"   min={x.min():.4f} max={x.max():.4f}  mean={x.mean():.5f} std={x.std():.4f}")
pct(dev,"deviation f-50 (Hz)")
pct(rocof5,"RoCoF 5s (Hz/s)")

# how much time is outside the IEGC band 49.90-50.05 and various |dev| thresholds
print("\nfraction of usable time with |dev| or band exceedance:")
for lo,hi,lbl in [(49.90,50.05,"outside IEGC 49.90-50.05")]:
    out=((fu<lo)|(fu>hi)); print(f"   {lbl}: {100*np.nanmean(out.astype(float)):.2f}%")
for thr in (0.05,0.10,0.15,0.20,0.30):
    print(f"   |dev|>{thr}: {100*np.nanmean((np.abs(dev)>thr).astype(float)):.3f}%")
for thr in (0.02,0.05,0.10,0.20):
    print(f"   |RoCoF5|>{thr} Hz/s: {100*np.nanmean((np.abs(rocof5)>thr).astype(float)):.3f}%")

# crude candidate-event count: contiguous runs where |dev|>thr (merged if <60s apart), min 3s
def count_events(mask, merge_gap=60, min_len=3):
    m=mask.astype(np.int8); m[np.isnan(dev)]=0
    d=np.diff(m); starts=np.where(d==1)[0]+1; ends=np.where(d==-1)[0]+1
    if m[0]: starts=np.r_[0,starts]
    if m[-1]: ends=np.r_[ends,len(m)]
    if len(starts)==0: return 0,0
    # merge
    ms=[starts[0]]; me=[ends[0]]
    for s,e in zip(starts[1:],ends[1:]):
        if s-me[-1]<=merge_gap: me[-1]=e
        else: ms.append(s); me.append(e)
    ms=np.array(ms); me=np.array(me); L=me-ms
    keep=L>=min_len
    return int(keep.sum()), int(L[keep].sum())
print("\ncandidate events (|dev|>thr, merged <60s, >=3s):")
for thr in (0.05,0.08,0.10,0.12,0.15,0.20):
    n,tot=count_events(np.abs(dev)>thr)
    print(f"   |dev|>{thr}: {n:,} events, {tot:,} event-seconds, mean dur {tot/max(n,1):.0f}s")
print("\ncandidate events (|RoCoF5|>thr, merged <60s, >=3s):")
for thr in (0.02,0.03,0.05,0.08):
    n,tot=count_events(np.abs(np.r_[np.nan*np.ones(5),rocof5])>thr)
    print(f"   |RoCoF5|>{thr}: {n:,} events")
