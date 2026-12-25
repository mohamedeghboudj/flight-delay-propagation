"""Rebuild aggregate evidence from receipts. Never touches a raw archive."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .core import ROOT, prior, sha, require


def development(data):
    links = data["links"]
    hist = pd.DataFrame(data["hist"])
    day = pd.DataFrame(data["daily"])
    n = links["eligible"]
    require(day["size"].sum() == hist.iloc[:,0].sum() == n, "Denominator mismatch")
    teal, navy, amber = "#00796b", "#163354", "#ae4b12"
    fig, axes = plt.subplots(2,2,figsize=(12,8),layout="constrained")
    fig.suptitle(f"Departure risk and recovery   /   1 Jan – 14 Feb 2025   /   {n:,} departures",
                 fontsize=16, color=navy, fontweight="bold")
    a,b,c,d = axes.ravel()
    a.bar(np.arange(len(hist)),hist.iloc[:,0]/n*100,color=[navy]*4+[amber]*5)
    a.set_xticks(range(9),["<−15","−15:−1","0","1–14","15–29","30–59","60–119","120–239","240+"],
                 rotation=35,ha="right")
    a.set(ylabel="Share of departures (%)",xlabel="Signed delay (minutes)",title="How often do flights leave early or late?")
    r = b.twinx()
    b.bar(day.day,day["size"]/1000,color="#bed5ec")
    r.plot(day.day,100*day["mean"],color=amber,linewidth=2)
    b.set(xlabel="Service day (1 = January 1)",ylabel="Departures (thousands)",title="Does risk vary across days?")
    r.set_ylabel("Late departures (%)", color=amber)
    r.set_ylim(bottom=0)
    reasons = pd.Series(links["reasons"]).sort_values(ascending=False).iloc[:6].sort_values()
    c.barh([x.replace("_"," ") for x in reasons.index],reasons/n*100,color=navy)
    c.set(title="Which links survive? Six largest groups",xlabel="Share of departures (%)")
    bands = pd.DataFrame(links["bands"])
    bands = bands[bands.late]
    rates = 100*bands.recovered/bands.n
    bars = d.bar(bands.band,rates,color=teal)
    d.bar_label(bars,labels=[f"{x:.1f}%\nn={y:,}" for x,y in zip(rates,bands.n)],padding=3)
    d.set(ylim=(0,100),title="After a late arrival, how often is the next flight on time?",
          ylabel="Departures <15 min late (%)",xlabel="Scheduled ground opportunity (minutes)")
    for ax in axes.ravel():
        ax.title.set_size(11)
        ax.title.set_color(navy)
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",alpha=.16)
        ax.set_axisbelow(True)
    return fig


def reliability(summary):
    rows = pd.DataFrame(summary["reliability"])
    fig,(a,b) = plt.subplots(1,2,figsize=(10,4),layout="constrained")
    fig.suptitle(f"March 2025   /   {summary['chosen']['n']:,} observed departures   /   schedule tree")
    a.plot([0,1],[0,1],ls="--",color="#818181",label="Calibrated")
    a.plot(rows.risk,rows.observed,"o-",color="#00796b",label="Observed")
    a.set(xlabel="Mean probability",ylabel="Fraction late",title="Does estimated risk match frequency?")
    a.legend()
    b.bar(range(len(rows)),rows.n,color="#163354")
    b.set_xticks(range(len(rows)),[f"{x:.2f}" for x in rows.risk])
    b.set_yscale("log")
    b.set(title="How much evidence supports each point?",ylabel="Flights (log scale)",xlabel="Mean risk in occupied bins")
    b.tick_params(axis="x",labelrotation=35)
    for i,n in enumerate(rows.n):
        b.text(i,n,f"{n:,}",ha="center",va="bottom",fontsize=8)
    b.set_ylim(.7,rows.n.max()*3)
    return fig

def report(folder, info):
    from .core import save
    a,_ = prior("audit")
    _,links = prior("rotations")
    _,causes = prior("causes")
    _,cal = prior("calibrate")
    final, test = prior("evaluate")
    require(test["predictions"] == sha(final/"predictions.parquet"), "Prediction digest changed")
    require(test["manifest"] == sha(ROOT/"frozen/manifest.json"), "Mismatched study")
    hist = pd.read_csv(a/"hist.csv", index_col=[0,1]).groupby(level=1, sort=False).sum()
    rows = []
    for stage in ["schedule","rotation"]:
        _,source = prior(stage)
        require(source["commit"] == cal["commit"], "Mixed development runs")
        for r in source["scores"]:
            row = {k:r[k] for k in ("lo","hi","arm","model","features","seconds")}
            for split in ["train","valid"]:
                row.update({split+"_"+k:r[split][k] for k in ("n","events","brier","mae")})
            row["AP"] = r["valid"]["ap"]
            row["recall10"] = r["valid"]["capacity"]["0.1"][1]
            rows.append(row)
    data = dict(run=final.name, revision=test["commit"], development=cal["commit"], folds=rows,
                links={k:links[k] for k in ("eligible","bands","reasons","groups","horizon","lag")},
                hist=hist.iloc[:,0].tolist(), daily=pd.read_csv(a/"daily.csv").to_dict("list"),
                causes={k:causes[k] for k in ("late","complete","multiple","counts","attributed","linked")},
                replay=cal["replay"], coverage=test["coverage"], metrics=test["metrics"])
    save(folder/"evidence.json",data)
    for name,fig in [("development",development(data)),("reliability",reliability(data["metrics"]))]:
        fig.savefig(folder/(name+".png"),dpi=120,metadata={"Software":"Flight delay pilot"})
        plt.close(fig)
    info.update(source=final.name, outputs={p.name:sha(p) for p in folder.iterdir() if p.name!="run.json"})
    print(info["outputs"])
