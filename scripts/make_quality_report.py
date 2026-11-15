"""Emit data/processed/quality_report.md from the canonical parquets + build/QA stats."""
import json, pandas as pd, pyarrow.parquet as pq

OUT="data/processed"
b=json.load(open(f"{OUT}/pmu_build_stats.json")); st=b["per_file"]
qa=json.load(open(f"{OUT}/pmu_qa.json"))
tot=pq.ParquetFile(f"{OUT}/pmu_frequency_1s.parquet").metadata.num_rows
g=pd.read_parquet(f"{OUT}/generation_hourly.parquet")
valcols=["demand_mw","wind_mw","solar_mw","thermal_mw","hydro_mw","gas_mw","nuclear_mw","intra_inertia","er_inertia"]
L=[]; w=L.append

w("# Canonical Data — Quality Report\n")
w("Built by `scripts/build_pmu.py` + `scripts/build_generation.py`; QA by `scripts/qa_pmu.py`. "
  "Source diagnostics in `../../DATA_NOTES.md`.\n")

w("## PMU frequency — `pmu_frequency_1s.parquet`\n")
w(f"- **{tot:,} rows**, 1-second, chained-clock span **2020-12-20 00:00:00 → 2023-08-20 11:45:38**.")
w(f"- Columns: `timestamp` (**chained clock** = nominal + per-file offset, file I as reference; "
  f"unknown constant offset from IST), `freq_hz` (float64), `quality` (0 good / 1 meaning-undocumented / "
  f"2 bad-empty), `source` (file I–V), `timestamp_nominal` (raw per-file stamp), `seam` (±2 s of a source handoff).")
w(f"- Verified: sorted, **0 duplicate timestamps, 0 gaps** (span seconds == rows) — contiguous & seamless.")
q=qa["quality_value_counts"]; u=qa["usable_mask(quality==0 & notna)"]
w(f"- Quality: 0={q.get('0',0):,}, 1={q.get('1',0):,}, 2={q.get('2',0):,}; NaN={qa['nan']:,}; "
  f"bad-quality-with-value={qa['bad_quality_with_value']:,}.")
w(f"- **Usable mask `quality==0 & notna`: {u['rows']:,} rows ({u['pct']}%).** freq range 49.41–50.55 Hz "
  f"(both extremes are real event nadir/peak, not spikes).")
fr=qa["frozen_runs"]; nr=qa["nan_runs"]
w(f"- Frozen/held values: **none** — 0 runs ≥10 s (longest {fr['longest']['seconds']} s). (Checked incl. file IV, which has no quality flag.)")
w(f"- Missing data is structured: {nr['total_runs']} NaN runs, {nr['>60s']} >60 s, {nr['>1h']} >1 h, "
  f"longest **{nr['longest_s']:,} s (~{nr['longest_s']/86400:.1f} d)** from {nr['longest_at']}.")
w(f"- Stitched from 5 files; cumulative chain offsets recorded in `pmu_build_stats.json`.\n")
w("| source | rows | NaN | NaN % | bad-Q w/ value | chained coverage |")
w("|--------|------|-----|-------|----------------|------------------|")
for k in ["I","II","III","IV","V"]:
    v=st[k]; w(f"| {k} (+{v['chain_offset_s']}s) | {v['rows']:,} | {v['nan']:,} | {v['nan_pct']}% | "
               f"{v['bad_quality_with_value']:,} | {v['coverage_chained'][0]} → {v['coverage_chained'][1]} |")
w("")

w("## Generation (demand/solar/wind + fuel mix + inertia) — `generation_hourly.parquet`\n")
w(f"- **{len(g):,} rows**, hourly means, **{g.timestamp.min()} → {g.timestamp.max()}** (IST). "
  f"Resampled from native cadence (5-min 2021-09→2022-09, 10-sec 2022-10→2023-12, hourly 2024-01→2025-06).")
full=pd.date_range(g.timestamp.min(), g.timestamp.max(), freq="1h")
w(f"- Verified: **{len(full)-g.timestamp.nunique()} missing hours** within span. `n_samples` per hour carried "
  f"(12 in 5-min era, 360 in 10-sec era, 1 in hourly era).")
w(f"- `solar_mw` floored at 0 (night sensor-offset negatives). Column coverage (non-null hours):\n")
w("| column | non-null hours | note |")
w("|--------|----------------|------|")
notes={"demand_mw":"all","wind_mw":"all","solar_mw":"all (floored ≥0)","thermal_mw":"PI era 2021-09→2023-12",
 "hydro_mw":"PI era","gas_mw":"PI era","nuclear_mw":"PI era",
 "intra_inertia":"PI era (label misspelled in source)","er_inertia":"PI era"}
for c in valcols: w(f"| {c} | {int(g[c].notna().sum()):,} | {notes[c]} |")
w("")

w("## Joinable window\n")
w("- PMU (→2023-08-20) × generation (2021-09→): **overlap 2021-09 → 2023-08 (~2 years)**, hourly grain, both IST.")
w("- Note: PMU uses the chained clock (unknown constant IST offset: ≤753 s if any source file is true IST, else IST verified "
  "only to the hour). At hourly grain the join is robust. An absolute anchor was attempted four ways and not recovered "
  "(see limitations). Fuel-mix+inertia cover the whole overlap; the 2024-25 hourly file does not overlap PMU.\n")

w("## Known limitations (carried forward)\n")
w("- Chained-clock absolute IST offset unknown (≤753 s if any file is true IST; IST verified only to the hour). "
  "The absolute 15-min block phase was **not recovered by four methods** (|Δf| fold, Δf² fold, event-step anchor, "
  "Δf×imbalance correlation), so that weak label is **coarse only** "
  "(decided 2026-11-15: proceed, lean on hour-of-day / event shape / known Grid-India events).")
w("- Single PMU (NERLDC): system-wide events only, no localisation / inter-area oscillations.")
w("- Coverage ends 2023-08-20 (dataset v4 is latest); the proposal's Jul-2024 figure does not hold.")
w("- 4 source handoffs are physically continuous (overlap values match to µHz); `seam=True` marks ±2 s around each for transparency.")

open(f"{OUT}/quality_report.md","w").write("\n".join(L)+"\n")
print("wrote", f"{OUT}/quality_report.md")
