"""Item 6 discriminator + item 1 input. Per month, phase (seconds-of-period) of the (f-50) level at
P=900,1800,3600 s. A CLOCK drift shifts every period by the SAME seconds (mod P); a physical block-
ramp shift moves only 900 s. Also emits per-month 900 s phase for the block-relative event feature.
Output: data/processed/block_phase_by_month.json ; prints drift slopes."""
import numpy as np, pandas as pd, json

df=pd.read_parquet("data/processed/pmu_frequency_1s.parquet", columns=["timestamp","freq_hz","quality"])
u=(df["quality"].to_numpy()==0)&~np.isnan(df["freq_hz"].to_numpy())
dev=(df["freq_hz"].to_numpy()-50.0)[u]
epoch=df["timestamp"].to_numpy().astype("datetime64[s]").astype("int64")[u]
month=pd.to_datetime(df["timestamp"].to_numpy()[u]).to_period("M").astype(str)

def comp(dev,epoch,P):
    C=np.mean(dev*np.exp(-1j*2*np.pi*((epoch%P)/P)))
    return 2*np.abs(C), (np.angle(C)%(2*np.pi))*P/(2*np.pi)

mdf=pd.DataFrame({"dev":dev,"epoch":epoch,"m":month})
per={}
for m,g in mdf.groupby("m"):
    d=g["dev"].to_numpy(); e=g["epoch"].to_numpy()
    per[m]={f"P{P}":{"amp_mHz":round(comp(d,e,P)[0]*1000,2),"phase_s":round(comp(d,e,P)[1],1)} for P in (900,1800,3600)}
json.dump(per, open("data/processed/block_phase_by_month.json","w"), indent=2)

months=sorted(per)
def unwrap_s(P):
    ph=np.array([per[m][f"P{P}"]["phase_s"] for m in months])
    u=np.unwrap(ph/P*2*np.pi)/(2*np.pi)*P   # unwrap in seconds
    return u
x=np.arange(len(months))
print("month      ph900   ph1800   ph3600")
for i,m in enumerate(months):
    print(f"{m}  {per[m]['P900']['phase_s']:7.1f} {per[m]['P1800']['phase_s']:7.1f} {per[m]['P3600']['phase_s']:7.1f}")
print("\ndrift slope (seconds of phase per month), unwrapped:")
for P in (900,1800,3600):
    s=np.polyfit(x, unwrap_s(P), 1)[0]
    print(f"  P={P}: {s:+.1f} s/month")
print("\nINTERPRETATION: if 900/1800/3600 slopes are ~EQUAL (s/month) -> CLOCK DRIFT (chained clock "
      "trends vs IST; join confound returns; per-month phase = correction). If only 900 drifts -> "
      "physical block-ramp timing change (clock OK).")
