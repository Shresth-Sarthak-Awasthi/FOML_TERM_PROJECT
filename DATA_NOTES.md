# Data Inspection Notes

Inspection of the two downloaded Mendeley datasets. All 34 files downloaded and
SHA-256 verified against the Mendeley API manifest (`data/manifest.tsv`).

**Headline:** several of the proposal's assumptions do not hold — PMU schemas are
heterogeneous, coverage ends ~Aug 2023 (not Jul 2024), the 5 PMU files are the same
signal on **mutually offset clocks** (cumulative up to ~12.5 min), and the auxiliary
data is NOT hourly (it's 5-min / 10-sec, with one hourly file). The download itself is
complete and correct. Both datasets are IST. See `data/processed/quality_report.md` for
the cleaned outputs.

---

## 0. Download completeness (verified — not an incomplete fetch)

- `bvwh9d6227` **v4 is the latest version** (no-version API returns version 4); no subfolders.
  We have all 5 root files = the entire dataset.
- The dataset **title says "December 2020 – July 2024" but its own description says
  "December 2020 to June 2023"**. Our files reach 2023-08-20, consistent with the description.
  So the short coverage is the real extent of v4, not a missing download.
- `y58jknpgs8` **v2 is latest**; we have all 29 files. Its title says "…June 2025" and
  description says "…December 2023 at 1-hour" — both partly wrong (see §2).

---

## 1. Primary — PMU frequency (`data/pmu_frequency/`, 5 CSVs, 6.9 GB)

DOI 10.17632/bvwh9d6227.4. One PMU at `BALIP_PG` substation (NERLDC).
Each file is a ~20M-row export chunk. **The 5 files use 4 different schemas** and
their date ranges **overlap** (not a clean sequential split).

| File | Real date range | Rows | Schema | Value column | Bus |
|------|-----------------|------|--------|--------------|-----|
| I   | 2020-12-20 00:00:00 → 2021-08-08 11:32:22 | 19,999,943 | A (8-col, quoted) | `MeasurementData1hz` | 400BUS2 |
| II  | 2021-08-01 00:00:00 → 2022-01-27 23:59:59 | 15,552,000 | B (4-col, quoted) | `MeasurementData1hz` | — |
| III | 2022-01-19 00:00:00 → 2022-09-07 11:32:38 | 19,999,959 | A (8-col, quoted) | `MeasurementData1hz` | 400BUS1 |
| IV  | 2022-09-01 00:00:00 → 2023-02-05 23:59:59 | 13,651,200 | D (2-col, unquoted) | `MeasurementData1hz` | — |
| V   | 2023-01-01 00:00:00 → 2023-08-20 11:33:05 | 19,999,986 | C (8-col, quoted) | **`ComplexReportGroup:1hz`** | 400BUS1 |

Combined real span: **2020-12-20 → 2023-08-20**. Files I, III, V hit a ~20M-row export
cap (≈231 days) — that cap, not the data, is why they end mid-day.

### Verified findings
- **Perfectly contiguous within each file**: for all 5, (last_ts − first_ts) + 1 == row count
  exactly. So 1-s timestamps are **gapless**; data gaps appear only as empty value / Quality=2,
  **never as missing rows**. (Simplifies gap handling — no need to reindex to a time grid per file.)
- **Overlaps are a CONSTANT clock offset, not a value disagreement** (diagnosed, `scripts/diagnose_overlap.py`,
  `scripts/drift_sign_tz.py`). At the nominal timestamp consecutive files look uncorrelated
  (corr@0 ≈ 0), but shifting one file by a fixed integer number of seconds aligns them almost
  perfectly:

  | overlap | shift | corr | residual std after shift | residual mean |
  |---------|-------|------|--------------------------|---------------|
  | I↔II   | 172 s | 0.996 | 0.00006 Hz | ~0 |
  | II↔III | 64 s  | 0.999 | 0.00000 Hz | ~0 |
  | III↔IV | 319 s | 0.999 | 0.00000 Hz | ~0 |
  | IV↔V   | 198 s | 0.999 | 0.00000 Hz | ~0 |

  The shift is **constant across each overlap** (measured identical at start and end, and over a
  month for IV↔V) and the post-shift residual is **microhertz** → the 5 files are the *same
  signal* with per-file clock offsets (bus difference is ruled out — too large physically and
  too clean after shifting). The offsets **accumulate**: chaining onto file I gives per-file
  offsets I:0, II:+172, III:+236, IV:+555, V:+753 s — so the nominal clocks span **up to ~753 s
  (~12.5 min) across eras**, and the nominal PMU↔generation misalignment *trends with time*
  (0→753 s), a confound aligned with the trend objective (iii). **Fix: chain the offsets so all 5
  files sit on one clock (sign-verified to µHz, `scripts/sign_check.py`). The series is then
  seamless and the misalignment becomes one unknown *constant* offset from IST, not a trend.
  The canonical parquet uses this chained clock as its `timestamp`; `timestamp_nominal` is kept.**
- **PMU timezone = IST** (not UTC): mean-f daily profile dips at the evening demand peak
  (min-f hour 17–18) and peaks in the morning (08). A UTC clock would dip near 12–13.
- **Absolute clock offset / 15-min block phase: not recovered by four methods tried.**
  After chaining, the block phase is a single number for the whole series, so an absolute anchor
  would give it. We tried: (1) |Δf| fold by second-of-block (weak, `scripts/fold_blocks.py`);
  (2) Δf² fold, unstable across 15-day halves (`scripts/block_phase_tz.py`); (3) event-step anchor
  — 8 deep nadirs vs the matching 10-s generation step, offsets scattered std ~950 s
  (`scripts/anchor_offset.py`); (4) cross-correlating PMU Δf against generation imbalance
  (`total_gen − demand`) over whole 10-s-era months — peak correlation ≈0.006, i.e. no signal
  (`scripts/anchor_xcorr.py`; the SCADA imbalance proxy is not a clean frequency driver).
  **So the chained clock's absolute IST offset is unknown** (≤753 s if any source file's nominal
  clock is true IST; IST otherwise verified only to the hour), **and the exact "event timestamp
  mod 900 == 0" block-boundary check is not usable** — this is objective (ii)'s primary external
  validation (see §4).

