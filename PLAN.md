# Project Plan & Tracker

**Project:** Fingerprinting Disturbances in India's National Grid — unsupervised / self-supervised
discovery of frequency-event types from 1-second PMU data, and how they changed as solar grew.
Individual FOML term project (IIT Hyderabad). Proposal: the PDF in the project root.

This is the living tracker. Companion docs: **`DATA_NOTES.md`** (raw-data diagnostics),
**`data/processed/quality_report.md`** (cleaned-data QA), **`EVENTS.md`** (event-detection stage).
Update the status boxes and the decision log as work proceeds.

---

## Status at a glance

| Stage | What | Status |
|------|------|--------|
| 0 | Environment + data download | ✅ done |
| 1 | Data inspection & diagnostics | ✅ done |
| 2 | Cleaning → canonical datasets | ✅ done |
| 3 | **Event detection (objective i)** | ✅ done |
| 4 | Representation learning (objective ii-a) | ✅ done |
| 5 | Clustering & event-type discovery (objective ii-b) | ✅ done |
| 6 | Cluster validation | ✅ done (folded into 5/7) |
| 7 | Trend & driver analysis (objective iii) | ✅ done |
| 8 | Write-up / report | ✅ done |

Legend: ✅ done · 🔄 in progress · ⬜ todo

---

## Environment
- `.venv` (uv, Python 3.12). GPU: AMD/ROCm — `torch 2.14.1+rocm7.2`, `torchvision 0.29.1`.
- Also installed: pandas, pyarrow, openpyxl, scipy, matplotlib.
- Scripts live in `scripts/`; cleaned data + outputs in `data/processed/`.

---

## Stage detail

### Stage 0 — Environment + data ✅
- uv venv + ROCm PyTorch; two Mendeley datasets downloaded & SHA-256 verified (`data/download.sh`, `data/manifest.tsv`).

### Stage 1 — Inspection & diagnostics ✅  → `DATA_NOTES.md`
- Found: 5 PMU CSVs / 4 schemas / mid-row crashes; coverage really ends **2023-08-20** (not Jul 2024);
  the 5 files are the **same signal on mutually offset clocks**; both datasets **IST**; auxiliary is
  5-min/10-sec/hourly (not hourly) with fuel-mix + inertia columns.

### Stage 2 — Cleaning → canonical datasets ✅  → `data/processed/quality_report.md`
- `pmu_frequency_1s.parquet` (84.1M rows, 1-s) on a **chained clock** (`timestamp`; `timestamp_nominal`
  kept). Usable mask = `quality==0 & freq_hz.notna()` (98.9%). 0 gaps, no frozen runs, extremes real.
- `generation_hourly.parquet` (33,432 h, IST, 0 missing): demand/wind/solar + fuel-mix + inertia (2021-09→2023-12).
- Builders: `scripts/build_pmu.py`, `build_generation.py`, `make_quality_report.py`, `qa_pmu.py`.

### Stage 3 — Event detection (objective i) ✅  → `EVENTS.md`
- `events.parquet` (19,352 events + physical features) + `event_windows.npz` (N×300 deviation windows).
- Detector: local-prominence extrema of (f−50), **P=0.15 Hz = 62σ**, `find_peaks` wlen=1200, NMS 60 s,
  local pre-event baseline, raw-sample features. Scripts: `detect_events.py`, `scan_prominence.py`, `validate_events.py`.
- Validated: handoff-step check passes (no stitch artefact); real seasonal + multi-year-rising rate; 35 sharp high-RoCoF events.

### Stage 4 — Representation learning (objective ii-a) ✅  → `REPRESENTATIONS.md`
Four complementary representations in `data/processed/representations.npz` (+ `cnn_encoder.pt`):
`feat_physical` (13), `feat_pca` (7, 99% energy), `feat_dft` (40, detrend+Hann), `feat_cnn` (16,
self-supervised masked-recon AE pretrained on 181k P=0.05 windows, ISO-week split) + anomaly score.
Waveforms shape-normalized (shape ⟂ sign/depth); no time-confounded features; block timing only as
drift-corrected block-relative sin/cos. Validated (`figs/rep_projections`, `cnn_reconstructions`).

### Stage 5 — Clustering & discovery (objective ii-b) ✅  → `CLUSTERING.md`
- **Headline: events are a CONTINUUM, not crisp types** — silhouette weak across all reps/k, finer
  clusters (k≥3) unstable (bootstrap ARI <0.5). Honest result (proposal cautioned about this).
- Fixed two artifacts first: physical clustering reproduced `sign×no_recovery` (dropped sign/quality_frac);
  waveform clusters split on the post-event block ramp (windows now detrended + event-local normalized).
- **One robust result: k=2 morphological split** (CNN rep, stability 0.82): single recovering excursion
  (66%) vs double-dip/sustained (34%, higher anomaly). Physical severity ~uniform across families;
  family mix stable over time. Rare subsets: 35 sharp high-RoCoF, ~5.5% anomalies. `events_clustered.parquet`.

