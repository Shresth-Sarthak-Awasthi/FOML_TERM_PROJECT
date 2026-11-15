"""Stage 5 model selection: for each representation, scan k with silhouette, GMM BIC, and
bootstrap stability (ARI) -> pick representation + k before committing. All reps standardized."""
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, MiniBatchKMeans
from sklearn.mixture import GaussianMixture
from sklearn.metrics import silhouette_score, adjusted_rand_score
rng=np.random.default_rng(0)
r=np.load("data/processed/representations.npz", allow_pickle=True)
def S(x): return StandardScaler().fit_transform(x)
reps={"physical":S(r["feat_physical"]), "pca":S(r["feat_pca"]), "dft":S(r["feat_dft"]),
      "cnn":S(r["feat_cnn"])}
reps["phys+cnn"]=np.hstack([reps["physical"], reps["cnn"]])
reps["phys+pca"]=np.hstack([reps["physical"], reps["pca"]])
N=len(r["feat_physical"]); KS=range(2,13)

def stability(X,k,B=8,frac=0.8):   # same algorithm (MiniBatchKMeans) for base and bootstrap
    base=MiniBatchKMeans(k,n_init=3,random_state=0).fit_predict(X)
    aris=[]
    for b in range(B):
        idx=rng.choice(N,int(frac*N),replace=False)
        lab=MiniBatchKMeans(k,n_init=3,random_state=b+1).fit_predict(X[idx])
        aris.append(adjusted_rand_score(base[idx],lab))
    return np.mean(aris)

print(f"{'rep':9s} {'k':>2s} {'silhouette':>10s} {'gmm_BIC':>12s} {'stability':>9s}")
best={}
for name,X in reps.items():
    sidx=rng.choice(N,2500,replace=False)
    for k in KS:
        km=KMeans(k,n_init=5,random_state=0).fit(X)
        sil=silhouette_score(X[sidx],km.labels_[sidx])
        bic=GaussianMixture(k,covariance_type="diag",random_state=0,reg_covar=1e-4).fit(X).bic(X)
        stab=stability(X,k)
        print(f"{name:9s} {k:>2d} {sil:>10.3f} {bic:>12.0f} {stab:>9.3f}")
        key=(name,k); best[key]=(sil,stab,bic)
    print()
# summary: best stability>=0.6 picks
print("=== configs with silhouette>0.15 AND stability>0.6 ===")
for (name,k),(sil,stab,bic) in sorted(best.items(), key=lambda kv:-(kv[1][0]+kv[1][1])):
    if sil>0.15 and stab>0.6: print(f"  {name} k={k}: sil={sil:.3f} stab={stab:.3f}")
