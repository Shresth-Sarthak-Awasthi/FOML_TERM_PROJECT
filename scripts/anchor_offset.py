"""Absolute-clock anchor: for deep nadirs in the 10-s generation era, compare the PMU onset
(steepest -Δf, chained clock) to the matching generation step (IST). A consistent offset across
events pins the chained->IST offset (modulo SCADA scan latency), hence the absolute 15-min block phase.
offset = t_gen_step(IST) - t_pmu_onset(chained).  chained->IST correction ≈ -offset (+ small latency).
"""
import numpy as np, pandas as pd, openpyxl, os

NADIRS=["2022-11-05 17:53:20","2022-11-08 18:41:41","2022-12-20 09:43:46","2022-12-25 09:20:57",
        "2023-01-07 13:00:27","2023-01-09 14:01:33","2023-01-20 09:15:19","2023-05-15 12:04:47"]
GENDIR="data/demand_solar_wind"
df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","freq_hz","quality"])
df=df.set_index("timestamp")

def pmu_onset(t):
    w=df.loc[t-pd.Timedelta("150s"):t+pd.Timedelta("20s")]
    f=w["freq_hz"].where(w["quality"]==0).to_numpy()
    dfdt=np.diff(f)
    i=int(np.nanargmin(dfdt))          # steepest drop
    return w.index[i+1], float(np.nanmin(dfdt))

def gen_step(t):
    mon=pd.Timestamp(t).strftime("%B %Y")+".xlsx"
    path=os.path.join(GENDIR,mon)
    wb=openpyxl.load_workbook(path, read_only=True, data_only=True); ws=wb["Sheet1"]
    it=ws.iter_rows(values_only=True); next(it); next(it)
    lo=pd.Timestamp(t)-pd.Timedelta("30min"); hi=pd.Timestamp(t)+pd.Timedelta("30min")
    rows=[]
    for r in it:
        ts=r[0]
        if ts is None: continue
        ts=pd.Timestamp(ts)
        if ts<lo: continue
        if ts>hi: break
        fuel=[r[i] for i in (1,2,3,4,5,6)]; dem=r[10]
        tot=sum(x for x in fuel if isinstance(x,(int,float)))
        rows.append((ts, tot, dem if isinstance(dem,(int,float)) else np.nan))
    wb.close()
    g=pd.DataFrame(rows, columns=["ts","tot","dem"]).set_index("ts")
    dt=g.index.to_series().diff().dt.total_seconds().median()
    stot=g["tot"].diff(); sdem=g["dem"].diff()
    it_=stot.abs().idxmax(); id_=sdem.abs().idxmax()
    # pick the larger-magnitude step
    if abs(stot.loc[it_])>=abs(sdem.loc[id_]):
        return it_, float(stot.loc[it_]), "Total", dt
    return id_, float(sdem.loc[id_]), "Demand", dt

print("nadir(chained)        pmu_onset(chained)    gen_step(IST)         signal  stepMW   offset_s")
offs=[]
for s in NADIRS:
    t=pd.Timestamp(s)
    on,drop=pmu_onset(t)
    gt,step,sig,dt=gen_step(t)
    off=(gt-on).total_seconds()
    offs.append(off)
    print(f"{s}   {on}   {gt}   {sig:>6}  {step:>7.0f}   {off:>7.0f}")
offs=np.array(offs)
print(f"\noffset_s: median={np.median(offs):.0f}  mean={offs.mean():.0f}  std={offs.std():.0f}  "
      f"min={offs.min():.0f} max={offs.max():.0f}")
print(f"=> chained clock is ~{np.median(offs):.0f}s AHEAD of IST event time (incl. SCADA latency); "
      f"consistent within +-{(offs.max()-offs.min())/2:.0f}s" if offs.std()<30 else
      f"=> offsets SCATTER (std {offs.std():.0f}s): no clean anchor; block phase stays unrecovered")
