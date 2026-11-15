"""Stage 7 rate model. (a) inertia sanity (varies? trends? collinear with solar?).
(b) RF rate model with exposure weighting; weather ANOMALIES (decorrelated from time/hour) +
regime + cyclic hour/month + inertia; permutation importance on held-out ISO-WEEK blocks;
Poisson-GLM baseline. (c) WITHIN-regime models — where any clean solar/weather effect shows."""
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.inspection import permutation_importance
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H=pd.read_parquet("data/processed/hourly_model.parquet")
H["rate"]=H["n_events"]/(H["usable_sec"]/3600.0)
H["week"]=pd.to_datetime(H.index).isocalendar().week.values + 54*pd.to_datetime(H.index).year.values

print("=== (a) inertia sanity ===")
for c in ["intra_inertia","er_inertia","solar_share"]:
    x=H[c].dropna()
    print(f"  {c}: mean={x.mean():.3f} std={x.std():.3f} cv={x.std()/abs(x.mean()):.2f}")
tnum=(pd.to_datetime(H.index).view('int64'))
for c in ["intra_inertia","er_inertia"]:
    print(f"  {c}: corr(time)={np.corrcoef(tnum,H[c])[0,1]:+.2f}  corr(solar_share)={H[[c,'solar_share']].corr().iloc[0,1]:+.2f}")

feats=["regime","hour_sin","hour_cos","mon_sin","mon_cos","demand_mw_anom","solar_mw_anom","wind_mw_anom","intra_inertia","er_inertia"]
H["hour_sin"]=np.sin(2*np.pi*H.hour/24); H["hour_cos"]=np.cos(2*np.pi*H.hour/24)
H["mon_sin"]=np.sin(2*np.pi*H.month/12); H["mon_cos"]=np.cos(2*np.pi*H.month/12)
D=H.dropna(subset=feats+["rate"]).copy()
X=D[feats].to_numpy(); y=D["rate"].to_numpy(); w=(D["usable_sec"]/3600).to_numpy(); grp=D["week"].to_numpy()

def rf_importance(X,y,w,grp,title,names):
    tr,te=next(GroupShuffleSplit(1,test_size=0.3,random_state=0).split(X,y,grp))
    rf=RandomForestRegressor(300,min_samples_leaf=20,n_jobs=-1,random_state=0).fit(X[tr],y[tr],sample_weight=w[tr])
    r2=rf.score(X[te],y[te],sample_weight=w[te])
    pi=permutation_importance(rf,X[te],y[te],sample_weight=w[te],n_repeats=10,random_state=0,n_jobs=-1)
    imp=pd.Series(pi.importances_mean,index=names).sort_values(ascending=False)
    print(f"\n{title}  (test R²={r2:.2f}, n={len(X)}):")
    for f,v in imp.items(): print(f"    {f:14s} {v:+.4f}")
    return imp

print("\n=== (b) full rate model ===")
imp_full=rf_importance(X,y,w,grp,"permutation importance (all hours)",feats)
# Poisson GLM baseline (standardized coefs)
Xs=(X-X.mean(0))/(X.std(0)+1e-9)
pr=PoissonRegressor(alpha=1e-4,max_iter=500).fit(Xs,np.maximum(y,0),sample_weight=w)
print("  Poisson-GLM standardized coefs:", {f:round(c,2) for f,c in sorted(zip(feats,pr.coef_),key=lambda kv:-abs(kv[1]))[:6]})

print("\n=== (c) within-regime (drivers after removing the step) ===")
wf=[f for f in feats if f!="regime"]
for rg,name in [(0,"PRE-step (2021-09..2022-12-07)"),(1,"POST-step (2022-12-07..2023-08)")]:
    Dr=D[D.regime==rg]
    rf_importance(Dr[wf].to_numpy(), Dr["rate"].to_numpy(), (Dr["usable_sec"]/3600).to_numpy(), Dr["week"].to_numpy(), name, wf).to_frame()

# figure: observed vs regime+season predicted rate monthly (already shown step) - here importances
plt.figure(figsize=(6,3)); imp_full.sort_values().plot.barh()
plt.title("Rate-model permutation importance (all hours)"); plt.tight_layout()
plt.savefig("data/processed/figs/rate_importance.png",dpi=110); plt.close()
print("\n-> figs/rate_importance.png")