### Other issues
- **Files I and III crashed mid-row; V stopped at the row cap** — all three have a Java error
  dump (`Failed to produce download file … com.etse.stream.DerivationDataStream.abort …`). In I
  and III the crash text is appended *onto the last data line itself* (unterminated quote → the
  C parser throws "EOF inside string"), so that final partial row must be dropped (complete data
  rows: I=19,999,942, III=19,999,958). In V the last data row is complete and the dump starts on
  the next line. Fix: pipe each file through `head -n <1+complete_rows>` so the parser never sees
  the dump. (These tail rows fall outside the ownership blocks anyway.)
- **Bus mismatch**: I=400BUS2, III/V=400BUS1 (II, IV have no bus field). Confirm interchangeable.
- **Quality** codes `{0,1,2}`: `0`=good (98.9%), `2`=bad/empty (≈NaN), `1`=suspect/valued (33,770). Present in schemas A/B/C, absent in D (IV). **Usable mask = `quality==0 & freq_hz.notna()`.** QA (`scripts/qa_pmu.py`, `data/processed/pmu_qa.json`): no frozen runs ≥10 s anywhere (incl. IV); the freq extremes (49.41/50.55 Hz) are real event nadirs/peaks, not spikes; missing data is a few long outages (11 runs >1 h, longest ~4.86 days in Sep-2021), not scattered seconds.
- `MeasurementData1hz` is 1 Hz = 1-second sampling (name is misleading).

### Parsing recipe (implemented in `scripts/build_pmu.py`)
Per-file schema map → `head -n <1+complete_rows>` pipe into the C parser (the parser reads ahead
past `nrows` into the crash dump, so `nrows` alone is not enough) → select timestamp + value
column → float (empty→NaN) → **chain the cumulative offsets (I:0 II:+172 III:+236 IV:+555 V:+753 s)
to form `timestamp` on one clock** → cut ownership at each next file's chained start (contiguous,
gapless, seams continuous). Keep `timestamp_nominal` as provenance.

---

## 2. Auxiliary — demand / solar / wind (`data/demand_solar_wind/`, 29 xlsx, 714 MB)

DOI 10.17632/y58jknpgs8.2. **Two file formats, three cadences.** NOT uniformly hourly.

