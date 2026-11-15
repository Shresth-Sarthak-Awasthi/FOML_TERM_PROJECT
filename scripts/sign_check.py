"""Verify the chained-clock sign: applying chain offsets must align each overlap to uHz.
chained_ts = nominal + offset (offsets: I0 II172 III236 IV555 V753 s, cumulative onto file I)."""
import numpy as np, pandas as pd
from datetime import datetime
DIR="data/pmu_frequency"
FIRST={"I":datetime(2020,12,20),"II":datetime(2021,8,1),"III":datetime(2022,1,19),
       "IV":datetime(2022,9,1),"V":datetime(2023,1,1)}
PATH={"I":"Frequency Data I.csv","II":"Frequency Data II.csv","III":"Frequency Data III.csv",
      "IV":"Frequency Data IV.csv","V":"Frequency Data V.csv"}
VCOL={"I":6,"II":2,"III":6,"IV":1,"V":6}
OFF={"I":0,"II":172,"III":236,"IV":555,"V":753}
def load(fk,t0,n):
    k=int((t0-FIRST[fk]).total_seconds())
    df=pd.read_csv(f"{DIR}/{PATH[fk]}",header=None,skiprows=1+k,nrows=n,usecols=[0,VCOL[fk]],
                   names=["ts","f"],na_values=["",'""'],dtype={"f":"float64"})
    epoch=pd.to_datetime(df["ts"]).to_numpy().astype("datetime64[s]").astype("int64")
    return pd.DataFrame({"cts":epoch+OFF[fk],"f":df["f"].to_numpy()})
PAIRS=[("I","II","2021-08-02"),("II","III","2022-01-20"),("III","IV","2022-09-02"),("IV","V","2023-01-03")]
print("pair     merged_secs  resid_std(Hz)  resid_mean(Hz)   verdict")
for A,B,d in PAIRS:
    a=load(A,pd.Timestamp(d),86400); b=load(B,pd.Timestamp(d),86400)
    m=a.merge(b,on="cts",suffixes=("_a","_b"))
    r=m["f_a"]-m["f_b"]
    sd=np.nanstd(r)
    print(f"{A}->{B:<4} {len(m):>10,}   {sd:>12.6f}   {np.nanmean(r):>12.6f}    {'OK (uHz)' if sd<1e-3 else 'WRONG SIGN/þ'}")
