# Representation Stage (objective ii-a)

Four **complementary** representations of the 19,352 events, for the clustering stage to compare.
Scripts: `scripts/block_phase_months.py` (drift/phase), `extract_pretrain_windows.py`,
`build_representations.py` (physical/PCA/DFT), `train_cnn.py` (CNN), `validate_representations.py`.
Output: `data/processed/representations.npz` (+ `cnn_encoder.pt`, `block_phase_by_month.json`,
`figs/{pca_explained,rep_projections,cnn_reconstructions}.png`).

## Shared design (advisor-reviewed)
- **Shape-normalized waveforms** for PCA/DFT/CNN: flip over→under (×−1), **detrend (linear)** to
  remove the ~linear post-event block ramp, then divide by the **event-local** max excursion
  (t=−10..+60 s) and clip to ±5 → these reps encode **event morphology**, not sign, depth, or the
  following block ramp. (This recipe was finalized in Stage 5 after clustering diagnostics showed a
  plain max-excursion normalization let the post-event ramp dominate the shape; see `CLUSTERING.md`.)
- **No time-confounded features** in any clustering input: `mod900_s` (raw), `inter_event_s`,
  `source`, `epoch_s`, `timestamp` are metadata only. Block timing enters **only** as a
  **drift-corrected block-relative** position (`mod900 − month's 900-s phase`, sin/cos), because the
  chained clock drifts ~−30 s/month (see `EVENTS.md`).

## The four representations (`representations.npz`, all N=19,352)
| key | dim | content |
|-----|-----|---------|
| `feat_physical` | 11 | log|depth|, log prominence, log RoCoF, log time-to-ext, log duration, signed-log area, log|overshoot|, censored recovery-time (+`no_recovery` flag), block-relative sin/cos. Heavy-tails log1p'd; standardized. (No `sign`/`quality_frac` — see Stage 5.) |
| `feat_pca` | 29 | PCA/KLT of detrended normalized windows, 99% energy. |
| `feat_dft` | 40 | rFFT magnitude of **detrended + Hann-tapered** normalized windows (low-freq bins, log1p, standardized). |
| `feat_cnn` | 16 | self-supervised 1-D conv **masked-reconstruction autoencoder** (ROCm GPU), pretrained on 181,748 P=0.05 event-aligned windows, **ISO-week time-block** split; embeds the events. |
Plus `cnn_recon_error` / `cnn_recon_pctile` (anomaly score), `windows_norm`, `epoch_s`, `sign`.

## Validation (`figs/`)
- **2-D projections**: `feat_physical` separates by sign + depth (as intended); `feat_pca/dft/cnn`
  mix sign & depth → they encode **shape** (complementary to physical). Waveform clouds are diffuse
  in 2-D (continuous shape variation; clustering works in full dim).
- **CNN reconstructions**: typical events reconstructed near-perfectly (err≈0); top anomalies are all
  `no_recovery`, long sustained / oscillatory / clipped shapes — sensible rare-event flags.
- PCA 99% at 7 comps (PC1 93%).

## Next (Stage 5 — clustering)
Run k-means / GMM-EM / DBSCAN / hierarchical on each representation (and sensible concatenations);
pick k by BIC/AIC + silhouette + bootstrap stability; visualize with t-SNE/UMAP; validate clusters
against hour-of-day, drift-corrected block-relative periodicity, and the anomaly score.
Keep the representation giving the most stable, physically meaningful clusters.
