"""Validate Stage-4 representations: shapes/alignment, 2-D PCA projections of each representation
coloured by depth & sign (structure check), CNN reconstruction examples, and top anomalies."""
import numpy as np, pandas as pd, torch
from sklearn.decomposition import PCA
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
FIG="data/processed/figs"
r=np.load("data/processed/representations.npz", allow_pickle=True)
ev=pd.read_parquet("data/processed/events.parquet")
assert (r["epoch_s"]==ev["epoch_s"].to_numpy()).all()
reps={"physical":r["feat_physical"],"pca":r["feat_pca"],"dft":r["feat_dft"],"cnn":r["feat_cnn"]}
for k,v in reps.items(): print(f"{k:9s} {v.shape}")
print("cnn_recon_pctile present:", "cnn_recon_pctile" in r.files)

depth=ev["abs_depth_hz"].to_numpy(); sign=(ev["sign"].to_numpy()=="over")
# 2-D PCA projection of each rep, coloured by depth and by sign
fig,ax=plt.subplots(2,4,figsize=(18,8))
for j,(k,v) in enumerate(reps.items()):
    xy=PCA(2).fit_transform(v)
    s0=ax[0,j].scatter(xy[:,0],xy[:,1],c=np.log1p(depth),s=2,cmap="viridis"); ax[0,j].set_title(f"{k} — log depth")
    ax[1,j].scatter(xy[:,0],xy[:,1],c=np.where(sign,"tab:red","tab:blue"),s=2,alpha=.4); ax[1,j].set_title(f"{k} — sign (r=over)")
    for a in (ax[0,j],ax[1,j]): a.set_xticks([]); a.set_yticks([])
plt.tight_layout(); plt.savefig(f"{FIG}/rep_projections.png",dpi=110); plt.close()

# CNN reconstructions: lowest & highest recon-error events
import torch.nn as nn, torch.nn.functional as F
device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
class AE(nn.Module):
    def __init__(s,z=16):
        super().__init__()
        s.e=nn.Sequential(nn.Conv1d(1,16,7,padding=3),nn.ReLU(),nn.MaxPool1d(2),nn.Conv1d(16,32,7,padding=3),nn.ReLU(),nn.MaxPool1d(2),nn.Conv1d(32,64,7,padding=3),nn.ReLU(),nn.MaxPool1d(2))
        s.fc=nn.Linear(64*37,z); s.dfc=nn.Linear(z,64*37)
        s.c1=nn.Conv1d(64,32,7,padding=3); s.c2=nn.Conv1d(32,16,7,padding=3); s.c3=nn.Conv1d(16,1,7,padding=3)
    def enc(s,x): return s.fc(s.e(x).flatten(1))
    def dec(s,z):
        h=s.dfc(z).view(-1,64,37)
        h=F.relu(s.c1(F.interpolate(h,size=75,mode="linear",align_corners=False)))
        h=F.relu(s.c2(F.interpolate(h,size=150,mode="linear",align_corners=False)))
        return s.c3(F.interpolate(h,size=300,mode="linear",align_corners=False))
    def forward(s,x): z=s.enc(x); return s.dec(z),z
net=AE().to(device); net.load_state_dict(torch.load("data/processed/cnn_encoder.pt")); net.eval()
Wn=r["windows_norm"].astype("float32"); rec=r["cnn_recon_error"]
order=np.argsort(rec); pick=np.r_[order[:5], order[-5:]]  # 5 best + 5 worst(anomalies)
t=np.arange(-60,240)
fig,ax=plt.subplots(2,5,figsize=(16,6))
with torch.no_grad():
    out,_=net(torch.from_numpy(Wn[pick]).unsqueeze(1).to(device)); out=out.cpu().numpy()[:,0]
for n,idx in enumerate(pick):
    a=ax[n//5,n%5]; a.plot(t,Wn[idx],lw=1,label="norm"); a.plot(t,out[n],lw=1,ls="--",label="recon")
    a.set_title(f"{'anomaly' if n>=5 else 'typical'}  err={rec[idx]:.3f}\n{ev.timestamp.iloc[idx]:%Y-%m-%d} {ev.sign.iloc[idx]}", fontsize=7)
    a.tick_params(labelsize=5)
ax[0,0].legend(fontsize=6); plt.tight_layout(); plt.savefig(f"{FIG}/cnn_reconstructions.png",dpi=110); plt.close()

print("\ntop-8 anomalies (highest CNN recon error):")
an=ev.assign(recon=rec, pct=r["cnn_recon_pctile"]).sort_values("recon",ascending=False)
for _,e in an.head(8).iterrows():
    print(f"  {e.timestamp}  {e.sign}  depth={e.depth_hz:+.3f} roc={e.max_rocof_hz_s:.3f} dur={e.duration_s}s no_rec={e.no_recovery} err={e.recon:.3f}")
print(f"\nfigures -> {FIG}/rep_projections.png, cnn_reconstructions.png")
