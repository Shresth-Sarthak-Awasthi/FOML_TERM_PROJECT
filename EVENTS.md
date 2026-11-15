# Event Detection Stage (objective i)

Reduces the 84.1M-sample canonical PMU series to an **event catalogue** of significant frequency
excursions, each with physical features + a raw window for the later representation/clustering stage.

Scripts: `scripts/explore_events.py` (orientation), `scan_prominence.py` (P choice),
`detect_events.py` (detector), `validate_events.py` (QA + figures), `block_phase_level.py` (periodicity).
Outputs in `data/processed/`: `events.parquet`, `event_windows.npz`, `events_validation.json`,
`figs/{monthly_rate,spotcheck_stratified,spotcheck_highrocof}.png`.

## Method
- Work on usable samples (`quality==0 & notna`, 98.9%); short gaps ≤5 s interpolated, longer excluded.
- **Detection = local extrema of (f−50) with prominence ≥ P**, found by `scipy.signal.find_peaks`
  on a 5-s-median-smoothed signal (`distance=120 s`, `wlen=1200 s`). Smoothing is used **only to
  locate** events; all features come from the raw usable samples.
- Cross-sign **non-maximum suppression** (60 s): the most prominent extremum wins; a nearby
  opposite-sign extremum becomes an `overshoot` feature, not a separate event.
- **Baseline** = pre-event level envelope: 75th percentile (nadirs) / 25th (peaks) of the raw
  deviation over −600..−60 s — robust to neighbouring excursions (events cluster ~15 min apart).
- Window per event: onset (back to 10 % of depth) → recovery (within 0.05 Hz of baseline, sustained
  10 s, cap +300 s; else `no_recovery=True`).

### Parameter choice (data-justified, not tuned to a target count)
- Short-term noise floor σ = 2.43 mHz (MAD of f minus 61-s median).
- **P = 0.15 Hz = 62 σ** → 19,352 events. Count vs P is reported in `scan_prominence.py`
  (P=0.10→67k … P=0.20→5k); count is `wlen`-sensitive so `wlen=1200 s` is fixed and documented.
  P is the one knob to turn for a looser/tighter catalogue.

## Catalogue (`events.parquet`, 19,352 rows)
Columns: `timestamp` (chained clock), `source`, `sign` (under/over), `prominence_hz`,
`extremum_hz`/`baseline_hz`/`settle_hz` (absolute Hz), `extremum_dev_hz`, `depth_hz`/`abs_depth_hz`
(vs baseline), `max_rocof_hz_s` (LS over 5 s, onset→extremum), `time_to_ext_s`, `recovery_time_s`,
`duration_s`, `no_recovery`, `area_hz_s`, `overshoot_hz`, `quality_frac`, `mod900_s`
(extremum-time mod 900 s, chained), `epoch_s`, `inter_event_s`.
`event_windows.npz`: `windows` (N×300 float32 deviation, −60..+240 s around extremum) + `epoch_s`.

Summary: 9,482 under / 9,870 over; median |depth| 0.165 Hz; 37 % `no_recovery` (grid is often
sustained-deviated — expected). **35 high-RoCoF (>0.02 Hz/s) "sharp" events** (not labelled trips —
some may be NE-local per the proposal); see `figs/spotcheck_highrocof.png` (textbook V-nadirs).

## Validation (`validate_events.py`)
- **Handoff-step check PASSES** — monthly event rate (per usable-day) shows **no** step at the 4
  source handoffs (z = 0.2 / 1.1 / 0.8 / 0.8, all ≪3). Stitching introduced no artefact.
- Real patterns: strong **seasonal** cycle (winter ≫ monsoon) and a **multi-year rise** (winter
  rate ~triples 2021→2023) — material for objective (iii); not a stitching artefact. (Caveat: file
  IV has no quality flag; the rise continues into V, which does, so it is not an IV artefact.)
- Spot-checks (stratified + all high-RoCoF) reviewed: events are real, diverse (sharp nadirs, broad
  peaks, slow ramps) — good separability for clustering.

## Periodicity / block structure (`block_phase_level.py`)
- The 15-min (900 s) component is **strong in the frequency LEVEL** (amp 6–16 mHz, 4–10× neighbour
  noise) — the four earlier Δf-based block-phase attempts missed it because Δf whitens the slow ramp.
- Its **phase drifts ~−30 s/month** (818→16 s, Dec 2020→Jun 2023). `block_phase_months.py` shows the
  **same drift rate at 900/1800/3600 s** (−30.2/−30.8/−35.2 s/month) → this is a **common PMU
  clock-rate drift** (~−1 s/day), NOT a physical block-ramp change (and not visible in the inter-file
  overlaps because both files share the drifting clock). **Consequences:** (a) the chained clock is
  not a constant IST offset — it trends ~−30 s/month (~12 min over the generation overlap), so the
  objective-(iii) join should use a **drift-corrected** time (per-month phase = the correction);
  (b) on a drift-corrected clock the block phase is constant, so **block-relative** position is
  usable (per-month phase stored in `data/processed/block_phase_by_month.json`). Exact-phase ("is it
  on a boundary") still needs the unknown absolute constant, so the lean-on-other-labels decision
  stands, now better founded.

## Next stage (objective ii — representation + clustering)
Represent each event (physical features here + PCA/DFT of `windows` + self-supervised 1-D CNN),
cluster (k-means/GMM/DBSCAN/hierarchical), validate with internal metrics + hour-of-day /
periodicity / known Grid-India events (block-exact-phase is coarse only).
