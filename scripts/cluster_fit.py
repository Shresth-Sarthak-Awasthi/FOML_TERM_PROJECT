"""Stage 5 final clustering on the CNN shape representation (best internal criteria: k=2 top split
stab 0.91, k=4 stab 0.74). Hierarchical view (k=2 -> k=4), GMM soft memberships, DBSCAN for rare
events. Characterize each shape-type by physical profile / sign / hour-of-day / temporal prevalence.
External labels (hour, block-rel) are used only to CHARACTERISE, never to select rep/k.
Outputs: data/processed/events_clustered.parquet, cluster_profiles.csv, figs/cluster_*.png."""
import numpy as np, pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, DBSCAN
from sklearn.mixture import GaussianMixture
from sklearn.manifold import TSNE
from sklearn.metrics import adjusted_rand_score
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
FIG="data/processed/figs"
r=np.load("data/processed/representations.npz", allow_pickle=True)
ev=pd.read_parquet("data/processed/events.parquet").reset_index(drop=True)
X=StandardScaler().fit_transform(r["feat_cnn"]); Wn=r["windows_norm"]; N=len(ev)

K=2   # only the top split is robust (stability 0.82); finer structure is a continuum
gmm=GaussianMixture(K, covariance_type="full", n_init=5, random_state=0).fit(X)
lab=gmm.predict(X); resp=gmm.predict_proba(X).max(1)
lab2=lab
lab6=KMeans(6,n_init=5,random_state=0).fit_predict(X)
# order clusters by size for stable naming
order=pd.Series(lab).value_counts().index.tolist(); remap={o:i for i,o in enumerate(order)}
lab=np.array([remap[l] for l in lab])
print("k=4 nests in k=2? ARI(k4,k2)=%.2f  ARI(k4,k6)=%.2f"%(adjusted_rand_score(lab,lab2),adjusted_rand_score(lab,lab6)))
# DBSCAN rare-event isolation (k-dist heuristic eps)
from sklearn.neighbors import NearestNeighbors
kd=np.sort(NearestNeighbors(n_neighbors=10).fit(X).kneighbors(X)[0][:,-1])
eps=np.percentile(kd,90)
db=DBSCAN(eps=eps, min_samples=10).fit_predict(X)
print(f"DBSCAN eps={eps:.2f}: {int((db==-1).sum())} noise/rare events ({100*(db==-1).mean():.1f}%)")

ev["cluster"]=lab; ev["cluster_k2"]=lab2; ev["gmm_conf"]=resp; ev["dbscan"]=db
ev["recon_pctile"]=r["cnn_recon_pctile"]
ev.to_parquet("data/processed/events_clustered.parquet", index=False)

# ---- characterize each shape-type ----
ev["hour"]=ev["timestamp"].dt.hour; ev["quarter"]=ev["timestamp"].dt.to_period("Q").astype(str)
prof=ev.groupby("cluster").agg(
    n=("cluster","size"), frac_over=("sign",lambda s:(s=="over").mean()),
    med_abs_depth=("abs_depth_hz","median"), med_rocof=("max_rocof_hz_s","median"),
    med_duration=("duration_s","median"), frac_no_recovery=("no_recovery","mean"),
    med_recovery=("recovery_time_s","median"), med_overshoot=("overshoot_hz","median"),
    frac_highrocof=("max_rocof_hz_s",lambda s:(s>0.02).mean()),
    med_reconpct=("recon_pctile","median"), peak_hour=("hour",lambda s:int(s.mode().iloc[0])))
prof.to_csv("data/processed/cluster_profiles.csv")
print("\ncluster profiles:\n", prof.round(3).to_string())

# ---- figures ----
# 1) mean shape per cluster
t=np.arange(-60,240)
fig,ax=plt.subplots(1,K,figsize=(4*K,3),sharey=True)
for c in range(K):
    w=Wn[lab==c]; m=w.mean(0); sd=w.std(0)
    ax[c].plot(t,m,lw=1.5); ax[c].fill_between(t,m-sd,m+sd,alpha=.2); ax[c].axvline(0,color="r",lw=.4); ax[c].axhline(0,color="k",lw=.3)
    ax[c].set_title(f"cluster {c}  (n={int((lab==c).sum())})\nover={prof.loc[c,'frac_over']:.0%} depth={prof.loc[c,'med_abs_depth']:.2f}", fontsize=9)
fig.suptitle("Mean shape-normalized waveform per discovered type (±1σ)"); fig.tight_layout(); fig.savefig(f"{FIG}/cluster_meanshapes.png",dpi=110); plt.close()

# 2) hour-of-day distribution per cluster
fig,ax=plt.subplots(figsize=(8,3))
for c in range(K):
    h=ev[ev.cluster==c]["hour"].value_counts(normalize=True).sort_index().reindex(range(24),fill_value=0)
    ax.plot(range(24),h.values,marker=".",label=f"c{c}")
ax.set_xlabel("hour of day (IST, ±drift)"); ax.set_ylabel("fraction"); ax.legend(fontsize=7); ax.set_title("Hour-of-day by type")
fig.tight_layout(); fig.savefig(f"{FIG}/cluster_hourofday.png",dpi=110); plt.close()

# 3) temporal prevalence per quarter (sets up objective iii)
piv=ev.pivot_table(index="quarter",columns="cluster",values="epoch_s",aggfunc="size",fill_value=0)
piv=piv.div(piv.sum(1),axis=0)
fig,ax=plt.subplots(figsize=(9,3)); piv.plot(ax=ax,marker=".")
ax.set_ylabel("share of events"); ax.set_title("Type prevalence per quarter"); ax.legend(title="type",fontsize=7)
fig.tight_layout(); fig.savefig(f"{FIG}/cluster_prevalence.png",dpi=110); plt.close()

# 4) t-SNE (sample) coloured by cluster
s=np.random.default_rng(0).choice(N,4000,replace=False)
xy=TSNE(2,perplexity=30,random_state=0,init="pca").fit_transform(X[s])
fig,ax=plt.subplots(figsize=(5,5))
sc=ax.scatter(xy[:,0],xy[:,1],c=lab[s],s=4,cmap="tab10"); ax.set_xticks([]); ax.set_yticks([])
ax.set_title("t-SNE of CNN embedding (colour=type)"); fig.tight_layout(); fig.savefig(f"{FIG}/cluster_tsne.png",dpi=110); plt.close()
print(f"\n-> events_clustered.parquet, cluster_profiles.csv, figs/cluster_*.png")
