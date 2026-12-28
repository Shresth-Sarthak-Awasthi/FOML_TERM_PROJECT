"""Build slides.pptx (12 slides, 16:9) for the term-project submission.
Charts and tables are native and editable; numbers come from committed results. Waveform images come from
figures/ (run scripts/make_report_figures.py first). Needs python-pptx."""
import json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE

C=lambda h: RGBColor.from_string(h)
INK,MUTE,BLUE,RED,PALE,GREY=C("1D2733"),C("5A6675"),C("1F77B4"),C("C0392B"),C("EEF4FA"),C("8A8F98")
prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
LAY=prs.slide_layouts[5]           # "Title Only": real title placeholder, so outline view works
X,W=.65,12.03

def style(r,size,color=INK,bold=False): r.font.size=Pt(size); r.font.color.rgb=color; r.font.bold=bold; r.font.name="Calibri"
def rich(p,t,size,color=INK):
    for i,part in enumerate(t.split("**")):
        if part: style(p.add_run(),size,color,i%2==1); p.runs[-1].text=part
def text(s,x,y,w,h,paras,size=18,color=INK,bullet=False,gap=8,align=None,anchor=None):
    tf=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame; tf.word_wrap=True
    tf.margin_left=tf.margin_right=0
    if anchor: tf.vertical_anchor=anchor
    for i,t in enumerate([paras] if isinstance(paras,str) else paras):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.space_after=Pt(gap)
        if align: p.alignment=align
        if bullet:
            pPr=p._p.get_or_add_pPr(); pPr.set("marL","228600"); pPr.set("indent","-228600")
            b=pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar",{"char":"•"}); pPr.append(b)
        rich(p,t,size,color)
def slide(title,section):
    s=prs.slides.add_slide(LAY); t=s.shapes.title
    t.left,t.top,t.width,t.height=Inches(X),Inches(.82),Inches(W),Inches(.7)
    tf=t.text_frame; tf.word_wrap=True; tf.margin_left=0; tf.vertical_anchor=MSO_ANCHOR.TOP
    p=tf.paragraphs[0]; p.alignment=PP_ALIGN.LEFT; style(p.add_run(),28,INK,True); p.runs[0].text=title
    text(s,X,.48,8,.35,section,13,BLUE); text(s,11.7,7.0,.98,.3,str(len(prs.slides)),11,MUTE,align=PP_ALIGN.RIGHT)
    return s
def table(s,x,y,w,cols,rows,size=15,rh=.42,num=True):
    g=s.shapes.add_table(len(rows),len(cols),Inches(x),Inches(y),Inches(w),Inches(rh*len(rows))); tb=g.table
    g._element.graphic.graphicData.tbl.tblPr.set("bandRow","0")
    for j,c in enumerate(cols): tb.columns[j].width=Inches(c)
    for i,r in enumerate(rows):
        tb.rows[i].height=Inches(rh)
        for j,v in enumerate(r):
            c=tb.cell(i,j); c.fill.solid(); c.fill.fore_color.rgb=BLUE if i==0 else C("FFFFFF") if i%2 else PALE
            c.vertical_anchor=MSO_ANCHOR.MIDDLE; c.margin_top=c.margin_bottom=Inches(.04)
            p=c.text_frame.paragraphs[0]; rich(p,v,size,C("FFFFFF") if i==0 else INK)
            if i==0 and v: p.runs[0].font.bold=True
            if j and num: p.alignment=PP_ALIGN.RIGHT
def axes(ch,ytitle=None,size=12,ymax=None):
    ch.font.size=Pt(size); ch.font.name="Calibri"; ch.font.color.rgb=MUTE
    v=ch.value_axis; v.major_gridlines.format.line.color.rgb=C("E3E7EC"); v.format.line.fill.background()
    if ymax: v.maximum_scale=ymax; v.minimum_scale=0
    if ytitle: v.has_title=True; v.axis_title.text_frame.text=ytitle; style(v.axis_title.text_frame.paragraphs[0].runs[0],size,MUTE)
