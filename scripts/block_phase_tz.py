"""Item 2: recover absolute 15-min block phase (primary weak label for objective ii).
 Fold Delta-f^2 (variance; block steps happen at boundaries in either direction) AND signed Delta-f
 by second-of-block over 30 days/file, in two halves to check within-file stability.
Item 5 (PMU): timezone via mean-f daily profile (evening demand peak => freq dip, ~18-21 IST)."""
import numpy as np, pandas as pd, openpyxl, os
from datetime import datetime

DIR="data/pmu_frequency"
FIRST={"I":datetime(2020,12,20),"II":datetime(2021,8,1),"III":datetime(2022,1,19),
       "IV":datetime(2022,9,1),"V":datetime(2023,1,1)}
PATH={"I":"Frequency Data I.csv","II":"Frequency Data II.csv","III":"Frequency Data III.csv",
      "IV":"Frequency Data IV.csv","V":"Frequency Data V.csv"}
VCOL={"I":6,"II":2,"III":6,"IV":1,"V":6}
WIN={"I":datetime(2021,3,1),"II":datetime(2021,10,1),"III":datetime(2022,4,1),
     "IV":datetime(2022,11,1),"V":datetime(2023,4,1)}
N=30*86400

def load(fk,t0,n):
    k=int((t0-FIRST[fk]).total_seconds())
    df=pd.read_csv(f"{DIR}/{PATH[fk]}",header=None,skiprows=1+k,nrows=n,
                   usecols=[0,VCOL[fk]],names=["ts","f"],na_values=["",'""'],dtype={"f":"float64"})
    return df["f"].to_numpy(), k, pd.Timestamp(t0)

def blockphase(f, k0):
    df=np.diff(f); sec=(np.arange(len(df))+k0)%900
    var=np.array([np.nanmean(df[sec==s]**2) for s in range(900)])
    sig=np.array([np.nanmean(df[sec==s]) for s in range(900)])
    pv=int(np.nanargmax(var)); prom=var[pv]/np.nanmedian(var)
    ps=int(np.nanargmax(np.abs(sig)))
    return pv,prom,ps

print("=== Item 2: block phase (Delta-f^2 peak second, prominence) per file, two 15-day halves ===")
print("file  half1:peak(prom)  half2:peak(prom)  signed-peak   stable?")
phases={}
for fk in ["I","II","III","IV","V"]:
    f,k0,_=load(fk,WIN[fk],N)
    h=len(f)//2
    pv1,pr1,ps1=blockphase(f[:h],k0)
    pv2,pr2,ps2=blockphase(f[h:],k0+h)
    stable = abs(((pv1-pv2+450)%900)-450)<=10
    phases[fk]=pv1
    print(f"{fk:>3}   {pv1:>3}s(x{pr1:.2f})     {pv2:>3}s(x{pr2:.2f})     {ps1:>3}s        {'yes' if stable else 'NO'}")

print("\n cross-file block-phase diffs vs measured overlap lags (should match mod 900):")
lags={"I_II":172,"II_III":64,"III_IV":319,"IV_V":198}
for pair,lag in lags.items():
    A,B=pair.split("_"); dphi=(phases[B]-phases[A])%900
    print(f"  {pair}: phase_diff={dphi}  measured_lag_mod900={lag%900}  match={abs(((dphi-lag)+450)%900-450)<=10}")

print("\n=== Item 5: PMU timezone (mean f by hour; min at evening demand peak ~18-21 IST) ===")
for fk in ["II","IV"]:
    f,k0,t0=load(fk,WIN[fk],7*86400)   # 7 days enough for daily profile
    hr=((np.arange(len(f))+k0)//3600)%24
    prof=np.array([np.nanmean(f[hr==h]) for h in range(24)])
    print(f"  {fk}: min-f hour={int(np.nanargmin(prof)):02d}  max-f hour={int(np.nanargmax(prof)):02d}  "
          f"(03h={prof[3]:.4f} 12h={prof[12]:.4f} 19h={prof[19]:.4f})")

print("\n=== Item 5b: fix 2024-25 generation solar peak ===")
wb=openpyxl.load_workbook("data/demand_solar_wind/January 2024- June 2025.xlsx",read_only=True,data_only=True)
ws=wb["Report"]; it=ws.iter_rows(values_only=True); next(it); ts=[];sol=[]
for r in it:
    t=pd.to_datetime(str(r[0]),format="%d-%m-%Y %H:%M:%S",errors="coerce")
    if pd.isna(t): continue
    ts.append(t); sol.append(r[3])
wb.close()
d=pd.DataFrame({"t":ts,"s":pd.to_numeric(sol,errors="coerce")}); d["hr"]=d["t"].dt.hour
print(f"  2024-25 rows={len(d)}  max-solar hour={int(d.groupby('hr')['s'].mean().idxmax()):02d}  range {d['t'].min()}..{d['t'].max()}")
