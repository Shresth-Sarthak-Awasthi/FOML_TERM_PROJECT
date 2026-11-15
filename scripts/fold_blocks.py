"""Stronger per-file IST-offset probe: fold |Delta f| mod 900s over ~15 days of each file
from a clean mid-file window. A sharp peak => that second-of-block is where 15-min scheduling
steps land for that file; its distance from 0 is the file's offset vs an IST-block-aligned clock."""
import numpy as np, pandas as pd
from datetime import datetime, timedelta

DIR="data/pmu_frequency"
FIRST={"I":datetime(2020,12,20),"II":datetime(2021,8,1),"III":datetime(2022,1,19),
       "IV":datetime(2022,9,1),"V":datetime(2023,1,1)}
PATH={"I":"Frequency Data I.csv","II":"Frequency Data II.csv","III":"Frequency Data III.csv",
      "IV":"Frequency Data IV.csv","V":"Frequency Data V.csv"}
VCOL={"I":6,"II":2,"III":6,"IV":1,"V":6}
# clean mid-file start (well away from edges), 15 days each
WIN={"I":datetime(2021,3,1),"II":datetime(2021,10,1),"III":datetime(2022,4,1),
     "IV":datetime(2022,11,1),"V":datetime(2023,4,1)}
N=15*86400

def load(fkey,t0,n):
    k=int((t0-FIRST[fkey]).total_seconds())
    df=pd.read_csv(f"{DIR}/{PATH[fkey]}",header=None,skiprows=1+k,nrows=n,
                   usecols=[0,VCOL[fkey]],names=["ts","f"],na_values=["",'""'],dtype={"f":"float64"})
    assert pd.to_datetime(df["ts"].iloc[0])==pd.Timestamp(t0)
    return df["f"].to_numpy(), k

for fk in ["I","II","III","IV","V"]:
    a,k0=load(fk,WIN[fk],N)
    da=np.abs(np.diff(a))
    sec=(np.arange(len(da))+k0)%900
    prof=np.array([np.nanmean(da[sec==s]) for s in range(900)])
    # smooth circularly (+-5s) to beat noise
    sm=np.array([np.nanmean(np.take(prof,range(s-5,s+6),mode="wrap")) for s in range(900)])
    peak=int(np.nanargmax(sm)); med=np.nanmedian(sm); prom=sm[peak]/med
    top3=np.argsort(sm)[-3:][::-1]
    print(f"{fk:>3}: block-peak @ {peak:>3}s  (prom x{prom:.2f})  top3={list(top3)}  "
          f"valid_frac={np.mean(~np.isnan(a)):.3f}")
