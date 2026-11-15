"""Correlation anchor: cross-correlate PMU Δf (10-s) against generation imbalance (total_gen - demand)
over whole months in the 10-s era, lags ±900 s. A sharp consistent peak pins chained->IST offset.
Physics: df/dt ∝ (P_gen - P_load). Uses all samples (not just events), so noise averages out."""
import numpy as np, pandas as pd, openpyxl, os
GENDIR="data/demand_solar_wind"
pmu=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","freq_hz","quality"])
pmu=pmu.set_index("timestamp")

def pmu_df10(mon_start, mon_end):
    w=pmu.loc[mon_start:mon_end]
    f=w["freq_hz"].where(w["quality"]==0)
    f10=f.resample("10s").mean()
    return f10.diff()                      # Δf per 10 s, indexed by chained clock

def gen_imb10(mon):
    wb=openpyxl.load_workbook(os.path.join(GENDIR,mon), read_only=True, data_only=True); ws=wb["Sheet1"]
    it=ws.iter_rows(values_only=True); next(it); next(it); rows=[]
    for r in it:
        if r[0] is None: continue
        fuel=[x for x in (r[1],r[2],r[3],r[4],r[5],r[6]) if isinstance(x,(int,float))]
        dem=r[10] if isinstance(r[10],(int,float)) else np.nan
        rows.append((pd.Timestamp(r[0]), sum(fuel)-dem))
    wb.close()
    s=pd.Series(dict(rows)).sort_index()
    return s.resample("10s").mean()        # imbalance, indexed by IST

def xcorr(a, b, maxlag_samples):
    # align on common wall-clock index, fill gaps, demean, FFT circular xcorr of Δf vs imbalance
    idx=a.index.union(b.index)
    A=a.reindex(idx).interpolate(limit=6).fillna(0).to_numpy()
    B=b.reindex(idx).interpolate(limit=6).fillna(0).to_numpy()
    A=A-A.mean(); B=B-B.mean()
    n=len(A); F=np.fft.rfft(A); G=np.fft.rfft(B)
    cc=np.fft.irfft(F*np.conj(G), n=n)/ (np.sqrt((A**2).sum()*(B**2).sum())+1e-12)
    lags=np.arange(n); signed=np.where(lags<=n//2, lags, lags-n)
    mask=np.abs(signed)<=maxlag_samples
    j=np.argmax(np.abs(cc[mask]))
    return int(signed[mask][j])*10, float(cc[mask][j])   # lag in seconds, corr

MONTHS=[("November 2022","2022-11-01","2022-11-30 23:59:59"),
        ("December 2022","2022-12-01","2022-12-31 23:59:59"),
        ("January 2023","2023-01-01","2023-01-31 23:59:59"),
        ("May 2023","2023-05-01","2023-05-31 23:59:59")]
print("month          best_lag_s   peak_corr")
lags=[]
for mon,s,e in MONTHS:
    a=pmu_df10(s,e); b=gen_imb10(mon+".xlsx")
    lag,c=xcorr(a,b,90)
    lags.append(lag); print(f"{mon:<14} {lag:>9d}   {c:>8.3f}")
lags=np.array(lags)
print(f"\nlag_s: median={np.median(lags):.0f} std={lags.std():.0f}  "
      + ("CONSISTENT -> anchor found" if lags.std()<40 else "SCATTER -> no clean anchor"))
