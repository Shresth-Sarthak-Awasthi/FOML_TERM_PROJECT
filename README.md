# Fingerprinting Disturbances in India's National Grid

Unsupervised and self-supervised discovery of frequency-event types from **1-second PMU data**, and
an honest test of **whether disturbances changed as solar grew** — FOML term project (IIT Hyderabad).

> **Headline:** Over 2020–2023 the grid did **not** become more disturbed because of solar. The
> disturbance rate **stepped up ~3.4× on 2022-12-07**, within two days of the CERC **DSM
> Regulations 2022**, and disturbances also got **deeper** (the severe tail rose up to 24×). In a
> random-forest driver model the regulatory regime dominates while solar, wind, demand and inertia
> are negligible. See [`TRENDS.md`](TRENDS.md) and [`report.pdf`](report.pdf).

![Event rate steps at the DSM 2022 boundary; disturbances also got deeper](data/processed/figs/trend_summary.png)

## What this project does
Using 84.1M 1-second grid-frequency samples from a single PMU at NERLDC (Grid-India), plus hourly
all-India generation data, it:
1. **Detects & catalogues** frequency disturbances without labels → **19,352 events** with physical
   features + raw windows.
2. **Represents** each event four ways (physical, PCA, DFT, a self-supervised 1-D CNN) and asks
   whether events fall into discrete **types** — finding they form a **continuum** with one robust
   morphological split, not crisp types.
3. **Measures** how prevalence and severity changed over time and with the generation mix (random
   forests + permutation importance), reporting associations, not causation.

## Key findings (honest)
- The five raw PMU files are the **same signal on mutually offset clocks**, with a residual
  **~−30 s/month common clock-rate drift** vs IST that had to be removed before any time analysis.
- Frequency events are a **continuum**, not discrete types; the one robust structure is a k=2
  morphological split (single recovering vs double-dip/sustained excursions).
- The rate rise is a **regulatory step (DSM 2022)**, not gradual solar growth; renewables matter
  only at the margins (rare midday sharp events).

![The one robust split: single recovery vs double-dip/sustained](data/processed/figs/cluster_meanshapes.png)

## Repository layout
| Path | What |
|------|------|
| [`PLAN.md`](PLAN.md) | Living tracker: stage status, decision log |
| [`DATA_NOTES.md`](DATA_NOTES.md) | Raw-data diagnostics (schemas, clock offsets, timezone) |
| [`data/processed/quality_report.md`](data/processed/quality_report.md) | Cleaned-data QA |
| [`EVENTS.md`](EVENTS.md) · [`REPRESENTATIONS.md`](REPRESENTATIONS.md) · [`CLUSTERING.md`](CLUSTERING.md) · [`TRENDS.md`](TRENDS.md) | Per-stage write-ups |
| [`report.tex`](report.tex) / [`report.pdf`](report.pdf) | 6-page project report |
| `scripts/` | All pipeline code (see order below) |
| `data/` | `download.sh` + `manifest.tsv`; raw & derived data are gitignored (reproducible) |

Large raw data (~8 GB) and derived parquet/npz/model files are **gitignored** — regenerate them from
`scripts/` via `data/download.sh`.

## Reproduce
```bash
# 1. Environment (uv + Python 3.12; ROCm PyTorch for an AMD GPU — swap the index-url for CUDA/CPU)
uv venv --python 3.12
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm7.2
uv pip install pandas pyarrow openpyxl scipy scikit-learn matplotlib

# 2. Download the two Mendeley datasets (SHA-256 verified)
bash data/download.sh

# 3. Run the whole pipeline in order (add --with-report to also compile the PDF)
bash run_pipeline.sh
```
`run_pipeline.sh` runs every stage (clean → detect → represent → cluster → trends) with
`.venv/bin/python`; individual scripts live in `scripts/` and can be run on their own.

## Data
- **Primary:** PMU-Frequency Data at 1-second Interval, Mendeley [DOI 10.17632/bvwh9d6227.4](https://data.mendeley.com/datasets/bvwh9d6227/4) (coverage actually ends 2023-08).
- **Auxiliary:** Electricity Demand, Solar and Wind Generation Data, Mendeley [DOI 10.17632/y58jknpgs8.2](https://data.mendeley.com/datasets/y58jknpgs8/2).

## Status & caveats
All stages (0–8) complete. Single PMU → system-wide events only (no localisation). The DSM-step
finding is an **association** (timing ±2 days, step shape, depth escalation, null solar effect), not
proof of causation; the exact DSM clause/band should be checked against the primary CERC text.
A few proposal sub-methods were not run (hierarchical clustering/dendrograms, UMAP, LDA/logistic
baseline, Grid-India report cross-check) — see `PLAN.md`.

## AI-assistance disclosure
The LaTeX report (`report.tex`) was drafted and typeset with the assistance of Claude
(Anthropic's Claude Code). All analysis, results, and final content were reviewed and verified
by the author.
