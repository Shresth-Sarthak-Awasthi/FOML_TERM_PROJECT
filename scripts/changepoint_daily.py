"""Date the December 2022 break to the day, and check the PMU against the regulator's published figures.
Two daily series: event rate (log(1 + events per usable-day)) and % of time inside 49.90-50.05 Hz.
Season is removed by subtracting the value 364 days earlier (same weekday, previous year). A smooth annual
curve is NOT adequate: event rates jump every November, and with 2 harmonics the scan returns
2022-11-03, which is that seasonal jump. That result is still computed and saved, for transparency.
Break = split minimising the SSE of a two-level fit; 95% interval from a residual bootstrap in 7-day blocks.
Main window Sep 2022 - Feb 2023 (one season around the rule change); the full span is saved as sensitivity.
Also compares daily time-in-band with the table in CERC order 16/SM/2022 (5-20 Dec 2022).
Writes data/processed/changepoint_daily.json and daily_series.csv."""
import json
import numpy as np, pandas as pd
OUT="data/processed"; rng=np.random.default_rng(0)
q=pd.read_parquet(f"{OUT}/pmu_frequency_1s.parquet",columns=["timestamp","quality","freq_hz"])
ev=pd.read_parquet(f"{OUT}/events.parquet",columns=["timestamp"])
f=q["freq_hz"].to_numpy(); ok=(q["quality"].to_numpy()==0)&~np.isnan(f)
d=q["timestamp"].to_numpy().astype("datetime64[D]"); i=(d-d[0]).astype(int)
use=np.bincount(i,weights=ok); band=np.bincount(i,weights=ok&(f>=49.90)&(f<=50.05))
D=pd.DataFrame({"usable_days":use/86400,"band_pct":100*band/np.maximum(use,1)},index=pd.to_datetime(d[0]+np.arange(i.max()+1)))
D["rate"]=ev.groupby(ev["timestamp"].dt.normalize()).size().reindex(D.index,fill_value=0)/D["usable_days"].clip(lower=1e-9)
D.loc[D["usable_days"]<.5,["band_pct","rate"]]=np.nan
D.round(3).to_csv(f"{OUT}/daily_series.csv",index_label="date")

def scan(y,m=20):
    cs=np.arange(m,len(y)-m); sse=np.array([((y[:c]-y[:c].mean())**2).sum()+((y[c:]-y[c:].mean())**2).sum() for c in cs])
    k=int(cs[sse.argmin()]); return k,float(y[k:].mean()-y[:k].mean())
def dated(s):
    y=s.to_numpy(); k,st=scan(y); fit=np.where(np.arange(len(y))>=k,y[k:].mean(),y[:k].mean()); e=y-fit; b=[]
    for _ in range(300):
        j=rng.integers(0,len(y)-7,len(y)//7+1); b.append(scan(fit+e[(j[:,None]+np.arange(7)).ravel()[:len(y)]])[0])
    g=lambda n: str(s.index[int(n)].date()); return {"first_day_after_break":g(k),"ci95":[g(np.percentile(b,2.5)),g(np.percentile(b,97.5))],"step":round(st,2)}
out={}
for name,z in [("log1p_event_rate",np.log1p(D["rate"])),("time_in_band_pct",D["band_pct"])]:
    p=z.copy(); p.index=p.index+pd.Timedelta(364,"D"); yoy=(z-p).dropna()
    out[name]={"sep22_feb23":dated(yoy["2022-09-01":"2023-02-28"]),"full_span":dated(yoy)}
z=np.log1p(D["rate"]).dropna(); w=2*np.pi*(z.index-pd.Timestamp("2020-01-01")).days.to_numpy()/365.25
X=np.column_stack([np.ones(len(z)),np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w)]); Q,_=np.linalg.qr(X); r=z.to_numpy()-Q@(Q.T@z.to_numpy())
cs=np.arange(30,len(z)-30); T=(np.arange(len(z))[:,None]>=cs).astype(float); T-=Q@(Q.T@T)
out["harmonic_season_scan (rejected, see header)"]=str(z.index[cs[np.argmax((T.T@r)**2/(T**2).sum(0))]].date())
cerc=pd.Series([61.62,51.40,54.79,56.97,54.53,44.04,55.07,54.98,55.42,60.86,57.34,48.89,57.88,57.42,59.56,45.05],pd.date_range("2022-12-05",periods=16))
o=D["band_pct"].reindex(cerc.index); out["cerc_check"]={"days":16,"corr":round(float(np.corrcoef(cerc,o)[0,1]),3),"mean_abs_diff_pct_points":round(float((cerc-o).abs().mean()),2)}
out["mean_time_in_band_pct"]={k:round(float(D["band_pct"][a:b].mean()),1) for k,(a,b) in {"2022-11-01..12-04":("2022-11-01","2022-12-04"),"2022-12-05..12-26":("2022-12-05","2022-12-26"),"2022-12-27..2023-02-05":("2022-12-27","2023-02-05"),"2021-12-05..12-26":("2021-12-05","2021-12-26")}.items()}
json.dump(out,open(f"{OUT}/changepoint_daily.json","w"),indent=2); print(json.dumps(out,indent=2))
