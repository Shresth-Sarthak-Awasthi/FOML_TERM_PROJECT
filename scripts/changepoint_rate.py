"""Gating diagnostic (advisor): is the event-rate rise a STEP (operational/regulatory) or GRADUAL
(tracks solar)? Exposure-normalize (events per usable-day), deseasonalize (month-of-year), then
compare a linear-trend vs single-step fit and locate the changepoint. Flag alignment with source
handoffs (file IV has no quality mask) and report summer-vs-winter separately."""
import numpy as np, pandas as pd
ev=pd.read_parquet("data/processed/events_clustered.parquet")
q=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","quality","freq_hz"])
um=(q["quality"].to_numpy()==0)&~np.isnan(q["freq_hz"].to_numpy())
mon=pd.to_datetime(q["timestamp"].to_numpy()).to_period("M").astype(str)
usable_days=(pd.Series(um).groupby(mon).sum()/86400.0)
ev["m"]=ev["timestamp"].dt.to_period("M").astype(str)
cnt=ev.groupby("m").size()
df=pd.DataFrame({"n":cnt, "udays":usable_days}).dropna()
df=df[df["udays"]>=5]                      # drop low-exposure months
df["rate"]=df["n"]/df["udays"]
df["t"]=np.arange(len(df)); df["moy"]=[int(m[-2:]) for m in df.index]
df["logr"]=np.log(df["rate"])
# deseasonalize: subtract month-of-year mean of logr
df["season"]=df.groupby("moy")["logr"].transform("mean")
df["deseas"]=df["logr"]-df["season"]
print("monthly (exposure-normalized) rate, deseasonalized residual:")
for m,r in df.iterrows(): print(f"  {m}  rate={r['rate']:5.1f}  logr={r['logr']:5.2f}  deseas={r['deseas']:+.2f}")

# summer (May-Aug) vs winter (Nov-Mar) mean rate by year
def seas(moy): return "summer" if moy in (5,6,7,8) else ("winter" if moy in (11,12,1,2,3) else "shoulder")
df["yr"]=[m[:4] for m in df.index]; df["S"]=df["moy"].map(seas)
print("\nmean rate by year × season:")
print(df.pivot_table(index="yr",columns="S",values="rate",aggfunc="mean").round(1).to_string())

# linear vs single-step fit on deseasonalized residual
y=df["deseas"].to_numpy(); t=df["t"].to_numpy(); n=len(y)
def sse_lin():
    b=np.polyfit(t,y,1); return np.sum((y-np.polyval(b,t))**2)
def sse_step():
    best=(1e9,None)
    for cp in range(3,n-3):
        m1=y[:cp].mean(); m2=y[cp:].mean()
        s=np.sum((y[:cp]-m1)**2)+np.sum((y[cp:]-m2)**2)
        if s<best[0]: best=(s,cp,m1,m2)
    return best
sl=sse_lin(); ss,cp,m1,m2=sse_step()
print(f"\nSSE linear={sl:.2f}  SSE step={ss:.2f}  (lower=better fit)")
print(f"best changepoint BEFORE index {cp} = month {df.index[cp]}  (Δlevel {m2-m1:+.2f} logr => ×{np.exp(m2-m1):.1f})")
print(f"=> {'STEP' if ss<sl*0.8 else 'GRADUAL/linear' if sl<ss*0.8 else 'ambiguous'} dominant")
print(f"source-handoff months: 2022-09 (IV start), 2023-01 (V start). changepoint at {df.index[cp]}")
