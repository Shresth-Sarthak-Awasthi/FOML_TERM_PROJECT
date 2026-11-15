"""Stage 7 foundation: drift-correct the chained clock to IST (interpolated per-month 900-s phase,
not one slope; verified flat after correction), then join events + hourly bins to generation over the
overlap 2021-09..2023-08. Exposure = usable seconds/hour (Poisson offset). Weather anomalies =
value - mean(value | hour-of-day x month) for demand/solar/wind (decorrelated from time & hour).
Regime split at 2022-12-07 (DSM 2022). Only hourly-grid quantities used (no native-cadence features).
Outputs: data/processed/hourly_model.parquet, events_generation.parquet."""
import json, numpy as np, pandas as pd
OV0, OV1 = pd.Timestamp("2021-09-01"), pd.Timestamp("2023-08-20 11:33:05")
STEP = pd.Timestamp("2022-12-07")

# ---- drift correction delta(t): centered, interpolated per-month unwrapped 900s phase ----
bp=json.load(open("data/processed/block_phase_by_month.json"))
months=sorted(bp); ph=np.array([bp[m]["P900"]["phase_s"] for m in months])
unw=np.unwrap(ph/900*2*np.pi)/(2*np.pi)*900                       # unwrapped seconds
unw=unw-unw.mean()                                               # center (keep absolute ~IST)
mid=pd.to_datetime([f"{m}-15" for m in months])                 # month midpoints
mid_s=mid.values.astype("datetime64[s]").astype("int64")        # epoch seconds (unit-safe)
def delta(ts):                                                  # interp seconds to subtract
    x=pd.to_datetime(ts).values.astype("datetime64[s]").astype("int64")
    return np.interp(x, mid_s, unw)
def correct(ts): return pd.to_datetime(ts)+pd.to_timedelta(delta(ts),"s")   # +unw flattens phase (sign-verified)

# verify: 900s phase on corrected clock should be ~flat across months
pmu=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","quality","freq_hz"])
u=(pmu["quality"].to_numpy()==0)&~np.isnan(pmu["freq_hz"].to_numpy())
ts=pmu["timestamp"].to_numpy()[u]; dev=(pmu["freq_hz"].to_numpy()-50.0)[u]
cts=correct(ts); cep=cts.values.astype("datetime64[s]").astype("int64")
cmon=pd.to_datetime(cts).to_period("M").astype(str)
def phase(ep,d):
    C=np.mean(d*np.exp(-1j*2*np.pi*((ep%900)/900))); return (np.angle(C)%(2*np.pi))*900/(2*np.pi)
pc=pd.DataFrame({"ep":cep,"d":dev,"m":cmon}).groupby("m").apply(lambda g: phase(g.ep.values,g.d.values), include_groups=False)
print(f"corrected-clock 900s phase: std across months = {pc.std():.0f}s (was ~242s) -> {'FLAT ok' if pc.std()<80 else 'check sign'}")

# ---- exposure: usable seconds per corrected IST hour (overlap only) ----
m2=(pd.to_datetime(ts)>=OV0)&(pd.to_datetime(ts)<=OV1)
cts_o=cts[m2]; hr=pd.to_datetime(cts_o).floor("h")
expo=pd.Series(u[u][m2].astype(int) if False else np.ones(m2.sum()),index=hr)  # each row is usable (already filtered)
expo=expo.groupby(level=0).sum().rename("usable_sec")

# ---- events in overlap, corrected, with hour ----
ev=pd.read_parquet("data/processed/events_clustered.parquet")
ev["ts_ist"]=correct(ev["timestamp"].to_numpy())
evo=ev[(ev["ts_ist"]>=OV0)&(ev["ts_ist"]<=OV1)].copy()
evo["hour_ist"]=evo["ts_ist"].dt.floor("h")
evo["sharp"]=((evo["max_rocof_hz_s"]>0.02)|(evo["recon_pctile"]>0.95)).astype(int)
ne=evo.groupby("hour_ist").size().rename("n_events")
nsh=evo.groupby("hour_ist")["sharp"].sum().rename("n_sharp")

# ---- generation hourly (IST) ----
g=pd.read_parquet("data/processed/generation_hourly.parquet").set_index("timestamp")
g=g[(g.index>=OV0)&(g.index<=OV1)]
for c in ["demand_mw","solar_mw","wind_mw"]:
    m=g.groupby([g.index.hour,g.index.month])[c].transform("mean"); g[c+"_anom"]=g[c]-m
g["solar_share"]=g["solar_mw"]/g[["thermal_mw","hydro_mw","gas_mw","nuclear_mw","wind_mw","solar_mw"]].sum(1)

# ---- assemble hourly model table ----
H=g.join(expo).join(ne).join(nsh)
H["usable_sec"]=H["usable_sec"].fillna(0); H["n_events"]=H["n_events"].fillna(0).astype(int); H["n_sharp"]=H["n_sharp"].fillna(0).astype(int)
H=H[H["usable_sec"]>=1800]                                       # drop hours <50% usable
H["hour"]=H.index.hour; H["month"]=H.index.month; H["year"]=H.index.year
H["regime"]=(H.index>=STEP).astype(int)
H.to_parquet("data/processed/hourly_model.parquet")
# events joined to their hour's generation context
evg=evo.join(g, on="hour_ist")
evg.to_parquet("data/processed/events_generation.parquet", index=False)
print(f"hourly_model: {len(H):,} hours ({H.regime.mean()*100:.0f}% post-step)  events joined: {len(evg):,}")
print(f"mean events/usable-hr  pre-step={(H[H.regime==0].n_events.sum()/ (H[H.regime==0].usable_sec.sum()/3600)):.3f}"
      f"  post-step={(H[H.regime==1].n_events.sum()/(H[H.regime==1].usable_sec.sum()/3600)):.3f}")
print("-> hourly_model.parquet, events_generation.parquet")