### Stage 6 — Cluster validation ✅ (folded into Stages 5 & 7)
- Internal (silhouette, BIC, bootstrap stability) done in `cluster_select.py`; the continuum finding
  is the result. External coherence (hour-of-day, drift-corrected block-relative, anomaly score) in
  `figs/cluster_*.png`; family prevalence stability over time confirmed in Stage 7.

### Stage 7 — Trend & driver analysis (objective iii) ✅  → `TRENDS.md`
- **Headline overturns the premise:** event rate is flat then **steps ~3.4× on 2022-12-07**,
  matching the **CERC DSM Regulations 2022** (eff. 2022-12-05) — NOT gradual solar growth. Step is
  real (mid-IV, persists into masked V), confirmed by changepoint (t=22.6).
- RF rate model (exposure-weighted, ISO-week-blocked, weather **anomalies** to break solar↔time
  collinearity): **regime dominates** (imp 0.50), then daily+seasonal cycles; **solar/wind/demand
  anomalies & inertia negligible** in and across regimes. Renewables do not drive the rate.
- **Severity rose with depth**: post/pre exceedance ×3.9 (>0.15) → ×24 (>0.4) — disturbances got deeper.
- Sharp events (n=30): midday, low-relative-solar signature (suggestive). Inertia unusable (↑ over time, ⊥ solar).
- Clock drift-corrected for the join (phase std 242→7 s, verified).

### Stage 8 — Write-up ✅  → `report.tex` / `report.pdf`
- 6-page LaTeX report pulling together all stages with the key figures. Compile:
  `pdflatex report.tex` (twice, for refs) — or `latexmk -pdf report.tex`.

---

## Decision log
- **2026-11-15** **Objective (iii) reframed (regime-aware, user-approved):** the event-rate rise is a
  **step at 2022-12-07 (DSM 2022 regulation)**, not gradual solar growth. Analysis treats the regulatory
  step as the headline; solar/weather/inertia as secondary within-regime drivers (found negligible).
  Severity via exceedance curves (not truncated median). Clock drift-corrected for the generation join.
  Inertia columns unusable as mechanism (↑ over time, ⊥ solar; units undocumented).
- **2026-11-15** Primary PMU timeline = **chained clock** (file I reference), `timestamp_nominal` kept — removes the constant inter-file offsets.
- **2026-11-15** **Block-boundary exact-phase label dropped** — absolute phase needs an unknown constant (anchor failed). Use hour-of-day + shape/periodicity + known events instead.
- **2026-11-15** Detection P fixed at 0.15 Hz (62σ), wlen=1200; the one tunable knob.
- **2026-11-15** **Chained clock has a residual ~−30 s/month drift vs IST** (`block_phase_months.py`: same slope at 900/1800/3600 s → common PMU clock-rate drift, ~−1 s/day). → objective-(iii) generation join must use **drift-corrected** time (per-month phase in `block_phase_by_month.json`); block-**relative** position is now a usable feature. Within-event features & detection are unaffected (drift ≪ event timescales).
- **2026-11-15** **Clustering (Stage 5):** event structure is a **continuum** — no robust fine typology (silhouette weak, finer clusters unstable). Report the one robust k=2 morphological split + continuous physical axes + rare subsets; do NOT force k≥3 (over-reading). Clustering inputs exclude `sign` (stratify/cross-tab) and `quality_frac` (nuisance/time-confounded); waveforms detrended + event-local-normalized so morphology (not post-event ramp) drives shape reps. For objective (iii): track rate/severity/rare-rate + stable family share, with GMM soft memberships across k.
- **2026-11-15** **Representation stage (Stage 4) design (advisor-reviewed):** (a) time-confounded fields (`mod900_s` raw, `inter_event_s`, `source`, `epoch_s`) are **metadata only**, never clustering features; block timing enters only as drift-corrected block-relative sin/cos. (b) Waveform inputs for PCA/DFT/CNN are **shape-normalized** (flip over→under, subtract in-window pre-median [−60..−11 s], divide by |extremum−premedian|); sign/depth/RoCoF live only in the physical set. (c) DFT = detrend+Hann before rFFT. (d) CNN pretrained on P=0.05 (~183k) aligned windows, time-block (ISO-week) split. (e) heavy-tailed physical features log1p/quantile-transformed; `recovery_time` censored (flag, no 300-impute).

## Known limitations (carry into write-up)
- Coverage 2020-12 → 2023-08 (v4 is latest); objective-(iii) overlap with generation is ~2 years (2021-09 → 2023-08).
- Single PMU (NERLDC): system-wide events only; no localisation / inter-area oscillations; sharp high-RoCoF events may be NE-local.
- Chained clock: unknown constant IST offset (≤753 s); hourly joins robust, sub-minute timing not.
- Inertia + fuel-mix covariates exist only 2021-09 → 2023-12.

## Open questions / backlog
- Block-phase **drift model** (phase ~linear-ish in time) could partially revive exact-phase labels — optional, uncertain payoff.
- Absolute-clock anchor via generation imbalance failed (imbalance proxy ≈ uncorrelated with Δf) — revisit only if a better driver signal appears.
