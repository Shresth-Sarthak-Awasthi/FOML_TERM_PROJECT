"""Build canonical PMU frequency series from the 5 heterogeneous CSVs.
- per-file schema map; read exactly the COMPLETE data-row count via a `head` pipe
  (I & III crashed mid-row -> their final line is partial garbage; head stops before it,
   so the C parser never sees the trailing Java stack trace)
- PRIMARY timeline = chained clock: timestamp = nominal + constant per-file offset
  (I:0 II:+172 III:+236 IV:+555 V:+753 s, from measured overlap lags, sign-verified to uHz).
  This removes the time-TRENDING (0->753 s) PMU<->generation misalignment, leaving one unknown
  constant offset from true IST. Nominal stamp kept as `timestamp_nominal` (provenance).
- ownership cut on the chained clock at each next file's chained start -> contiguous, gapless,
  seams physically continuous (overlap values match to uHz).
Output: data/processed/pmu_frequency_1s.parquet
  [timestamp, freq_hz, quality, source, timestamp_nominal, seam]
NOTE: absolute IST offset of the chained clock is unknown (<= ~13 min); timestamps are relative-
consistent across the whole series. See scripts/anchor_offset.py if an absolute anchor is pinned.
"""
import json, os, subprocess
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq

DIR="data/pmu_frequency"; OUT="data/processed"; os.makedirs(OUT, exist_ok=True)
OFF={"I":0,"II":172,"III":236,"IV":555,"V":753}          # seconds to add to nominal -> chained
NOM_FIRST={"I":"2020-12-20 00:00:00","II":"2021-08-01 00:00:00","III":"2022-01-19 00:00:00",
           "IV":"2022-09-01 00:00:00","V":"2023-01-01 00:00:00"}
# file: key, filename, usecols[ts,val(,qual)], names, nrows(complete data rows)
SPEC=[
 ("I",  "Frequency Data I.csv",   [0,6,7], ["ts","f","q"], 19999942),
 ("II", "Frequency Data II.csv",  [0,2,3], ["ts","f","q"], 15552000),
 ("III","Frequency Data III.csv", [0,6,7], ["ts","f","q"], 19999958),
 ("IV", "Frequency Data IV.csv",  [0,1],   ["ts","f"],     13651200),
 ("V",  "Frequency Data V.csv",   [0,6,7], ["ts","f","q"], 19999986),
]
ORDER=[s[0] for s in SPEC]
# chained upper bound (exclusive) for each file = next file's chained start; V keeps all
NEXT_CSTART={}
for i,k in enumerate(ORDER[:-1]):
    nk=ORDER[i+1]
    NEXT_CSTART[k]=pd.Timestamp(NOM_FIRST[nk])+pd.Timedelta(OFF[nk],"s")
HANDOFFS=list(NEXT_CSTART.values())   # 4 chained handoff instants

schema=pa.schema([("timestamp",pa.timestamp("s")),("freq_hz",pa.float64()),
                  ("quality",pa.int8()),("source",pa.string()),
                  ("timestamp_nominal",pa.timestamp("s")),("seam",pa.bool_())])
writer=pq.ParquetWriter(f"{OUT}/pmu_frequency_1s.parquet", schema, compression="zstd")
handoff_ts=pd.DatetimeIndex(HANDOFFS)
stats={}
for key,fn,usecols,names,nrows in SPEC:
    off=pd.Timedelta(OFF[key],"s"); ub=NEXT_CSTART.get(key)
    n=nnan=nbadq=nbadq_val=0; tmin=tmax=None
    proc=subprocess.Popen(["head","-n",str(1+nrows),f"{DIR}/{fn}"], stdout=subprocess.PIPE)
    it=pd.read_csv(proc.stdout, header=None, skiprows=1, usecols=usecols, names=names,
                   na_values=["",'""'], dtype={"f":"float64"}, chunksize=4_000_000)
    for ch in it:
        nom=pd.to_datetime(ch["ts"], format="%Y-%m-%d %H:%M:%S")
        cts=nom+off
        m=(cts<ub).to_numpy() if ub is not None else np.ones(len(cts),dtype=bool)
        if not m.any(): continue
        cts=cts[m]; nom=nom[m]; f=ch["f"].to_numpy()[m]
        q=(ch["q"].fillna(0).astype("int8").to_numpy()[m] if "q" in names
           else np.zeros(m.sum(),dtype="int8"))
        seam=np.zeros(len(cts),dtype=bool)
        for h in handoff_ts:
            seam |= (np.abs((cts-h).dt.total_seconds().to_numpy())<=2)
        tb=pa.table({"timestamp":cts.dt.floor("s").to_numpy(),"freq_hz":f,"quality":q,
                     "source":np.full(len(cts),key),
                     "timestamp_nominal":nom.dt.floor("s").to_numpy(),"seam":seam}, schema=schema)
        writer.write_table(tb)
        n+=len(cts); nnan+=int(np.isnan(f).sum()); nbadq+=int((q!=0).sum())
        nbadq_val+=int(((q!=0)&~np.isnan(f)).sum())
        tmin=cts.min() if tmin is None else min(tmin,cts.min()); tmax=cts.max() if tmax is None else max(tmax,cts.max())
    proc.stdout.close(); proc.wait()
    stats[key]={"rows":n,"nan":nnan,"nan_pct":round(100*nnan/n,3),"bad_quality":nbadq,
                "bad_quality_with_value":nbadq_val,"chain_offset_s":OFF[key],
                "coverage_chained":[str(tmin),str(tmax)]}
    print(f"{key}: rows={n:,} nan={nnan:,} ({100*nnan/n:.2f}%) badQ={nbadq:,} (valued {nbadq_val:,}) "
          f"cov_chained={tmin}..{tmax}")
writer.close()
json.dump({"primary_clock":"chained (nominal + chain_offset_s); unknown constant offset from IST",
           "offsets_s":OFF,"handoffs_chained":[str(h) for h in HANDOFFS],"per_file":stats},
          open(f"{OUT}/pmu_build_stats.json","w"), indent=2, default=str)
print(f"TOTAL rows={sum(s['rows'] for s in stats.values()):,}  -> {OUT}/pmu_frequency_1s.parquet")
