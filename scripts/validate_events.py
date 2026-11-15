"""Validate the event catalogue (advisor item 2): monthly event RATE normalised by usable time,
with handoff-step check; high-RoCoF subset; periodicity fold; distributions; spot-check montages."""
import numpy as np, pandas as pd, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

OUT="data/processed"; FIG="data/processed/figs"; import os; os.makedirs(FIG, exist_ok=True)
ev=pd.read_parquet(f"{OUT}/events.parquet")
z=np.load(f"{OUT}/event_windows.npz"); W=z["windows"]; wepoch=z["epoch_s"]
HAND={"2021-08","2022-01","2022-09","2023-01"}   # months containing source handoffs

# usable seconds per month (for rate normalisation)
q=pd.read_parquet(f"{OUT}/pmu_frequency_1s.parquet", columns=["timestamp","quality","freq_hz"])
um=(q["quality"].to_numpy()==0)&~np.isnan(q["freq_hz"].to_numpy())
mon=pd.to_datetime(q["timestamp"].to_numpy()).to_period("M").astype(str)
usable_days=pd.Series(um).groupby(mon).sum()/86400.0
ev["m"]=ev["timestamp"].dt.to_period("M").astype(str)
cnt=ev.groupby("m").size()
rate=(cnt/usable_days).dropna()
print("=== monthly event rate (events / usable-day); * = source-handoff month ===")
for m in sorted(rate.index):
    print(f"  {m}  n={int(cnt.get(m,0)):>4}  usable_d={usable_days.get(m,0):5.1f}  rate={rate[m]:5.1f}"
          + ("  *HANDOFF" if m in HAND else ""))
# handoff-step check: rate in handoff month vs mean of +-2 neighbours
rl=rate.sort_index(); idx=list(rl.index)
print("\nhandoff-step check (|rate - neighbourhood mean| / neighbourhood std):")
for h in sorted(HAND):
    if h not in idx: continue
    i=idx.index(h); nb=[rl[idx[j]] for j in range(max(0,i-2),min(len(idx),i+3)) if idx[j]!=h]
    z_=abs(rl[h]-np.mean(nb))/(np.std(nb)+1e-9)
    print(f"  {h}: rate={rl[h]:.1f} neigh={np.mean(nb):.1f}±{np.std(nb):.1f}  z={z_:.1f}"
          +("  <-- possible artifact" if z_>3 else "  ok"))

# high-RoCoF subset
hr=ev.sort_values("max_rocof_hz_s", ascending=False)
print(f"\nhigh-RoCoF: {int((ev.max_rocof_hz_s>0.02).sum())} events >0.02 Hz/s; top 8:")
for _,r in hr.head(8).iterrows():
    print(f"  {r.timestamp}  {r.sign}  ext={r.extremum_hz:.3f}  depth={r.depth_hz:+.3f}  RoCoF={r.max_rocof_hz_s:.3f}  src={r.source}")

# periodicity: mod900 histogram
h900,_=np.histogram(ev.mod900_s, bins=30, range=(0,900))
print(f"\nmod900 fold: min/mean/max bin counts = {h900.min()}/{h900.mean():.0f}/{h900.max()}  (flat=no phase lock)")
print(f"inter-event interval median={ev.inter_event_s.median():.0f}s  (900s spike would show block cadence)")

summary=dict(n_events=int(len(ev)), under=int((ev.sign=='under').sum()), over=int((ev.sign=='over').sum()),
   no_recovery=int(ev.no_recovery.sum()), median_abs_depth=float(ev.abs_depth_hz.median()),
   high_rocof_gt_002=int((ev.max_rocof_hz_s>0.02).sum()),
   rate_by_month={m:round(float(rate[m]),2) for m in rate.index})
json.dump(summary, open(f"{OUT}/events_validation.json","w"), indent=2)

# ---- figures ----
plt.figure(figsize=(11,3)); rl.plot(marker="o",ms=3)
for h in HAND:
    if h in rl.index: plt.axvline(list(rl.index).index(h), color="r", ls="--", alpha=.5)
plt.ylabel("events / usable-day"); plt.title("Monthly event rate (red = source handoff)")
plt.xticks(range(0,len(rl),3), [rl.index[i] for i in range(0,len(rl),3)], rotation=45, fontsize=7)
plt.tight_layout(); plt.savefig(f"{FIG}/monthly_rate.png", dpi=110); plt.close()

# spot-check montage: stratified by depth quartile x sign, + top RoCoF
t=np.arange(-60,240)
def montage(rows, title, fn):
    rows=rows[:20]; k=len(rows); c=5; r=int(np.ceil(k/c))
    fig,ax=plt.subplots(r,c,figsize=(15,2.2*r)); ax=np.atleast_1d(ax).ravel()
    for a in ax: a.axis("off")
    pos={e:i for i,e in enumerate(wepoch)}
    for n,(_,e) in enumerate(rows.iterrows()):
        i=pos.get(e.epoch_s);
        if i is None: continue
        a=ax[n]; a.axis("on"); a.plot(t, W[i]+50.0, lw=.8); a.axhline(50, color="k", lw=.3)
        a.axhline(e.baseline_hz, color="g", lw=.5, ls=":"); a.axvline(0, color="r", lw=.3)
        a.set_title(f"{e.timestamp:%Y-%m-%d %H:%M} {e.sign}\nd={e.depth_hz:+.2f} roc={e.max_rocof_hz_s:.3f} {e.source}", fontsize=6)
        a.tick_params(labelsize=5)
    fig.suptitle(title); fig.tight_layout(); fig.savefig(fn, dpi=110); plt.close(fig)
qs=pd.qcut(ev.abs_depth_hz, 4, labels=False)
strat=pd.concat([ev[qs==k].sample(min(5,int((qs==k).sum())), random_state=1) for k in range(4)])
montage(strat.sort_values("timestamp"), "Stratified spot-check (depth quartiles)", f"{FIG}/spotcheck_stratified.png")
montage(hr.head(20), "Top-20 highest RoCoF events", f"{FIG}/spotcheck_highrocof.png")
print(f"\nfigures -> {FIG}/  (monthly_rate, spotcheck_stratified, spotcheck_highrocof)")
print(json.dumps(summary, indent=2)[:400])
