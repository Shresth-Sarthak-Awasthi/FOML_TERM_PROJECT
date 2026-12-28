#!/usr/bin/env bash
# Run the whole analysis pipeline in order, from the repo root.
# Prereqs: .venv created + deps installed, and `bash data/download.sh` already run.
# Usage: bash run_pipeline.sh [--with-report]
set -euo pipefail
cd "$(dirname "$0")"
PY=".venv/bin/python"

[ -x "$PY" ] || { echo "ERROR: $PY not found. Create it: uv venv --python 3.12 && install deps (see README)."; exit 1; }
ls data/pmu_frequency/*.csv >/dev/null 2>&1 || { echo "ERROR: raw data missing. Run: bash data/download.sh"; exit 1; }

run() { echo; echo "=== $1 ==="; "$PY" "scripts/$1"; }

echo "########## Stage 2 — clean -> canonical datasets ##########"
run build_pmu.py
run build_generation.py
run qa_pmu.py
run make_quality_report.py

echo; echo "########## Stage 3 — event detection ##########"
run detect_events.py
run validate_events.py

echo; echo "########## Stage 4 — representations (CNN uses the GPU) ##########"
run block_phase_months.py          # per-month block phase (drift) -> used by build_representations + join
run extract_pretrain_windows.py    # ~181k CNN pretraining windows
run build_representations.py       # physical / PCA / DFT
run train_cnn.py                   # self-supervised 1-D CNN + anomaly score
run validate_representations.py

echo; echo "########## Stage 5 — clustering / event-type discovery ##########"
run cluster_select.py              # model selection (rep x k)
run cluster_diagnostics.py         # artifact checks
run cluster_fit.py                 # final k=2 fit + characterization

echo; echo "########## Stage 7 — trends & drivers (objective iii) ##########"
run changepoint_rate.py            # step-vs-gradual gating test
run changepoint_daily.py           # dates the break + check against CERC figures
run join_generation.py             # drift-correct clock, join events<->generation
run stage7_rate.py                 # RF rate model + permutation importance
run stage7_severity.py             # exceedance curves + sharp-event test

if [ "${1:-}" = "--with-report" ]; then
  echo; echo "########## Stage 8 — compile report ##########"
  command -v pdflatex >/dev/null && { pdflatex -interaction=nonstopmode -halt-on-error report.tex >/dev/null && pdflatex -interaction=nonstopmode -halt-on-error report.tex >/dev/null && echo "report.pdf built"; } || echo "pdflatex not found; skipping report"
fi

echo; echo "########## DONE — outputs in data/processed/ (parquet, npz, figs/, *.md, *.json) ##########"
