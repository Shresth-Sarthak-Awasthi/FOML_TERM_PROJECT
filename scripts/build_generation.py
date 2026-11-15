"""Build canonical hourly generation table from 29 heterogeneous xlsx (IST confirmed).
- 28 monthly PI exports (Sheet1, 5-min or 10-sec) -> hourly means, keep fuel mix + inertia
- 1 combined 2024-25 'Report' file (already hourly; demand/wind/solar only)
- solar floored at 0 (sensor offset gives small negatives at night); n_samples carried per hour
Output: data/processed/generation_hourly.parquet
"""
import glob, os, re
import numpy as np, pandas as pd

DIR="data/demand_solar_wind"; OUT="data/processed"; os.makedirs(OUT, exist_ok=True)
NA=["#N/A","#N/A N/A","","NaN","Calculation Failed","No Data","Bad","Comm Fail"]
# PI Sheet1 positional cols -> canonical names (indices verified from header rows)
PI_COLS={0:"timestamp",1:"thermal_mw",2:"hydro_mw",3:"gas_mw",4:"nuclear_mw",5:"wind_mw",
         6:"solar_mw",10:"demand_mw",11:"intra_inertia",12:"er_inertia"}
VALCOLS=["demand_mw","wind_mw","solar_mw","thermal_mw","hydro_mw","gas_mw","nuclear_mw",
         "intra_inertia","er_inertia"]

frames=[]
for f in sorted(glob.glob(f"{DIR}/*.xlsx")):
    b=os.path.basename(f)
    if b.startswith("January 2024"):   # combined hourly 'Report' file
        d=pd.read_excel(f, sheet_name="Report", engine="openpyxl", na_values=NA)
        d.columns=[str(c).strip() for c in d.columns]
        d=d.rename(columns={"Timestamp":"timestamp","Demand (MW)":"demand_mw",
                            "Wind (MW)":"wind_mw","Solar (MW)":"solar_mw"})
        d["timestamp"]=pd.to_datetime(d["timestamp"].astype(str), format="%d-%m-%Y %H:%M:%S", errors="coerce")
        d=d.dropna(subset=["timestamp"])
        d=d[["timestamp","demand_mw","wind_mw","solar_mw"]]
        for c in VALCOLS:
            if c not in d: d[c]=np.nan
        d["n_samples"]=1
        frames.append(d); print(f"{b}: {len(d)} hourly rows (Report)"); continue
    # PI export
    raw=pd.read_excel(f, sheet_name="Sheet1", engine="openpyxl", header=None,
                      skiprows=2, usecols=list(PI_COLS), na_values=NA)
    raw.columns=[PI_COLS[i] for i in sorted(PI_COLS)]
    raw["timestamp"]=pd.to_datetime(raw["timestamp"], errors="coerce")
    raw=raw.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()
    for c in VALCOLS: raw[c]=pd.to_numeric(raw[c], errors="coerce")
    hourly=raw[VALCOLS].resample("1h").mean()
    hourly["n_samples"]=raw[VALCOLS[0]].resample("1h").count().astype("int32")
    hourly=hourly.reset_index()
    frames.append(hourly); print(f"{b}: {len(raw)} rows -> {len(hourly)} hourly")

g=pd.concat(frames, ignore_index=True).sort_values("timestamp")
g=g.drop_duplicates(subset="timestamp", keep="first").reset_index(drop=True)
g["solar_mw"]=g["solar_mw"].clip(lower=0)          # floor sensor-offset negatives
g=g[["timestamp"]+VALCOLS+["n_samples"]]
g.to_parquet(f"{OUT}/generation_hourly.parquet", compression="zstd", index=False)

full=pd.date_range(g["timestamp"].min(), g["timestamp"].max(), freq="1h")
missing=len(full)-g["timestamp"].nunique()
print(f"\nTOTAL {len(g):,} hourly rows  {g['timestamp'].min()}..{g['timestamp'].max()}")
print(f"expected hours={len(full):,}  missing={missing:,}")
print("non-null per column:"); print(g[VALCOLS].notna().sum())
print(f"-> {OUT}/generation_hourly.parquet")
