"""Single-pass scoring plus reusable, paired aggregate summaries."""
import pickle

import numpy as np
import pandas as pd

from .calibration import FAMILIES, group_predict, logit
from .core import C, require, save, sha
from .metrics import interval, scores
from .models import COLS, predict
from .prepare import build
from .rotations import FIELDS, attach, describe, pair

COLUMNS = sorted(set(COLS + FIELDS))


def forecast(d, bundle):
    a = d[d.eligible].sort_values("rid").copy()
    a["route_seen"] = [r in bundle["routes"] for r in zip(a.Origin,a.Dest)]
    a["tier"] = a.Origin.map(bundle["tiers"]).fillna("unseen")
    a["weekend"] = (a.day+1)%7 >= 5
    a["band"] = a.minute // 360
    a["linked"] = a.link.eq("linked")
    out = a[["rid","day","cut","carrier","tier","weekend","band","route_seen","linked",
             "matched","DepDel15","DepDelayMinutes","Diverted"]].copy()
    b = a[a.matched]
    require(len(b) >= C["minimum"] and b.rid.is_unique, "Insufficient matched data")
    for name in FAMILIES:
        is_b = name.startswith("B")
        x = b if is_b else a
        p,m = predict(bundle[name], x, name if is_b else "A")
        if is_b:
            require(out.loc[out.matched, "rid"].equals(x.rid), "Mismatched B rows")
        out.loc[x.index,name+"_p"] = p
        out.loc[x.index,name+"_m"] = m
    out["group_p"], out["group_m"] = group_predict(bundle["groups"], a, bundle["constant"])
    p = out.tree_p.to_numpy()
    if bundle["sigmoid"] is not None:
        p = bundle["sigmoid"].predict_proba(logit(p))[:,1]
    out["chosen_p"],out["chosen_m"] = p, out.constant_m
    for name in ("chosen","B0","B1","B2"):
        x = out[out.matched] if name.startswith("B") else out
        require(x[[name+"_p",name+"_m"]].notna().all().all(), "Incomplete scores")
    return out


def summarize(out, threshold):
    summary = {}
    for name in [*FAMILIES, "group", "chosen"]:
        x = out[out.matched] if name.startswith("B") else out
        p,m = x[name+"_p"].to_numpy(),x[name+"_m"].to_numpy()
        summary[name] = scores(x,p,m)
    for a,b in [("chosen","constant"), ("chosen","group"), ("B2","B1"), ("B2","B0")]:
        d = out[out.matched] if a.startswith("B") else out
        for kind in ["p","m"]:
            target = d.DepDel15 if kind=="p" else d.DepDelayMinutes
            loss = lambda name: abs(d[name+"_"+kind]-target)**(2 if kind=="p" else 1)
            summary[a+"-"+b+"_"+kind] = {str(k):interval(d.day,loss(a)-loss(b),k) for k in C["blocks"]}
    alert, event = out.chosen_p >= threshold, out.DepDel15 == 1
    summary["confusion"] = dict(tn=int((~alert & ~event).sum()),fp=int((alert & ~event).sum()),
                                fn=int((~alert & event).sum()),tp=int((alert & event).sum()),
                                share=float(alert.mean()), threshold=threshold)
    slices = {}
    for col in ["carrier","tier","weekend","band","route_seen","linked","matched","Diverted"]:
        for k,v in out.groupby(col):
            if len(v)>=C["minimum"]:
                slices[f"{col}={k}"] = scores(v,v.chosen_p.to_numpy(),v.chosen_m.to_numpy(), False)
    summary["slices"] = slices
    bins = pd.cut(out.chosen_p,np.linspace(0,1,11),include_lowest=True)
    summary["reliability"] = [dict(n=len(v),risk=float(v.chosen_p.mean()),observed=float(v.DepDel15.mean()))
                              for _,v in out.groupby(bins,observed=True)]
    return summary


def load_bundle(folder, digest):
    # Local fitted objects only. Never open data downloads or unverified model files.
    path = folder / "fitted.pkl"
    require(path.is_file() and not path.is_symlink() and sha(path) == digest, "Frozen bundle changed")
    with path.open("rb") as f:
        return pickle.load(f)


def score(folder, info, fitted, receipt, *, release=None):
    future = release is not None
    if future:
        build(folder, info, 3, "test", release)
        path = folder / "month3.parquet"
        history = fitted / "month2.parquet"
        require(sha(history) == receipt["outputs"]["2"]["sha"], "Changed history")
    else:
        path = fitted / "month2.parquet"
        from .core import prior
        history = prior("prepare")[0] / "month2.parquet"
    d = pd.read_parquet(path, columns=COLUMNS)
    first = 60 if future else 46
    require(d.day.min() == first, "Unexpected date boundary")
    prior_rows = pd.read_parquet(history, columns=FIELDS, filters=[("day",">=",first-4)])
    links = pair(pd.concat([prior_rows,d[FIELDS]],ignore_index=True))
    d = attach(d,links)
    del links, prior_rows
    info["coverage"] = describe(d)
    bundle = load_bundle(fitted,receipt["bundle"])
    out = forecast(d,bundle)
    result = folder / "predictions.parquet"
    out.to_parquet(result,index=False)
    info["predictions"] = sha(result)
    del d
    info["metrics"] = summarize(out,bundle["threshold"])
    print("Scored", len(out), "rows,", int(out.matched.sum()), "matched")
    for name in ["constant","group","chosen","B0","B1","B2"]:
        r = info["metrics"][name]
        print(name, r["brier"], r["mae"], r["ap"])


def rehearsal(folder, info):
    from .core import prior
    fitted,receipt = prior("calibrate")
    info["note"] = "Technical replay only. Includes calibration rows. No selection permitted."
    info["parent"] = fitted.as_posix()
    score(folder,info,fitted,receipt)