### Format A — monthly PI/OSIsoft exports (Sep 2021 → Dec 2023, 28 files)
- Sheets: `_osi_config` (JSON config, cell A2 — ignore for data, use for cadence), **`Sheet1`** (data), `Sheet2` (empty).
- Row 1 = SCADA tag ids, Row 2 = labels, data from row 3. Timestamp col A (`Time`, Excel datetime).
- **15 columns**: `TOTAL_THM_ONLY` (thermal), `TOTAL_NLDC_HYD` (hydro), `TOTAL_NLDC_GAS` (gas),
  `TOTAL_NLDC_NPC` (nuclear), `ALL_INDIA_WIND`, `ALL_IND_SOLAR`, derived `Solar`/`Solar+Wind`/`Total`,
  `NLDC_DEMAND`, **`INTRA_SYSTEM_INTERTIA`** (sic — misspelled in source), **`ER_Total_Inertia`**,
  `SYS_IN`, `SPARE 05`. ⚠ match the exact (misspelled) label when selecting the intra-system inertia column.
- **Inertia columns exist ONLY here** (not the 2024-25 file) — directly relevant to the low-inertia premise.
- **Cadence (verified from `_osi_config` "r" on all 28 files):**
  - **300 s (5-min)**: Sep 2021 → **Sep 2022** (13 files)
  - **10 s**: **Oct 2022** → Dec 2023 (15 files) — the 48 MB files
  - Boundary is Oct 2022 (Sep 2022 is still 5-min). No further per-file detection needed.
- Solar can be slightly **negative at night** (sensor offset, e.g. −22 MW) → floor at 0.

### Format B — single combined file (`January 2024- June 2025.xlsx`)
- Sheet **`Report`** (NOT Sheet1), 5 columns: `Timestamp, Demand (MW), Wind (MW), Solar (MW), Total Generation (MW)`.
- **1-hour cadence**, 12,984 data rows (after dropping trailing "Minimum/Maximum" summary rows),
  **Jan 2024 → 2025-06-24 23:00**. The hourly series is gap-free within that actual span (0 missing hours).
- Timestamp is a **string** `DD-MM-YYYY HH:MM:SS`. No fuel/inertia breakdown.
- Filename quirks: leading space / `Novemeber 2023.xlsx` misspelled.

---

## 3. Overlap of primary × auxiliary (joinable window)

- Primary PMU: 2020-12-20 → **2023-08-20**. Auxiliary: 2021-09 → 2025-06.
- **Usable overlap: 2021-09 → 2023-08 (~2 years)** — less than the proposal's "~3 years, Sep 2021–Jul 2024".
- Generation within the overlap is 5-min/10-sec (not hourly); the clean hourly 2024-25 file
  does NOT overlap the PMU data at all.

## 4. Implications for the plan (flag before building)
- Shorter PMU coverage + ~2-year (not 3) overlap weakens the "how disturbances changed as solar grew"
  objective. v4 is the latest Mendeley version, so more PMU data won't appear without the authors updating it.
- Joining frequency↔generation needs resampling to a common grid (hourly or 15-min); unify 5-min/10-sec/hourly.
  Both datasets are **IST** (verified), so the join is a direct timestamp match — no tz conversion.
- Inertia signal (strong for the physics story) covers only 2021-2023.
- Stitching is **clean** (chain the constant offsets → one clock, seamless) — no precedence/masking needed.
- **Block-boundary weak label:** the proposal names 15-min block-boundary alignment as the
  *primary* external check for the discovered clusters (objective ii). The absolute block phase
  was **not recovered by four independent methods** (see §1), so the exact phase test is not
  usable; hour-of-day labels and known Grid-India events remain solid.
  **DECIDED (2026-11-15): proceed** — use hour-of-day, event shape/periodicity, and known
  Grid-India events as the external cluster checks; block-boundary alignment is coarse only.

## 5. Verification status
- Hashes: all 34 files verified (`data/download.sh`).
- PMU: head/tail/counts for all 5; file-I value population confirmed; per-file contiguity verified;
  overlaps diagnosed as constant clock offsets and the chain sign verified to µHz (`scripts/sign_check.py`);
  coverage extent cross-checked against Mendeley description; absolute offset tried four ways (unrecovered).
- Canonical outputs verified: PMU parquet sorted / 0-dup / 0-gap / seamless, 98.9% usable, no frozen runs,
  extremes are real events, NaN structure profiled (`scripts/qa_pmu.py`); generation 0 missing hours.
- Auxiliary: cadence verified for all 28 PI files via config; Sep-2021 / Sep-2023 / 2024-25 inspected
  in full for columns, timestamps, cadence; timezone IST confirmed (solar peak hour 12).
