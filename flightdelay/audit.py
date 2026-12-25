"""Descriptive outputs use only authorized development data."""
import pandas as pd
from .core import prior, require, save
from .inputs import CAUSES
from .prepare import read
from .rotations import paired


def audit(folder, info):
    d = read()
    require(d.day.max() <= 45, "Selection window exceeded")
    info["parent"] = str(prior("prepare")[0])
    d["period"] = d.day.gt(31).map({False: "Jan", True: "Feb1-14"})
    d.replace({"": None}).isna().groupby(d.period).sum().to_csv(folder / "missing.csv")
    a = d[d.eligible]
    a.groupby(["period", "carrier"]).DepDel15.agg(["size", "sum", "mean"]).to_csv(folder / "carriers.csv")
    day = a.groupby("day").DepDel15.agg(["size", "sum", "mean"])
    day.to_csv(folder / "daily.csv")
    bins = [-float("inf"), -15, 0, 1, 15, 30, 60, 120, 240, float("inf")]
    a.groupby(["period", pd.cut(a.DepDelay, bins, right=False)], observed=True).size().to_csv(folder / "hist.csv")
    for name, x in a.groupby("period"):
        info[name] = dict(eligible=len(x), events=int(x.DepDel15.sum()), severe=int(x.DepDelay.ge(60).sum()),
                          quantiles=x.DepDelay.quantile([0, .25, .5, .75, .9, .99, 1]).to_dict())
        print(name, info[name])
    d.groupby(["period", "reason", "zone_gap", "dep_ok", "sched_ok", "arr_ok", "return_gate",
               "Cancelled", "Diverted", "elapsed_resid"], dropna=False, observed=True).size().to_csv(
                   folder / "residuals.csv")


def causes(folder, info):
    cols = ["rid", "carrier", "day", "minute", "Origin", "Dest", "Cancelled", "CancellationCode",
            "Diverted", "ArrDelay", "DepDelay", "exact", "conflict", "status_error", *CAUSES]
    d = read(cols=cols)
    d = d[~(d.exact | d.conflict | d.status_error)]
    info["parent"] = str(prior("rotations")[0])
    d.loc[d.Cancelled.eq(1), "CancellationCode"].value_counts().to_csv(folder / "cancellations.csv")
    ordinary = d.Cancelled.eq(0) & d.Diverted.eq(0)
    x = paired(d[ordinary & d.ArrDelay.ge(15)])
    v = x[CAUSES]
    valid = v.notna().all(axis=1)
    total = v.sum(axis=1, min_count=5)
    hits = v.gt(0)
    info.update(rows=len(d), canceled=int(d.Cancelled.sum()), diverted=int(d.Diverted.sum()),
                ontime=int((ordinary & d.ArrDelay.lt(15)).sum()),
                missing_arrival=int((ordinary & d.ArrDelay.isna()).sum()), late=len(x),
                absent=int(v.isna().all(axis=1).sum()), partial=int((~valid & v.notna().any(axis=1)).sum()),
                zeros=int(total.eq(0).sum()), complete=int(valid.sum()), multiple=int((hits.sum(axis=1)>1).sum()),
                minutes=int(total.sum()), mismatch=int((valid & total.ne(x.ArrDelay)).sum()),
                counts=hits.sum().to_dict(), attributed=v[valid].sum().to_dict())
    require(sum(info[k] for k in ("canceled","diverted","ontime","missing_arrival","late")) == len(d),
            "Cause accounting")
    (x.ArrDelay - total).value_counts(dropna=False).to_csv(folder / "residual.csv")
    v.isna().value_counts().to_csv(folder / "nulls.csv")
    hits.value_counts().to_csv(folder / "patterns.csv")
    g = x[x.link.eq("linked") & x.LateAircraftDelay.notna()]
    info["linked"] = pd.crosstab(g.inbound.ge(15), g.LateAircraftDelay.gt(0)).to_dict()
    for k in ["carrier", "Dest", "hour"]:
        x["hour"] = x.minute // 60
        x.groupby(k)[CAUSES].agg(["size", "count", "sum"]).to_csv(folder / (k + ".csv"))
    print({k: info[k] for k in ["late", "absent", "partial", "zeros", "minutes", "mismatch",
                                "multiple", "counts", "attributed", "linked"]})
