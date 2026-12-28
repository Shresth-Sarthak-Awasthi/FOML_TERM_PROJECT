# Fingerprinting Disturbances in India's National Grid

FOML term project, IIT Hyderabad. Detects frequency disturbances in 1-second PMU data from the Indian
grid, tests whether they fall into types, and asks what changed between 2020 and 2023.

Report: [`report.pdf`](report.pdf) | Slides: [`slides.pptx`](slides.pptx) | Working notes: [`NOTES.md`](NOTES.md)

![Time inside the operating band fell when the December 2022 rules took effect](figures/band.png)

## Results
- 19,352 disturbances found in 84.1 million samples.
- They form a continuum, not separate types. The main difference is whether frequency recovers once or dips again.
- The event rate stepped up in early December 2022, when new settlement rules stopped linking imbalance
  charges to grid frequency. January-August 2023 had 3.4 times the rate of the same months in 2022.
- Solar, wind and demand explain almost none of the hourly event rate.

These are associations from observational data, not proof of cause.

## Running it
```bash
uv venv --python 3.12
uv pip install torch pandas pyarrow openpyxl scipy scikit-learn matplotlib pillow python-pptx
bash data/download.sh      # if Mendeley blocks this, download both datasets in a browser
bash run_pipeline.sh
```
The CNN uses a GPU if one is available and takes about 10 minutes on a CPU. For the report and slides, run
`scripts/make_report_figures.py`, `tectonic report.tex` and `scripts/make_slides.py`.

## Layout
- `scripts/`: all code; `run_pipeline.sh` gives the order
- `data/processed/`: results and figures (large files are not in git)
- `figures/`: figures for the report and slides
- `literature/`: reading list

## Data
- [PMU frequency, 1-second](https://data.mendeley.com/datasets/bvwh9d6227/4)
- [Demand, solar and wind generation](https://data.mendeley.com/datasets/y58jknpgs8/2)

The report, slides and parts of this repository were prepared with the assistance of Claude (Anthropic).
