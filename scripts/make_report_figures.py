"""Stage 8 figures for report.tex and the slides (IEEE column sizes, vector PDF + PNG).
Uses ONLY committed results (events_validation.json, block_phase_by_month.json, the severity table of stage7_severity.py and
the stage plots in data/processed/figs), so it runs without the 8 GB of raw data.
Waveform / t-SNE panels are the plot areas of the committed stage figures, re-framed with readable
axes (pixel -> data calibration from their tick marks); no values are altered.
Output: figures/*.pdf, figures/*.png. Needs matplotlib, numpy, pillow."""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

OUT="figures"; SRC="data/processed/figs"; os.makedirs(OUT, exist_ok=True)
BLUE,RED,GREY,TEAL="#1f77b4","#c0392b","#8a8f98","#17becf"
plt.rcParams.update({"font.size":7.5,"font.family":"serif","mathtext.fontset":"stix","axes.spines.top":False,
    "axes.spines.right":False,"axes.linewidth":.6,"xtick.major.width":.6,"ytick.major.width":.6,
    "legend.frameon":False,"pdf.fonttype":42})
COL,FULL=3.45,7.1
MON="Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
lab=lambda m: f"{MON[int(m[5:])-1]} {m[2:4]}"
def save(fig,name):
    fig.savefig(f"{OUT}/{name}.pdf",bbox_inches="tight",pad_inches=.02)
    fig.savefig(f"{OUT}/{name}.png",dpi=300,bbox_inches="tight",pad_inches=.02); plt.close(fig)

# ---- 1. pipeline ----
steps=[("Raw data","5 PMU CSVs\n29 generation XLSX"),
       ("Clean","one clock, no drift\n84.1 M samples"),
       ("Detect","local prominence\n19,352 events"),
       ("Represent","physical, PCA,\nDFT, 1-D CNN"),
       ("Cluster","k-means, GMM,\nstability test"),
       ("Explain","step fit, random\nforest, severity")]
fig,ax=plt.subplots(figsize=(FULL,.95)); fig.subplots_adjust(0,0,1,1); ax.set_xlim(0,5.96); ax.set_ylim(0,1); ax.axis("off")
for i,(h,t) in enumerate(steps):
    ax.add_patch(FancyBboxPatch((i+.02,.08),.86,.84,boxstyle="round,pad=0,rounding_size=.05",fc="#eef4fa",ec=BLUE,lw=.8))
    ax.text(i+.45,.72,h,ha="center",va="center",weight="bold",fontsize=8.5)
    ax.text(i+.45,.36,t,ha="center",va="center",fontsize=6.4,linespacing=1.35)
    if i<5: ax.annotate("",xy=(i+1.03,.5),xytext=(i+.87,.5),arrowprops=dict(arrowstyle="-|>",mutation_scale=7,lw=.9,color="#333"))
save(fig,"pipeline")

# ---- 2. clock drift ----
bp=json.load(open("data/processed/block_phase_by_month.json")); ms=sorted(bp)
fig,ax=plt.subplots(figsize=(COL,1.9)); x=np.arange(len(ms))
for per,c,m in [(900,BLUE,"o"),(1800,RED,"s"),(3600,GREY,"^")]:
    ph=np.array([bp[k][f"P{per}"]["phase_s"] for k in ms]); u=np.unwrap(ph/per*2*np.pi)/(2*np.pi)*per; u-=u[0]
    ax.plot(x,u,marker=m,ms=2.3,lw=.9,color=c,label=f"{per//60}-min component ({np.polyfit(x,u,1)[0]:.0f} s/month)")
ax.set_xticks(x[::6]); ax.set_xticklabels([lab(m) for m in ms[::6]]); ax.set_ylabel("phase shift since\nDec 2020 (s)"); ax.set_ylim(-1050,480); ax.legend(fontsize=6.3,loc="upper right")
save(fig,"clock_drift")

