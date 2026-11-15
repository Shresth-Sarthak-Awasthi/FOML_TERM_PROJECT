"""Stage 4b: self-supervised 1-D CNN encoder (ROCm GPU). Masked-reconstruction conv autoencoder,
pretrained on 181k P=0.05 event-aligned windows (same shape-normalization), ISO-week time-block
train/val split (60-s NMS overlaps would leak a random split). Embeds the 19,352 P=0.15 events;
reconstruction-error percentile = anomaly score. Adds feat_cnn/recon to representations.npz."""
import numpy as np, pandas as pd, torch, torch.nn as nn, torch.nn.functional as F
from scipy.signal import detrend
SEED=0; torch.manual_seed(SEED); np.random.seed(SEED)
dev=torch.device("cuda" if torch.cuda.is_available() else "cpu"); print("device:", dev)

def shape_norm(W, sign):
    w=pd.DataFrame(W).interpolate(axis=1, limit_direction="both").to_numpy().copy()
    over=(np.asarray(sign)=="over"); w[over]=-w[over]
    w=detrend(w,axis=1,type="linear")                       # remove ~linear post-event block ramp
    amp=np.max(np.abs(w[:,50:121]),axis=1,keepdims=True)    # event-LOCAL scale t=-10..+60s
    return np.clip(w/np.maximum(amp,1e-3),-5,5).astype("float32")

pt=np.load("data/processed/pretrain_windows.npz")
Xp=shape_norm(pt["windows"], pt["sign"]); ep=pt["epoch_s"]
rep=np.load("data/processed/representations.npz", allow_pickle=True)
Xe=rep["windows_norm"].astype("float32")                      # already normalized event windows
# ISO-week time-block split on pretrain
wk=pd.to_datetime(ep, unit="s").isocalendar(); wkid=(wk.year*54+wk.week).to_numpy()
uw=np.unique(wkid); rng=np.random.default_rng(SEED); val_wk=set(rng.choice(uw,int(len(uw)*0.15),replace=False))
vm=np.array([w in val_wk for w in wkid]); Xtr,Xva=Xp[~vm],Xp[vm]
print(f"pretrain {len(Xp):,}  train {len(Xtr):,}  val {len(Xva):,}  ({len(val_wk)} val weeks)")

class AE(nn.Module):
    def __init__(s, z=16):
        super().__init__()
        s.e=nn.Sequential(nn.Conv1d(1,16,7,padding=3),nn.ReLU(),nn.MaxPool1d(2),   #150
                          nn.Conv1d(16,32,7,padding=3),nn.ReLU(),nn.MaxPool1d(2),  #75
                          nn.Conv1d(32,64,7,padding=3),nn.ReLU(),nn.MaxPool1d(2))  #37
        s.fc=nn.Linear(64*37,z); s.dfc=nn.Linear(z,64*37)
        s.c1=nn.Conv1d(64,32,7,padding=3); s.c2=nn.Conv1d(32,16,7,padding=3); s.c3=nn.Conv1d(16,1,7,padding=3)
    def enc(s,x): return s.fc(s.e(x).flatten(1))
    def dec(s,z):
        h=s.dfc(z).view(-1,64,37)
        h=F.relu(s.c1(F.interpolate(h,size=75, mode="linear",align_corners=False)))
        h=F.relu(s.c2(F.interpolate(h,size=150,mode="linear",align_corners=False)))
        return s.c3(F.interpolate(h,size=300,mode="linear",align_corners=False))
    def forward(s,x): z=s.enc(x); return s.dec(z), z

def batches(X, bs, shuffle):
    idx=np.random.permutation(len(X)) if shuffle else np.arange(len(X))
    for i in range(0,len(X),bs): yield torch.from_numpy(X[idx[i:i+bs]]).unsqueeze(1).to(dev)

def mask(x):  # zero a random contiguous 20% segment (masked reconstruction)
    x=x.clone(); L=x.shape[-1]; m=int(.2*L)
    for b in range(x.shape[0]):
        s=np.random.randint(0,L-m); x[b,:,s:s+m]=0.0
    return x

net=AE().to(dev); opt=torch.optim.Adam(net.parameters(),1e-3)
best=1e9; patience=0; BS=512
for epoch in range(40):
    net.train(); tl=0
    for xb in batches(Xtr,BS,True):
        opt.zero_grad(); out,_=net(mask(xb)); loss=F.mse_loss(out,xb); loss.backward(); opt.step()
        tl+=loss.item()*len(xb)
    net.eval(); vl=0
    with torch.no_grad():
        for xb in batches(Xva,BS,False): out,_=net(xb); vl+=F.mse_loss(out,xb).item()*len(xb)
    vl/=len(Xva); tl/=len(Xtr)
    print(f"  epoch {epoch:2d}  train {tl:.5f}  val {vl:.5f}")
    if vl<best-1e-5: best=vl; patience=0; torch.save(net.state_dict(),"data/processed/cnn_encoder.pt")
    else:
        patience+=1
        if patience>=5: print("  early stop"); break
net.load_state_dict(torch.load("data/processed/cnn_encoder.pt")); net.eval()

# embed events + reconstruction error (no masking at inference)
emb=[]; rec=[]
with torch.no_grad():
    for i in range(0,len(Xe),1024):
        xb=torch.from_numpy(Xe[i:i+1024]).unsqueeze(1).to(dev); out,z=net(xb)
        emb.append(z.cpu().numpy()); rec.append(((out-xb)**2).mean((1,2)).cpu().numpy())
feat_cnn=np.concatenate(emb); recon=np.concatenate(rec)
recon_pct=pd.Series(recon).rank(pct=True).to_numpy()
print(f"feat_cnn {feat_cnn.shape}  recon_err median={np.median(recon):.4f} max={recon.max():.4f}")

d=dict(rep); d.update(feat_cnn=feat_cnn.astype("float32"),
        cnn_recon_error=recon.astype("float32"), cnn_recon_pctile=recon_pct.astype("float32"))
np.savez_compressed("data/processed/representations.npz", **d)
print("-> added feat_cnn + anomaly score to representations.npz ; weights -> cnn_encoder.pt")
