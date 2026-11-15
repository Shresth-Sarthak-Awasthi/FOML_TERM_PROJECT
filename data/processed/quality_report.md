# Canonical Data — Quality Report

Built by `scripts/build_pmu.py` + `scripts/build_generation.py`; QA by `scripts/qa_pmu.py`. Source diagnostics in `../../DATA_NOTES.md`.

## PMU frequency — `pmu_frequency_1s.parquet`

- **84,109,539 rows**, 1-second, chained-clock span **2020-12-20 00:00:00 → 2023-08-20 11:45:38**.
- Columns: `timestamp` (**chained clock** = nominal + per-file offset, file I as reference; unknown constant offset from IST), `freq_hz` (float64), `quality` (0 good / 1 meaning-undocumented / 2 bad-empty), `source` (file I–V), `timestamp_nominal` (raw per-file stamp), `seam` (±2 s of a source handoff).
- Verified: sorted, **0 duplicate timestamps, 0 gaps** (span seconds == rows) — contiguous & seamless.
- Quality: 0=83,183,879, 1=33,770, 2=891,890; NaN=893,508; bad-quality-with-value=34,255.
- **Usable mask `quality==0 & notna`: 83,181,776 rows (98.897%).** freq range 49.41–50.55 Hz (both extremes are real event nadir/peak, not spikes).
- Frozen/held values: **none** — 0 runs ≥10 s (longest 4 s). (Checked incl. file IV, which has no quality flag.)
- Missing data is structured: 303 NaN runs, 44 >60 s, 11 >1 h, longest **420,458 s (~4.9 d)** from 2021-09-11 13:25:30.
- Stitched from 5 files; cumulative chain offsets recorded in `pmu_build_stats.json`.

| source | rows | NaN | NaN % | bad-Q w/ value | chained coverage |
|--------|------|-----|-------|----------------|------------------|
| I (+0s) | 19,353,772 | 68,540 | 0.354% | 2,633 | 2020-12-20 00:00:00 → 2021-08-01 00:02:51 |
| II (+172s) | 14,774,464 | 470,169 | 3.182% | 31,543 | 2021-08-01 00:02:52 → 2022-01-19 00:03:55 |
| III (+236s) | 19,440,319 | 121,254 | 0.624% | 38 | 2022-01-19 00:03:56 → 2022-09-01 00:09:14 |
| IV (+555s) | 10,540,998 | 2,103 | 0.02% | 0 | 2022-09-01 00:09:15 → 2023-01-01 00:12:32 |
| V (+753s) | 19,999,986 | 231,442 | 1.157% | 41 | 2023-01-01 00:12:33 → 2023-08-20 11:45:38 |

## Generation (demand/solar/wind + fuel mix + inertia) — `generation_hourly.parquet`

- **33,432 rows**, hourly means, **2021-09-01 00:00:00 → 2025-06-24 23:00:00** (IST). Resampled from native cadence (5-min 2021-09→2022-09, 10-sec 2022-10→2023-12, hourly 2024-01→2025-06).
- Verified: **0 missing hours** within span. `n_samples` per hour carried (12 in 5-min era, 360 in 10-sec era, 1 in hourly era).
- `solar_mw` floored at 0 (night sensor-offset negatives). Column coverage (non-null hours):

| column | non-null hours | note |
|--------|----------------|------|
| demand_mw | 33,432 | all |
| wind_mw | 33,432 | all |
| solar_mw | 33,432 | all (floored ≥0) |
| thermal_mw | 20,448 | PI era 2021-09→2023-12 |
| hydro_mw | 20,448 | PI era |
| gas_mw | 20,448 | PI era |
| nuclear_mw | 20,448 | PI era |
| intra_inertia | 20,448 | PI era (label misspelled in source) |
| er_inertia | 20,448 | PI era |

## Joinable window

- PMU (→2023-08-20) × generation (2021-09→): **overlap 2021-09 → 2023-08 (~2 years)**, hourly grain, both IST.
- Note: PMU uses the chained clock (unknown constant IST offset: ≤753 s if any source file is true IST, else IST verified only to the hour). At hourly grain the join is robust. An absolute anchor was attempted four ways and not recovered (see limitations). Fuel-mix+inertia cover the whole overlap; the 2024-25 hourly file does not overlap PMU.

## Known limitations (carried forward)

- Chained-clock absolute IST offset unknown (≤753 s if any file is true IST; IST verified only to the hour). The absolute 15-min block phase was **not recovered by four methods** (|Δf| fold, Δf² fold, event-step anchor, Δf×imbalance correlation), so that weak label is **coarse only** (decided 2026-11-15: proceed, lean on hour-of-day / event shape / known Grid-India events).
- Single PMU (NERLDC): system-wide events only, no localisation / inter-area oscillations.
- Coverage ends 2023-08-20 (dataset v4 is latest); the proposal's Jul-2024 figure does not hold.
- 4 source handoffs are physically continuous (overlap values match to µHz); `seam=True` marks ±2 s around each for transparency.
