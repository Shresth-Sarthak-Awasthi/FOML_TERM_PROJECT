# Working notes

Details that did not fit in the report.

## Data
- Five PMU files from one substation (BALIP_PG), 20 Dec 2020 to 20 Aug 2023, in four different column layouts.
  Files I and III end in the middle of a row, so the last line is dropped.
- The files carry the same signal on different clocks. Offsets added to put them on file I's clock:
  II +172 s, III +236 s, IV +555 s, V +753 s. Overlaps then agree to microhertz.
- That clock still drifts about -30 s/month against IST. It is corrected month by month
  (`block_phase_by_month.json`) before joining generation data. The remaining constant offset is unknown;
  four attempts to recover it failed.
- Usable samples have `quality == 0` and a value (98.9%). The longest outage is 4.9 days, September 2021.
- Generation data come at 5-minute, 10-second and hourly steps and are averaged to hours. The inertia
  columns have no documented units and rise over time, so no conclusion is drawn from them.

## Events
- Prominence of at least 0.15 Hz (62 times the noise level) within a 1200 s window.
- The catalogue size depends on the threshold: about 67,000 events at 0.10 Hz and 5,000 at 0.20 Hz.
- One of the 35 sharp events (10 Aug 2023, 18:53) looks like a measurement fault.

## Clustering
- `sign` and `quality_frac` are left out of the physical features. With them, the clusters only reproduced
  event sign and recovery status.
- Windows are detrended first. Otherwise the clusters follow the scheduling ramp after the event.
- k-means stability: DFT 0.85 (k=2), 0.74 (k=3), 0.53 (k=4); CNN 0.82 (k=2). For k of 5 or more it is about
  0.5 or lower everywhere. Silhouette never exceeds 0.24.
- Retraining the CNN on a CPU gave stability 0.74 at k=2 and groups of 12,929 and 6,423, against 12,732 and
  6,620 in the report.

## December 2022
- Daily values minus those 364 days earlier break on 4 Dec 2022, with a 95% interval of 2-9 Dec for event rate
  and 1-6 Dec for time in band (`changepoint_daily.json`). The rules took effect on 5 Dec.
- Over the full two years the event-rate break is 11 Dec (2-21 Dec), as the rate kept rising into January.
- Removing season with a smooth annual curve gives 3 Nov instead, which is the rise seen every November.
- The before/after tables split at 7 Dec. Splitting at 5 Dec changes no ratio by more than 2%.
- Daily time in band matches the CERC table for 5-20 Dec 2022 with correlation 0.996.

## Not done
Hierarchical clustering, UMAP, a logistic baseline, and matching events to Grid-India outage reports.