# ---- helper: re-frame a plot area of a committed raster figure ----
def panel(ax,img,box,xt,yt):
    """box=(x0,y0,x1,y1) inner pixels; xt/yt=((pix,val),(pix,val)) tick calibration."""
    x0,y0,x1,y1=box; fx=lambda p: xt[0][1]+(p-xt[0][0])*(xt[1][1]-xt[0][1])/(xt[1][0]-xt[0][0])
    fy=lambda p: yt[0][1]+(p-yt[0][0])*(yt[1][1]-yt[0][1])/(yt[1][0]-yt[0][0])
    ax.imshow(img.crop((x0,y0,x1+1,y1+1)),extent=(fx(x0-.5),fx(x1+.5),fy(y1+.5),fy(y0-.5)),aspect="auto",interpolation="lanczos")
    for s in ax.spines.values(): s.set_visible(True)

# ---- 3. sharp events (incl. the one suspected artefact) ----
im=Image.open(f"{SRC}/spotcheck_highrocof.png").convert("RGB")
P=[((49,83,317,244),((68,-50),(316,250)),((85,50.0),(240,49.4)),"(a) 15 May 2023, 12:04"),
   ((377,83,645,244),((395,-50),(644,250)),((82,50.2),(230,49.5)),"(b) 11 Aug 2022, 11:32"),
   ((704,83,972,244),((723,-50),(971,250)),((84,50.2),(237,49.7)),"(c) 9 Jul 2022, 13:49"),
   ((1359,541,1628,702),((1378,-50),(1626,250)),((546,50.025),(693,49.825)),"(d) 10 Aug 2023, 18:53")]
fig,axs=plt.subplots(1,4,figsize=(FULL,1.45))
for a,(b,xt,yt,t) in zip(axs,P):
    panel(a,im,b,xt,yt); a.set_title(t,fontsize=7.5); a.set_xlabel("seconds from extremum"); a.set_xticks([0,100,200])
axs[0].set_ylabel("frequency (Hz)"); fig.tight_layout(w_pad=.6); save(fig,"sharp_events")

# ---- 4. morphology split + t-SNE ----
im=Image.open(f"{SRC}/cluster_meanshapes.png").convert("RGB"); ts=Image.open(f"{SRC}/cluster_tsne.png").convert("RGB")
fig,axs=plt.subplots(1,3,figsize=(FULL,1.65),gridspec_kw={"width_ratios":[1.25,1.25,1]})
for a,b,xt,t in [(axs[0],(52,95,444,286),((80,-50),(441,250)),"(a) single recovery, 12,732 events (66%)"),
                 (axs[1],(470,95,862,286),((498,-50),(859,250)),"(b) double dip / sustained, 6,620 (34%)")]:
    panel(a,im,b,xt,((93,3),(254,-1))); a.set_title(t,fontsize=7.5); a.set_xlabel("seconds from extremum"); a.set_xticks([0,100,200])
axs[0].set_ylabel("normalised deviation")
axs[2].imshow(ts.crop((19,42,532,533)),aspect="auto",interpolation="lanczos"); axs[2].set_xticks([]); axs[2].set_yticks([])
for s in axs[2].spines.values(): s.set_visible(True)
axs[2].set_title("(c) t-SNE of CNN embedding",fontsize=7.5)
axs[2].plot([],[],"o",ms=3,color=BLUE,label="single"); axs[2].plot([],[],"o",ms=3,color=TEAL,label="double"); axs[2].legend(fontsize=6.3,loc="lower left",handletextpad=.1)
fig.tight_layout(w_pad=.8); save(fig,"morphology")

