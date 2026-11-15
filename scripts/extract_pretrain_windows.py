"""CNN pretraining corpus (advisor item 4): event-ALIGNED windows at the loose P=0.05 (~183k),
same wlen/distance as detection. Stores raw deviation windows + sign + epoch; normalization is
applied identically at train time. Random windows are NOT used (98% quiet -> events would be OOD)."""
import numpy as np, pandas as pd
from scipy.signal import find_peaks
from scipy.ndimage import median_filter

P=0.05; WLEN=1200; DIST=120; NMS=60; W_PRE=60; W_POST=240
df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","freq_hz","quality"])
ts=df["timestamp"].to_numpy(); epoch=ts.astype("datetime64[s]").astype("int64")
dev=(df["freq_hz"].to_numpy()-50.0).astype("float64")
usable=(df["quality"].to_numpy()==0)&~np.isnan(dev)
devi=pd.Series(np.where(usable,dev,np.nan)).interpolate(limit=5,limit_area="inside").to_numpy()
valid=~np.isnan(devi)
sm=median_filter(np.nan_to_num(devi,nan=0.0), size=5); N=len(dev)

def peaks(sig,sign):
    pk,pr=find_peaks(sig, prominence=P, distance=DIST, wlen=WLEN); m=valid[pk]
    return list(zip(pk[m],[sign]*m.sum(),pr["prominences"][m]))
cand=peaks(-sm,"under")+peaks(sm,"over")
cand.sort(key=lambda c:-c[2]); acc=[]; ai=np.array([],int)
for idx,sign,pr in cand:
    if ai.size and np.min(np.abs(ai-idx))<NMS: continue
    acc.append((idx,sign)); ai=np.append(ai,idx)
acc.sort(key=lambda c:c[0])
print(f"pretrain candidates (P={P}): {len(acc):,}")

wins=np.full((len(acc),W_PRE+W_POST),np.nan,"float32"); signs=[]; eps=[]
for k,(i,sign) in enumerate(acc):
    a=max(0,i-W_PRE); b=min(N,i+W_POST); off=a-(i-W_PRE)
    wins[k,off:off+(b-a)]=devi[a:b]; signs.append(sign); eps.append(int(epoch[i]))
np.savez_compressed("data/processed/pretrain_windows.npz",
                    windows=wins, sign=np.array(signs), epoch_s=np.array(eps))
print(f"saved {len(acc):,} windows -> data/processed/pretrain_windows.npz  "
      f"(NaN frac {np.isnan(wins).mean()*100:.2f}%)")
