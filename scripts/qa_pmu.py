"""QA pass on the canonical PMU parquet: quality distribution, frozen-value runs,
extreme-value spike check, NaN run-length structure. Writes data/processed/pmu_qa.json."""
import json, numpy as np, pandas as pd

P="data/processed/pmu_frequency_1s.parquet"
df=pd.read_parquet(P, columns=["timestamp","freq_hz","quality","source"])
f=df["freq_hz"].to_numpy(); q=df["quality"].to_numpy(); src=df["source"].to_numpy()
n=len(f); isn=np.isnan(f)
out={"rows":int(n)}

# 1) quality distribution + usable mask
vc={int(k):int(v) for k,v in pd.Series(q).value_counts().items()}
usable=int((~isn & (q==0)).sum())
out["quality_value_counts"]=vc
out["nan"]=int(isn.sum())
out["bad_quality_with_value"]=int(((q!=0)&~isn).sum())
out["usable_mask(quality==0 & notna)"]={"rows":usable,"pct":round(100*usable/n,3)}

# helper: run-length encode a boolean array -> list of (start_idx, length) for True runs
def true_runs(b):
    if not b.any(): return np.empty(0,int), np.empty(0,int)
    d=np.diff(b.astype(np.int8))
    starts=np.where(d==1)[0]+1
    ends=np.where(d==-1)[0]+1
    if b[0]: starts=np.r_[0,starts]
    if b[-1]: ends=np.r_[ends,len(b)]
    return starts, ends-starts

# 2) frozen-value runs: consecutive identical freq (NaN breaks runs). run of length L -> L-1 equal steps
eq=np.zeros(n,bool); eq[1:]=(f[1:]==f[:-1])   # eq[i]=True means f[i]==f[i-1]
s,l=true_runs(eq); runlen=l+1                  # frozen-value run length in seconds
froz={}
for thr in (10,60,300):
    m=runlen>=thr
    froz[f">={thr}s"]={"runs":int(m.sum()),"seconds":int(runlen[m].sum())}
if len(runlen):
    i=int(np.argmax(runlen)); st=s[i]
    froz["longest"]={"seconds":int(runlen[i]),"value":float(f[st]),
                     "start":str(df['timestamp'].iloc[st]),"source":str(src[st])}
    # attribute frozen>=10s seconds by source
    big=runlen>=10
    bysrc={}
    for j in np.where(big)[0]:
        bysrc[str(src[s[j]])]=bysrc.get(str(src[s[j]]),0)+int(runlen[j])
    froz["seconds_by_source(>=10s)"]=bysrc
out["frozen_runs"]=froz

# 3) extremes: are min/max single-sample spikes or real nadir/peak?
def context(idx):
    lo=max(0,idx-3); hi=min(n,idx+4)
    return [None if np.isnan(x) else round(float(x),5) for x in f[lo:hi]]
imin=int(np.nanargmin(f)); imax=int(np.nanargmax(f))
out["extremes"]={"min":{"val":round(float(f[imin]),5),"at":str(df['timestamp'].iloc[imin]),
                        "source":str(src[imin]),"context_+-3s":context(imin)},
                 "max":{"val":round(float(f[imax]),5),"at":str(df['timestamp'].iloc[imax]),
                        "source":str(src[imax]),"context_+-3s":context(imax)}}

# 4) NaN run-length structure, per source
ns,nl=true_runs(isn)
out["nan_runs"]={"total_runs":int(len(nl)),
                 ">60s":int((nl>60).sum()),">1h":int((nl>3600).sum()),
                 "longest_s":int(nl.max()) if len(nl) else 0,
                 "longest_at":str(df['timestamp'].iloc[ns[int(np.argmax(nl))]]) if len(nl) else None}
# nan seconds by source
bysrc={}
for j in range(len(ns)):
    bysrc[str(src[ns[j]])]=bysrc.get(str(src[ns[j]]),0)+int(nl[j])
out["nan_runs"]["seconds_by_source"]=bysrc

json.dump(out, open("data/processed/pmu_qa.json","w"), indent=2)
print(json.dumps(out, indent=2))