def line(s,box,cats,series,ytitle,ymax,legend=True):
    cd=CategoryChartData(); cd.categories=cats
    for n,v,_ in series: cd.add_series(n,v)
    ch=s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,*[Inches(q) for q in box],cd).chart; axes(ch,ytitle,ymax=ymax)
    ch.has_title=False; ch.has_legend=legend
    if legend: ch.legend.position=XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout=False
    for sr,(_,_,c) in zip(ch.plots[0].series,series):
        sr.smooth=False; sr.format.line.color.rgb=c; sr.format.line.width=Pt(2.25); sr.marker.style=XL_MARKER_STYLE.CIRCLE; sr.marker.size=6
        sr.marker.format.fill.solid(); sr.marker.format.fill.fore_color.rgb=c; sr.marker.format.line.color.rgb=c
    return ch
def bars(s,box,cats,vals,fmt,kind=XL_CHART_TYPE.COLUMN_CLUSTERED,hi=(),ymax=None,ytitle=None):
    cd=CategoryChartData(); cd.categories=cats; cd.add_series("value",vals)
    ch=s.shapes.add_chart(kind,*[Inches(q) for q in box],cd).chart; axes(ch,ytitle,13,ymax); ch.has_legend=False; ch.has_title=False
    pl=ch.plots[0]; pl.gap_width=55; pl.has_data_labels=True; d=pl.data_labels; d.number_format=fmt; d.number_format_is_linked=False; d.font.size=Pt(13); d.font.color.rgb=INK
    sr=pl.series[0]; sr.format.fill.solid(); sr.format.fill.fore_color.rgb=BLUE
    for i in hi: f=sr.points[i].format.fill; f.solid(); f.fore_color.rgb=RED
    ch.value_axis.visible=False; ch.value_axis.has_major_gridlines=False
    return ch
rate=json.load(open("data/processed/events_validation.json"))["rate_by_month"]
MON="Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# 1 title
s=prs.slides.add_slide(LAY); t=s.shapes.title; t.left,t.top,t.width,t.height=[Inches(q) for q in (X,1.7,11.6,1.7)]
t.text_frame.word_wrap=True; t.text_frame.margin_left=0; t.text_frame.vertical_anchor=MSO_ANCHOR.BOTTOM
p=t.text_frame.paragraphs[0]; p.alignment=PP_ALIGN.LEFT; style(p.add_run(),38,INK,True); p.runs[0].text="Fingerprinting Disturbances in India's National Grid"
text(s,X,3.55,11.4,.9,"Unsupervised discovery of frequency events from 1-second PMU data, 2020 to 2023",22,MUTE)
text(s,X,5.2,11,1.3,["**Shresth Sarthak Awasthi**  |  AI26RESCH11001","Foundations of Machine Learning, Term Project 2026  |  IIT Hyderabad"],18,gap=4)

# 2 motivation
s=slide("Grid frequency shows, second by second, how secure the power supply is","Motivation")
text(s,X,1.9,6.0,4.8,["Too little generation pulls frequency below 50 Hz; a surplus pushes it above.",
 "Large or fast deviations can trip generators and cut supply.",
 "India is **one synchronous grid**, so one sensor sees system-wide disturbances.",
 "Solar plants do not add the rotating inertia that slows a frequency fall. The natural expectation is that **more solar means more disturbances**.",
 "Earlier studies cover European grids or local distribution networks. We study India's national frequency."],19,bullet=True,gap=11)
im="figures/slide_event.png"; s.shapes.add_picture(im,Inches(7.05),Inches(1.95),width=Inches(5.6))
text(s,7.05,6.15,5.6,.6,"A sharp event on 15 May 2023: frequency falls by 0.57 Hz within seconds, then recovers slowly.",14,MUTE)

