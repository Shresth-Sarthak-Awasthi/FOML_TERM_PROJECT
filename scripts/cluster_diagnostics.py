"""Advisor checks before choosing rep/k:
(1) does physical k=6 just reproduce sign x no_recovery / depth bins?
(2) is the waveform k=2 split just event-dominated vs ramp-dominated (normalization artifact)?"""
import numpy as np, pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
r=np.load("data/processed/representations.npz", allow_pickle=True)
ev=pd.read_parquet("data/processed/events.parquet")
def S(x): return StandardScaler().fit_transform(x)

# (1) physical k=6 vs discrete cells / depth
phys=S(r["feat_physical"]); lab=KMeans(6,n_init=5,random_state=0).fit_predict(phys)
sign=(ev["sign"]=="over").to_numpy().astype(int); norec=ev["no_recovery"].to_numpy().astype(int)
cell=sign*2+norec
dep_t=pd.qcut(ev["abs_depth_hz"],3,labels=[0,1,2]).astype(int).to_numpy()
print("(1) physical k=6:")
print(f"   ARI vs sign×no_recovery (4 cells): {adjusted_rand_score(cell,lab):.3f}")
print(f"   ARI vs sign only:                  {adjusted_rand_score(sign,lab):.3f}")
print(f"   ARI vs depth-tercile:              {adjusted_rand_score(dep_t,lab):.3f}")
print(f"   ARI vs (sign,depth-tercile) 6cell: {adjusted_rand_score(sign*3+dep_t,lab):.3f}")
ct=pd.crosstab(lab, pd.Series(cell,name='sign*2+norec')); print("   crosstab cluster × cell:\n", ct.to_string())

# (2) r = |w[60]-premed| / max|w-premed|  (event-peak share of window excursion)
W=np.load("data/processed/event_windows.npz")["windows"].astype("float64")
W=pd.DataFrame(W).interpolate(axis=1,limit_direction="both").to_numpy()
premed=np.median(W[:,0:50],axis=1,keepdims=True); Wc=W-premed
rr=np.abs(Wc[:,60])/np.maximum(np.max(np.abs(Wc),axis=1),1e-9)
print(f"\n(2) r = |w[t=0]| / max|w| :  median={np.median(rr):.2f}  frac r<0.3: {np.mean(rr<0.3):.2f}  frac r>0.5: {np.mean(rr>0.5):.2f}")
for nm in ("dft","cnn"):
    k2=KMeans(2,n_init=5,random_state=0).fit_predict(S(r[f"feat_{nm}"]))
    ct=pd.crosstab(k2, pd.Series(rr>0.5,name="r>0.5"))
    # fraction of each k2 cluster that is ramp-dominated (r<0.3)
    frac_ramp=[np.mean(rr[k2==c]<0.3) for c in (0,1)]
    print(f"   {nm} k=2: cluster ramp-frac(r<0.3)={np.round(frac_ramp,2)}  ARI(k2, r>0.5)={adjusted_rand_score((rr>0.5).astype(int),k2):.3f}")
