"""5th block-phase attempt, using the LEVEL (f-50), not Δf. A slow within-block ramp lives in the
level at period 900 s; the four earlier attempts used Δf/Δf² which whiten that ramp away.
Per month: amplitude & phase of the 1/900 Hz (and 1/3600 Hz) component of usable (f-50), vs nearby
periods (noise). If the 900 s amplitude dominates and its phase is stable month-to-month, the
absolute block phase IS recovered on the chained clock -> re-opens the block-label decision."""
import numpy as np, pandas as pd

df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","freq_hz","quality"])
u=(df["quality"].to_numpy()==0)&~np.isnan(df["freq_hz"].to_numpy())
dev=(df["freq_hz"].to_numpy()-50.0)[u]
epoch=df["timestamp"].to_numpy().astype("datetime64[s]").astype("int64")[u]
month=pd.to_datetime(df["timestamp"].to_numpy()[u]).to_period("M").astype(str)

def comp(dev, epoch, P):
    ph=2*np.pi*((epoch % P)/P)
    C=np.mean(dev*np.exp(-1j*ph))
    return 2*np.abs(C), (np.angle(C)%(2*np.pi))*P/(2*np.pi)   # amplitude(Hz), phase(seconds-of-period)

print("=== whole series: amplitude of (f-50) at 900 s vs neighbours, and 3600 s ===")
for P in (840,870,900,930,960,1800,3600):
    a,ps=comp(dev,epoch,P)
    print(f"  P={P:>5}s: amp={a*1000:7.2f} mHz  phase={ps:6.1f}s" + ("   <-- 15-min block" if P==900 else "   <-- hour" if P==3600 else ""))

print("\n=== per-month 900 s component (amp mHz, phase s): phase stable => block phase recovered ===")
mdf=pd.DataFrame({"dev":dev,"epoch":epoch,"m":month})
rows=[]
for m,g in mdf.groupby("m"):
    a900,p900=comp(g["dev"].to_numpy(),g["epoch"].to_numpy(),900)
    anoise=np.mean([comp(g["dev"].to_numpy(),g["epoch"].to_numpy(),P)[0] for P in (840,870,930,960)])
    rows.append((m,len(g),a900*1000,p900,a900/anoise))
    print(f"  {m}: n={len(g):>9,}  amp900={a900*1000:6.2f} mHz  phase={p900:6.1f}s  amp/noise={a900/anoise:4.1f}")
ph=np.array([r[3] for r in rows])
# circular std of phase (seconds within 900)
ang=ph/900*2*np.pi
R=np.abs(np.mean(np.exp(1j*ang))); circ_std_s=np.sqrt(-2*np.log(max(R,1e-9)))/(2*np.pi)*900
print(f"\nphase circular-std across months = {circ_std_s:.1f} s "
      + ("=> STABLE: block phase recovered" if circ_std_s<60 else "=> unstable: phase not recovered"))