# 3 problem
s=slide("Three questions, with no labelled events to learn from","Problem statement")
for i,(h,b,m) in enumerate([("1. What happened?","Detect every significant disturbance in 84 million samples and describe it with physical features.","Event detection"),
  ("2. Are there types?","Learn a representation of each event without labels, and test whether the events form stable clusters.","Representation learning and clustering"),
  ("3. What changed?","Measure event rate and severity over time, and test whether solar growth explains the change.","Change-point test and random forest")]):
    x=X+i*4.1; b0=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(2.0),Inches(3.83),Inches(3.5)); b0.fill.solid(); b0.fill.fore_color.rgb=PALE; b0.line.fill.background(); b0._element.remove(b0._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style'))
    text(s,x+.25,2.2,3.35,.5,"**"+h+"**",22); text(s,x+.25,2.9,3.35,1.7,b,18); text(s,x+.25,4.7,3.35,.7,m,15,BLUE)
text(s,X,5.95,W,.8,"Starting hypothesis: disturbances rose gradually as solar capacity grew.",19)

# 4 dataset
s=slide("Two public datasets, overlapping for two years","Dataset")
table(s,X,1.85,W,[2.63,4.7,4.7],[["","Grid frequency (primary)","Generation (auxiliary)"],
 ["Source","Mendeley bvwh9d6227, version 4","Mendeley y58jknpgs8, version 2"],
 ["Contents","One PMU in the North-East, 1 sample/s","All-India demand, solar, wind, other fuels"],
 ["Files","5 CSV files, 6.9 GB","29 spreadsheets, 714 MB"],
 ["Coverage","20 Dec 2020 to 20 Aug 2023","Sep 2021 to Jun 2025"],
 ["After cleaning","84.1 million samples, 98.9% usable","33,432 hourly rows, none missing"]],16,.5,num=False)
text(s,X,5.2,W,1.6,["Joint analysis window: **September 2021 to August 2023**.",
 "One sensor is enough: our daily time-in-band matches the regulator's all-India figures (correlation 0.996).","All 34 files were verified against their published SHA-256 hashes.","The frequency data end in August 2023, although the dataset title says July 2024."],18,bullet=True,gap=6)

# 5 cleaning
s=slide("Two hidden clock errors had to be fixed before any analysis","Dataset: cleaning")
bp=json.load(open("data/processed/block_phase_by_month.json")); ms=sorted(bp)
u=[]
for m in ms:
    v=bp[m]["P900"]["phase_s"]
    if u:
        while v-u[-1]>450: v-=900
        while v-u[-1]<-450: v+=900
    u.append(v)
ch=line(s,(X-.1,1.75,6.7,4.6),[f"{MON[int(m[5:])-1]} {m[2:4]}" for m in ms],[("15-min pattern",[round(v-u[0],1) for v in u],BLUE)],"Shift since Dec 2020 (s)",None,False)
from pptx.enum.chart import XL_TICK_LABEL_POSITION
ch.category_axis.tick_label_position=XL_TICK_LABEL_POSITION.LOW
text(s,X,6.4,6.5,.5,"Position of the 15-minute scheduling pattern. On a correct clock this line would be flat.",14,MUTE)
text(s,7.65,1.9,5.0,4.8,["**Offset clocks.** The five files hold the same signal, shifted by 64 to 319 seconds. We chained them onto one clock.",
 "**Slow drift.** The clock slips by about 30 seconds per month. Month-by-month correction cut the phase spread from 242 s to 7 s.",
 "**Outages.** All rates are computed per usable day, so missing data do not look like quiet periods."],19,gap=16)

# 6 method 1
s=slide("Approach: detect events, then describe each one in four ways","Methodology")
s.shapes.add_picture("figures/pipeline.png",Inches(X),Inches(1.75),width=Inches(W))
text(s,X,3.65,5.5,3.2,["**Detection**","Local extremum with prominence of at least 0.15 Hz, which is 62 times the noise level.","If two extrema lie within 60 s only the stronger is kept, so a rebound is not counted twice.","Each event keeps a 300 s window and its physical features."],17,gap=8)
table(s,6.6,3.7,6.08,[1.7,4.38],[["Representation","What it holds"],["Physical","11 features: depth, RoCoF, duration, ..."],["PCA","29 components, 99% of energy"],["DFT","40 low-frequency magnitudes"],["CNN","16-D self-supervised embedding"]],15,.46,num=False)
text(s,6.6,6.15,6.08,.7,"PCA, DFT and CNN inputs are detrended and scaled, so they capture shape and not size.",14,MUTE)

# 7 method 2
s=slide("Approach: learn without labels, then test every claim","Methodology")
for i,(h,b) in enumerate([("Masked 1-D autoencoder",["Hide a random 20% of each window; reconstruct all of it.","3 convolution stages (16, 32, 64), 16-D bottleneck.","Trained on 181,748 windows; whole weeks held out."]),
  ("Clustering",["K-means and GMM, k = 2 to 12, on each representation.","Compare silhouette, BIC and **bootstrap stability**.","Stability: do clusters reappear on random 80% subsets?"]),
  ("Change and drivers",["Compare a straight-line fit with a single step.","Random forest for hourly event rate, tested on held-out weeks.","Solar, wind and demand enter as **anomalies** from their hour-and-month average."])]):
    x=X+i*4.1; text(s,x,1.9,3.75,.5,"**"+h+"**",21,BLUE); text(s,x,2.55,3.7,3.0,b,18,bullet=True,gap=10)
text(s,X,5.95,W,.9,"Why anomalies: solar output rises with calendar time, so its raw value would take credit for any trend.",18)

# 8 results: continuum
s=slide("Events form a continuum; they differ mainly in how they recover","Results: event types")
s.shapes.add_picture("figures/morphology.png",Inches(X),Inches(1.7),width=Inches(W))
text(s,X,5.1,5.8,1.9,["**19,352 events**: 9,482 under-frequency, 9,870 over-frequency.","**No separate types:** silhouette is at most 0.24. Two groups are the most reproducible (stability 0.82), and five or more are not (about 0.5 or lower)."],18,bullet=True)
text(s,6.9,5.1,5.78,1.9,["Both groups have the same median depth (0.165 Hz). They differ in **how they recover**, not in severity.","Other features draw the boundary elsewhere, so it is a gradual change and not a sharp divide."],18,bullet=True)

# 9 results: step
s=slide("The event rate stepped up in December 2022, 3.4 times year on year","Results: change over time")
line(s,(X-.1,1.7,7.5,4.8),MON[:8],[(y,[rate[f"{y}-{q:02d}"] for q in range(1,9)],c) for y,c in [("2021",GREY),("2022",BLUE),("2023",RED)]],"Events per usable day",70)
text(s,X,6.5,7.3,.5,"The same calendar months compared, so the seasonal cycle cancels out. August 2023 covers 20 days.",14,MUTE)
text(s,8.4,1.9,4.28,4.9,["January to August: **1.3 times** from 2021 to 2022, then **3.4 times** from 2022 to 2023.",
 "A step fits better than a straight line (squared error 2.26 against 3.66).","Best-fit break: **4 December 2022** (95% interval 2 to 9 December). New market rules began on 5 December.","The gap narrows to 1.5 times by August 2023.","Solar output grew only 28% over the same months."],19,bullet=True,gap=12)

# 10 results: drivers
s=slide("Solar barely affects the event rate; severe events grew most","Results: drivers and severity")
text(s,X,1.75,6,.4,"**Importance for hourly event rate** (drop in R²)",17)
f=[("Regulatory period",.50),("Hour of day",.35),("Month",.31),("Solar anomaly",.008),("Demand anomaly",.006),("Wind anomaly",.003)][::-1]
bars(s,(X-.1,2.15,6.1,3.5),[a for a,_ in f],[b for _,b in f],'0.00#',XL_CHART_TYPE.BAR_CLUSTERED,hi=(5,),ymax=.58)
text(s,7.0,1.75,5.7,.4,"**Rate after / before the break**, by event depth",17)
bars(s,(6.9,2.15,5.8,3.5),["> 0.15 Hz","> 0.20 Hz","> 0.30 Hz","> 0.40 Hz"],[3.9,5.1,9.8,23.9],'0.0"×"',ymax=27)
text(s,X,5.85,5.9,1.1,"Solar stays negligible when the model is fitted within each period separately.",16)
text(s,7.0,5.85,5.68,1.1,"The 0.40 Hz ratio is imprecise: only about six such events occurred before the break.",16)

# 11 discussion
s=slide("The step matches a rule change that removed a frequency incentive","Discussion and learning")
text(s,X,1.75,6.0,.4,"**What changed on 5 December 2022**",19,BLUE)
text(s,X,2.25,5.8,2.0,["New deviation-settlement (DSM) rules **stopped linking imbalance charges to grid frequency** and used market prices.","Participants told the regulator (CERC) that the old charges had brought \"passive support\" to the grid."],17,bullet=True)
table(s,X,4.3,5.75,[2.75,1.5,1.5],[["CERC's own figures","Before 5 Dec","5–26 Dec"],["Time in 49.90–50.05 Hz","75–80%","54%"],["Excursions > 50.2 Hz/day","at most 5","23–24"]],15,.44)
text(s,X,5.85,5.8,1.1,"This is an association, not proof: reserves were also short, and there is no control grid. One PMU cannot locate events.",16,MUTE)
text(s,7.0,1.75,5.6,.4,"**What I learned**",19,BLUE)
text(s,7.0,2.25,5.68,4.6,["**Check the data first.** The clock drift was undocumented and would have distorted the join with generation data.",
 "**Clusters can be artefacts.** My first ones only reproduced event sign and recovery status.",
 "**Negative results count.** A list of event types would have depended on the method chosen.",
 "**Remove shared trends.** Otherwise solar could easily have been blamed.",
 "**Read the primary source.** I first assumed the rules had tightened incentives; they did the opposite."],17,bullet=True,gap=9)

# 12 future
s=slide("Next: longer data, more sensors and a stronger causal test","Future work and scope")
text(s,X,1.85,6.0,4.0,["**Extend past August 2023** to see whether the rate returned to normal once frequency-linked charges came back.",
 "**Add PMUs from other regions** to locate events and study oscillations between regions.",
 "**Match sharp events to outage reports** to obtain the first labels.",
 "**Interrupted time-series model** with reserve availability, to separate the rule change from the reserve shortage."],18,bullet=True,gap=12)
b0=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(7.0),Inches(1.85),Inches(5.68),Inches(3.75)); b0.fill.solid(); b0.fill.fore_color.rgb=PALE; b0.line.fill.background(); b0._element.remove(b0._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style'))
text(s,7.25,2.0,5.2,3.5,["**Summary**","19,352 disturbances catalogued from 84.1 million samples.","They form a continuum whose main contrast is the shape of recovery.","Their rate rose 3.4 times in a step that coincides with new market rules. Solar output explains almost none of it."],18,gap=11)
text(s,X,6.1,W,.8,["Code and results: github.com/Shresth-Sarthak-Awasthi/FOML_TERM_PROJECT","Slides and report were drafted with the assistance of Claude (Anthropic's Claude Code)."],14,MUTE,gap=3)

assert len(prs.slides)<=12
prs.core_properties.title="Fingerprinting Disturbances in India's National Grid"; prs.core_properties.author="Shresth Sarthak Awasthi"
prs.save("slides.pptx"); print("slides.pptx",len(prs.slides),"slides")
