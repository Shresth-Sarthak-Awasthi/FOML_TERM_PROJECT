"""Stage 7 severity + sharp events (advisor items 4,5).
- Severity via EXCEEDANCE rates per usable-day at |depth|>0.15/0.2/0.3/0.4 and RoCoF tails
  (>0.01/0.02), by regime (median depth is truncated by the 0.15 detection cut, so not used).
  'Getting deeper' = deep-tail rate rises faster than the base rate across the step.
- Sharp events: DESCRIBE (too few to model) — permutation test of solar/inertia/demand at their
  hours vs a same-hour x same-month background."""
import numpy as np, pandas as pd
STEP=pd.Timestamp("2022-12-07")
H=pd.read_parquet("data/processed/hourly_model.parquet")
evg=pd.read_parquet("data/processed/events_generation.parquet")
evg["regime"]=(evg["ts_ist"]>=STEP).astype(int)
udays={r:H[H.regime==r]["usable_sec"].sum()/86400.0 for r in (0,1)}
print(f"usable-days: pre={udays[0]:.0f}  post={udays[1]:.0f}\n")

print("=== depth exceedance rate (events per usable-day) by regime ===")
print(f"{'threshold':>10s} {'pre':>8s} {'post':>8s} {'post/pre':>9s}")
base=None
for T in [0.15,0.2,0.3,0.4]:
    pre=(evg[(evg.regime==0)&(evg.abs_depth_hz>T)].shape[0])/udays[0]
    post=(evg[(evg.regime==1)&(evg.abs_depth_hz>T)].shape[0])/udays[1]
    print(f"   >{T:<4} {pre:8.2f} {post:8.2f} {post/pre:9.2f}")
print("(if post/pre GROWS with threshold -> deep events rose faster = getting deeper)")

print("\n=== RoCoF tail rate (events per usable-day) ===")
for T in [0.01,0.02]:
    pre=(evg[(evg.regime==0)&(evg.max_rocof_hz_s>T)].shape[0])/udays[0]
    post=(evg[(evg.regime==1)&(evg.max_rocof_hz_s>T)].shape[0])/udays[1]
    print(f"   RoCoF>{T}: pre={pre:.3f} post={post:.3f}  post/pre={post/pre:.2f}")

print("\n=== sharp events (max_rocof>0.02): describe vs same-hour×month background ===")
sharp=evg[evg.max_rocof_hz_s>0.02].copy()
print(f"  n sharp in overlap={len(sharp)}  peak hour={int(sharp['ts_ist'].dt.hour.mode().iloc[0])}  "
      f"hours 11-14: {(sharp['ts_ist'].dt.hour.between(11,14)).mean():.0%}")
# percentile of each sharp event's solar/inertia/demand within its (hour,month) background
g=pd.read_parquet("data/processed/generation_hourly.parquet").set_index("timestamp")
g["hm"]=list(zip(g.index.hour,g.index.month))
for col in ["solar_mw","intra_inertia","demand_mw"]:
    pct=[]
    for _,e in sharp.iterrows():
        hm=(e.ts_ist.hour,e.ts_ist.month); bg=g[g.hm==hm][col].dropna()
        if len(bg)>5 and pd.notna(e[col]): pct.append((bg<e[col]).mean())
    pct=np.array(pct)
    # permutation/sign test: is mean percentile != 0.5 ?
    from scipy.stats import wilcoxon
    try: p=wilcoxon(pct-0.5).pvalue
    except Exception: p=np.nan
    print(f"   {col:14s}: sharp events at median background-pct={np.median(pct):.2f} (0.5=typical)  Wilcoxon p={p:.3f}  n={len(pct)}")
