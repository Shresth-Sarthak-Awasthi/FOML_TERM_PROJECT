# Trend & Driver Analysis (objective iii)

**How, and why, did grid-frequency disturbances change over 2021-09 → 2023-08?**
Scripts: `scripts/changepoint_rate.py`, `join_generation.py`, `stage7_rate.py`, `stage7_severity.py`.
Outputs: `data/processed/hourly_model.parquet`, `events_generation.parquet`,
`figs/{trend_summary,rate_importance}.png`.

## Headline (overturns the proposal's premise)
The proposal expected disturbances to rise **gradually as solar grew**. The data shows the opposite
shape and cause:
- The event rate is flat (deseasonalized, exposure-normalized) until **a sharp ~3.4× STEP on
  2022-12-07** (daily changepoint t=22.6; step fit SSE 2.26 ≪ linear 3.66), sustained through 2023.
- That date is within **2 days of the CERC Deviation Settlement Mechanism (DSM) Regulations 2022**
  (2nd amendment effective **2022-12-05**), which tightened frequency-deviation incentives. The step
  is **mid-file-IV, not at the file-V handoff, and persists into quality-masked file V** → it is a
  real grid-behaviour change, not a stitching/quality artifact.
- **It is not solar.** Gradual solar growth cannot make a step; and in the rate model (below) solar
  has negligible importance.

## Rate model (RF + permutation importance, exposure-weighted, ISO-week-blocked test)
Hourly event count ~ regime + cyclic hour + cyclic month + weather **anomalies**
(value − mean|hour×month, decorrelated from time/hour) + inertia. (No native-cadence features —
generation cadence switches 5-min→10-s in Oct 2022, confounding; only hourly-grid quantities used.)

| feature | importance (all hours) | within PRE | within POST |
|---------|-----------------------:|-----------:|------------:|
| **regime (DSM step)** | **0.50** | — | — |
| hour-of-day | 0.35 | 0.41 | 0.41 |
| month/season | 0.23+0.08 | ~0.19 | ~0.15 |
| solar anomaly | 0.008 | 0.021 | 0.011 |
| demand/wind anomaly | ≤0.006 | ≤0.003 | ≤0.011 |
| inertia (intra/ER) | ~0 | ≤0.009 | ≤0.010 |

**Within each regime** (clean of the step and of time-collinearity) the only real drivers are the
**daily and seasonal cycles**; solar/wind/demand anomalies and inertia are negligible. Poisson-GLM
baseline agrees (top standardized coef = regime 0.56). → **Renewable conditions do not drive the
event rate; the regulatory regime does.**

- **Inertia caveat:** `intra_inertia`/`er_inertia` *increase* over time (corr +0.6) and are
  **uncorrelated with solar share** (+0.05) — the opposite of the low-inertia premise. Units are
  undocumented and likely regional, so inertia is reported descriptively, **not** as a mechanism.

## Severity — disturbances also got DEEPER
Exceedance rate (events per usable-day), pre → post, with the post/pre ratio **growing with depth**:

| |depth| > | pre | post | post/pre |
|-----------|----:|-----:|---------:|
| 0.15 Hz | 7.8 | 30.0 | 3.9 |
| 0.20 Hz | 2.6 | 13.4 | 5.1 |
| 0.30 Hz | 0.22 | 2.13 | 9.8 |
| 0.40 Hz | 0.01 | 0.32 | **23.9** |

(Median depth is not used — it is truncated by the 0.15 Hz detection cut.) The **severe tail rose
far faster than the base rate** → after the step, disturbances became both more frequent *and
deeper*. RoCoF tails (>0.01, >0.02 Hz/s) rose ~2.7×.

## Sharp events (rare; described, not modelled — n=30 in overlap)
Cluster at **midday** (83% in 11–14h IST) at **lower-than-typical solar** (median background
percentile 0.27, Wilcoxon p<0.001) and demand (p=0.009) for their hour/season. A suggestive
**solar-variability / high-penetration midday signature for the rare sharp events specifically** —
the one place renewables plausibly show — even though they don't drive the overall rate. Treat as
suggestive (small n); not inertia-linked (p=0.31).

## Method safeguards (advisor-reviewed)
Exposure offset (usable-sec/hour; hours <50% usable dropped — handles the 4.9-day Sep-2021 outage);
weather anomalies to break solar↔time/hour collinearity; drift-corrected clock for the join
(per-month 900-s phase, interpolated; **verified flat**, phase std 242→7 s); ISO-week-blocked
importance; regime indicator from the changepoint, not assumed.

## Bottom line for the report
The grid did not get more disturbed because of solar. It changed **abruptly at a regulatory
boundary (DSM 2022, Dec 2022)**, becoming both more disturbance-prone and more severe; renewable
conditions matter only at the margins (rare midday sharp events). This is an association, not proof
of causation, but the timing (±2 days), the step shape, the depth escalation, and the null solar
effect together make the regulatory explanation far stronger than the renewable one.
