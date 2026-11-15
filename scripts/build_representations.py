"""Stage 4a: physical, PCA, DFT representations of the 19,352 events (advisor items 1,2,3,5).
- waveform inputs SHAPE-NORMALIZED (flip over->under, subtract in-window pre-median [-60..-11s],
  divide by |extremum-premedian|) so PCA/DFT/CNN don't just re-encode sign/depth.
- time-confounded fields are metadata only; block timing enters as DRIFT-CORRECTED block-relative sin/cos.
- physical features: heavy-tailed -> log1p/signed-log1p; recovery_time CENSORED (flag, no 300-impute).
Outputs data/processed/representations.npz (+ figs/pca_explained.png, figs/recon stays for CNN stage).
"""
import json, numpy as np, pandas as pd
from scipy.signal import detrend
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

ev=pd.read_parquet("data/processed/events.parquet")
z=np.load("data/processed/event_windows.npz"); W=z["windows"].astype("float64"); epoch=z["epoch_s"]
bp=json.load(open("data/processed/block_phase_by_month.json"))

# ---- shape-normalized windows (shared recipe) ----
def shape_norm(W, sign):
    w=pd.DataFrame(W).interpolate(axis=1, limit_direction="both").to_numpy().copy()
    over=(np.asarray(sign)=="over"); w[over]=-w[over]
    w=detrend(w, axis=1, type="linear")                    # remove the ~linear post-event block ramp
    amp=np.max(np.abs(w[:,50:121]), axis=1, keepdims=True)  # event-LOCAL scale t=-10..+60s
    return np.clip(w/np.maximum(amp,1e-3), -5, 5)           # -> isolates EVENT morphology
Wn=shape_norm(W, ev["sign"].to_numpy())
print("normalized windows:", Wn.shape, " mean extremum (should be ~-1):", round(Wn[:,60].mean(),3))

# ---- PCA (keep 99% energy) ----
pca=PCA(n_components=0.99, svd_solver="full").fit(Wn)
feat_pca=pca.transform(Wn)
print(f"PCA: {feat_pca.shape[1]} comps for 99% energy (PC1 evr={pca.explained_variance_ratio_[0]:.2f})")

# ---- DFT (detrend + Hann before rFFT) ----
han=np.hanning(Wn.shape[1])
Wd=detrend(Wn, axis=1, type="linear")*han
mag=np.abs(np.fft.rfft(Wd, axis=1))          # 151 bins
feat_dft=np.log1p(mag[:,:40])                # low-freq shape; log-scaled
feat_dft=StandardScaler().fit_transform(feat_dft)
print("DFT feats:", feat_dft.shape)

# ---- physical features (items 1,5) ----
def slog1p(x): return np.sign(x)*np.log1p(np.abs(x))
mon=ev["timestamp"].dt.to_period("M").astype(str)
ph900=mon.map(lambda m: bp[m]["P900"]["phase_s"]).to_numpy()
rel=(ev["mod900_s"].to_numpy()-ph900)%900                      # drift-corrected block-relative pos
rec=ev["recovery_time_s"].to_numpy(dtype="float64")
rec_med=np.nanmedian(rec[ev["no_recovery"].to_numpy()==False])
rec_log=np.where(ev["no_recovery"].to_numpy(), np.log1p(rec_med), np.log1p(np.nan_to_num(rec, nan=rec_med)))
# physical clustering features: NO sign (stratify instead) and NO quality_frac (data-quality
# nuisance + time-confounded). no_recovery kept (physical) but continuous features carry the geometry.
feat=pd.DataFrame({
  "log_abs_depth": np.log1p(ev["abs_depth_hz"]),
  "log_prominence": np.log1p(ev["prominence_hz"]),
  "log_max_rocof": np.log1p(ev["max_rocof_hz_s"].fillna(0.0)),
  "log_time_to_ext": np.log1p(ev["time_to_ext_s"]),
  "log_duration": np.log1p(ev["duration_s"]),
  "slog_area": slog1p(ev["area_hz_s"]),
  "log_abs_overshoot": np.log1p(ev["overshoot_hz"].abs()),
  "rec_time_log": rec_log, "no_recovery": ev["no_recovery"].astype(float),
  "blockrel_sin": np.sin(2*np.pi*rel/900), "blockrel_cos": np.cos(2*np.pi*rel/900),
})
pnames=list(feat.columns)
feat_physical=StandardScaler().fit_transform(feat.to_numpy())
print("physical feats:", feat_physical.shape, pnames)

np.savez_compressed("data/processed/representations.npz",
    windows_norm=Wn.astype("float32"), epoch_s=epoch, sign=ev["sign"].to_numpy(),
    feat_physical=feat_physical.astype("float32"), physical_names=np.array(pnames),
    feat_pca=feat_pca.astype("float32"), pca_evr=pca.explained_variance_ratio_.astype("float32"),
    feat_dft=feat_dft.astype("float32"))
plt.figure(figsize=(6,3)); plt.plot(np.cumsum(pca.explained_variance_ratio_),marker=".")
plt.axhline(.99,color="r",ls="--"); plt.xlabel("PCA component"); plt.ylabel("cum. explained var")
plt.title(f"PCA on shape-normalized windows ({feat_pca.shape[1]} comps @99%)"); plt.tight_layout()
plt.savefig("data/processed/figs/pca_explained.png",dpi=110); plt.close()
print("-> data/processed/representations.npz (physical/pca/dft); CNN added by train_cnn.py")