# ---- 5. trend: full series, season-matched, exceedance ----
r=json.load(open("data/processed/events_validation.json"))["rate_by_month"]; k=sorted(r); y=np.array([r[m] for m in k])
fig,axs=plt.subplots(1,3,figsize=(FULL,1.7),gridspec_kw={"width_ratios":[1.55,1.15,.9]})
a=axs[0]; x=np.arange(len(k)); s=k.index("2022-12")+4/31-.5      # 5 Dec, month markers at mid-month
a.plot(x,y,"-o",ms=2.5,lw=1,color=BLUE); a.axvline(s,color=RED,ls="--",lw=.9)
a.text(s-.4,64,"DSM 2022\nin force",color=RED,fontsize=6.8,ha="right",va="top")
a.set_xticks(x[1::6]); a.set_xticklabels([lab(m) for m in k[1::6]]); a.set_ylim(0,70); a.set_ylabel("events per usable day"); a.set_title("(a) monthly event rate",fontsize=7.5)
a=axs[1]; mo=range(1,9)
for yr,c,m in [("2021",GREY,"^"),("2022",BLUE,"o"),("2023",RED,"s")]:
    a.plot(mo,[r[f"{yr}-{q:02d}"] for q in mo],marker=m,ms=2.8,lw=1,color=c,label=yr)
a.set_xticks(list(mo)); a.set_xticklabels(list("JFMAMJJA")); a.set_ylim(0,70); a.legend(fontsize=6.8); a.set_title("(b) same months compared",fontsize=7.5)
a=axs[2]; T=["0.15","0.20","0.30","0.40"]; R=[3.9,5.1,9.8,23.9]
b=a.bar(T,R,color=BLUE,width=.62); a.bar_label(b,[f"{v}×" for v in R],fontsize=7,padding=1); a.set_ylim(0,28)
a.set_xlabel("depth threshold (Hz)"); a.set_ylabel("post / pre rate"); a.set_title("(c) growth by depth",fontsize=7.5)
fig.tight_layout(w_pad=.8); save(fig,"trend")
t=lambda yr: sum(r[f"{yr}-{q:02d}"] for q in mo)
print(f"Jan-Aug season-matched rate ratio: 2022/2021={t(2022)/t(2021):.2f}  2023/2022={t(2023)/t(2022):.2f}")
print("by month 2023/2022:",[round(r[f'2023-{q:02d}']/r[f'2022-{q:02d}'],2) for q in mo])

# ---- 6. time inside the operating band, weekly, against the previous year ----
import csv, datetime as dt
B={dt.date.fromisoformat(q["date"]):float(q["band_pct"]) for q in csv.DictReader(open("data/processed/daily_series.csv")) if q["band_pct"]}
def weekly(shift):
    out=[]; d=dt.date(2022,9,5)
    while d<dt.date(2023,3,6):
        v=[B[e] for e in (d+dt.timedelta(j-shift) for j in range(7)) if e in B]; out.append((d+dt.timedelta(3),np.mean(v) if len(v)>3 else np.nan)); d+=dt.timedelta(7)
    return zip(*out)
fig,a=plt.subplots(figsize=(COL,1.65))
a.plot(*weekly(364),"-o",ms=2.3,lw=1,color=GREY,label="2021-22"); a.plot(*weekly(0),"-o",ms=2.3,lw=1,color=BLUE,label="2022-23")
a.axvline(dt.date(2022,12,5),color=RED,ls="--",lw=.9); a.set_ylim(40,92); a.set_ylabel("time in band (%)")
import matplotlib.dates as md
a.xaxis.set_major_locator(md.MonthLocator()); a.xaxis.set_major_formatter(md.DateFormatter("%b")); a.legend(fontsize=6.8,loc="lower left"); save(fig,"band")

# ---- slide 2: one sharp event, large ----
im=Image.open(f"{SRC}/spotcheck_highrocof.png").convert("RGB")
with plt.rc_context({"font.family":"sans-serif","font.size":11}):
    fig,a=plt.subplots(figsize=(5.6,3.9)); b,xt,yt,_=P[0]; panel(a,im,b,xt,yt)
    a.set_xlabel("seconds from lowest point"); a.set_ylabel("frequency (Hz)"); save(fig,"slide_event")
