"""Item 1: is the inter-file clock offset constant or drifting, and what sign?
 For each overlap, at several 1-day windows, brute-force the integer shift s minimizing
 std(a - shift(b)); report shift, residual std/mean at best shift vs at 0.
Item 5 (generation): timezone via hour-of-day of max solar (expect ~12-13 IST)."""
import numpy as np, pandas as pd, openpyxl, glob, os
from datetime import datetime

DIR="data/pmu_frequency"
FIRST={"I":datetime(2020,12,20),"II":datetime(2021,8,1),"III":datetime(2022,1,19),
       "IV":datetime(2022,9,1),"V":datetime(2023,1,1)}
PATH={"I":"Frequency Data I.csv","II":"Frequency Data II.csv","III":"Frequency Data III.csv",
      "IV":"Frequency Data IV.csv","V":"Frequency Data V.csv"}
VCOL={"I":6,"II":2,"III":6,"IV":1,"V":6}

def load(fk,t0,n):
    k=int((t0-FIRST[fk]).total_seconds())
    df=pd.read_csv(f"{DIR}/{PATH[fk]}",header=None,skiprows=1+k,nrows=n,
                   usecols=[0,VCOL[fk]],names=["ts","f"],na_values=["",'""'],dtype={"f":"float64"})
    assert pd.to_datetime(df["ts"].iloc[0])==pd.Timestamp(t0)
    return df["f"].to_numpy()

def best_shift(a,b,rng=450):
    M=len(a); best=(1e9,0)
    for s in range(-rng,rng+1):
        if s>=0: d=a[s:]-b[:M-s] if s>0 else a-b
        else:    d=a[:M+s]-b[-s:]
        sd=np.nanstd(d)
        if sd<best[0]: best=(sd,s)
    sd0=np.nanstd(a-b)
    # residual mean at best shift
    s=best[1]
    d = (a[s:]-b[:M-s]) if s>0 else (a-b if s==0 else a[:M+s]-b[-s:])
    return best[1],best[0],np.nanmean(d),sd0

OVL={"I_II":("I","II",["2021-08-02","2021-08-06"]),
     "II_III":("II","III",["2022-01-20","2022-01-26"]),
     "III_IV":("III","IV",["2022-09-02","2022-09-06"]),
     "IV_V":("IV","V",["2023-01-03","2023-01-17","2023-02-02"])}
print("=== Item 1: inter-file shift per day (drift check) ===")
print("overlap   day          best_shift(s)  resid_std@best(Hz)  resid_mean(Hz)  std@0(Hz)")
for name,(A,B,days) in OVL.items():
    for d in days:
        a=load(A,pd.Timestamp(d),86400); b=load(B,pd.Timestamp(d),86400)
        s,sd,mn,sd0=best_shift(a,b)
        print(f"{name:<8}  {d}   {s:>8d}       {sd:>14.5f}    {mn:>12.5f}   {sd0:>8.5f}")

print("\n=== Item 5: generation timezone (hour-of-day of max solar; expect 12-13 IST) ===")
def solar_peak(f):
    wb=openpyxl.load_workbook(f,read_only=True,data_only=True)
    if "Sheet1" in wb.sheetnames:    # PI export: col0=Time, col6=ALL_IND_SOLAR
        ws=wb["Sheet1"]; it=ws.iter_rows(values_only=True); next(it); next(it)
        ts=[]; sol=[]
        for r in it:
            if r[0] is None: continue
            ts.append(r[0]); sol.append(r[6])
    else:                            # Report sheet: Timestamp, Demand, Wind, Solar, Total
        ws=wb["Report"]; it=ws.iter_rows(values_only=True); next(it)
        ts=[]; sol=[]
        for r in it:
            if r[0] is None: continue
            ts.append(pd.to_datetime(r[0],format="%d-%m-%Y %H:%M:%S")); sol.append(r[3])
    wb.close()
    df=pd.DataFrame({"t":pd.to_datetime(ts),"s":pd.to_numeric(sol,errors="coerce")})
    df["hr"]=df["t"].dt.hour
    prof=df.groupby("hr")["s"].mean()
    return int(prof.idxmax()), prof
for f in ["data/demand_solar_wind/September 2021.xlsx",
          "data/demand_solar_wind/June 2023.xlsx",
          "data/demand_solar_wind/January 2024- June 2025.xlsx"]:
    h,prof=solar_peak(f)
    print(f"  {os.path.basename(f):<34} max-solar hour = {h:02d}:00   (06h={prof.get(6,float('nan')):.0f} 12h={prof.get(12,float('nan')):.0f} 18h={prof.get(18,float('nan')):.0f} 00h={prof.get(0,float('nan')):.0f})")
