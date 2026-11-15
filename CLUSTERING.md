# Clustering / Event-Type Discovery (objective ii-b)

Scripts: `scripts/cluster_select.py` (model selection), `cluster_diagnostics.py` (artifact checks),
`cluster_fit.py` (final fit + characterization). Outputs: `data/processed/events_clustered.parquet`,
`cluster_profiles.csv`, `figs/cluster_*.png`.

## Headline finding: the events are a CONTINUUM, not crisp discrete types
Selection scan (silhouette + bootstrap stability + GMM BIC, each representation, k=2..12,
**internal criteria only, before any external label**):
- Silhouette is weak everywhere (≤0.25 beyond k=2); GMM BIC has no clean minimum.
- Finer structure (k≥3) is **unstable** (bootstrap ARI <0.5) in every representation.
- So there is **no robust partition into 4+ physically-distinct types.** This matches the proposal's
  own caution that t-SNE/UMAP can suggest structure that isn't there — confirmed empirically.

Two artifacts were found and fixed first (`cluster_diagnostics.py`):
1. Physical-feature clustering was just reproducing `sign × no_recovery` (ARI 0.77) → **dropped
   `sign` (stratify/cross-tab instead) and `quality_frac`** (data-quality nuisance, time-confounded).
2. Waveform clusters were splitting on the **post-event block ramp**, not the event (k=2 ARI 0.59
   vs a ramp indicator) → windows now **detrended + event-locally normalized** so morphology, not the
   following ramp, drives the shape reps. Representation chosen = **CNN** (strongest internal scores).

## The one robust result: a k=2 morphological dichotomy (stability 0.82)
| family | n | share | mean shape | over | med |depth| | no_recovery | anomaly pct |
|--------|---|-------|-----------|------|-----------|-------------|-------------|
| 0 — single recovering excursion | 12,732 | 66% | dip → monotonic recovery | 49% | 0.165 Hz | 35% | 0.34 |
| 1 — double-dip / sustained excursion | 6,620 | 34% | dip → partial recovery → 2nd dip | 55% | 0.165 Hz | 42% | 0.80 |

- Physical severity (depth, RoCoF, duration) is **~identical across families** — they differ in
  *morphology / recovery pattern*, not magnitude. (`figs/cluster_meanshapes.png`.)
- **Family mix is stable over time** (~66/34 every quarter, `figs/cluster_prevalence.png`) → event
  *type composition did not shift*; the multi-year **rate** rise (Stage 3) is the objective-(iii)
  signal and affects both families. Both peak in the morning hour (`figs/cluster_hourofday.png`).

## Distinctive subsets (edge-cases, not "types")
- **35 sharp high-RoCoF events** (>0.02 Hz/s) — deep V-nadirs; possibly NE-local (per proposal).
- **~5.5% DBSCAN noise / high CNN-recon-error** events — complex/oscillatory/no-recovery shapes
  (these populate family 1's tail). `cnn_recon_pctile` is the per-event anomaly score.

## How events are actually structured (use these, not forced clusters)
Continuous, interpretable axes, all in `events_clustered.parquet`:
`sign` (over/under), severity (`abs_depth_hz`), sharpness (`max_rocof_hz_s`), timescale
(`duration_s`, `time_to_ext_s`), recovery (`recovery_time_s` + `no_recovery`), morphology family
(`cluster` 0/1 + `gmm_conf`), block-relative timing, anomaly (`recon_pctile`).

## Implications for objective (iii)
Track over time: overall **event rate** (the main signal — tripled; Stage 3), **severity**
distribution, **sharp/anomaly rare-event rate**, and family-0/1 share (stable). Report trends with
GMM soft memberships and show they hold across k — do **not** manufacture fine types.

## Decision
- **Rep = CNN; robust structure = k=2 morphological split only** (chosen on internal criteria).
  Finer k not used (unstable → over-reading). Continuum reported honestly. Event-level attributes
  (physical axes + anomaly + family) are the working description for downstream analysis.
