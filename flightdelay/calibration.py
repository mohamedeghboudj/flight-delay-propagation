"""Fit final models before the reserved fortnight. No tuning on March."""
import pickle

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from .core import C, prior, require, sha, code
from .metrics import scores
from .models import ARMS, COLS, cohort, mature, fit, predict
from .prepare import build, fingerprints

FAMILIES = {"constant":"constant", "linear":"linear", "tree":"tree",
            "B0":"linear", "B1":"linear", "B2":"linear"}


def group_reference(t):
    groups = t.groupby(["carrier", t.minute // 240]).agg(
        events=("DepDel15","sum"), n=("rid","size"), median=("DepDelayMinutes","median"))
    groups["risk"] = (groups.events+100*t.DepDel15.mean())/(groups.n+100)
    return groups


def group_predict(groups, v, constant):
    key = pd.MultiIndex.from_arrays([v.carrier,v.minute//240])
    x = groups.reindex(key)
    return x.risk.fillna(constant[0]).to_numpy(), x["median"].fillna(constant[1]).to_numpy()


def logit(p):
    p = p.clip(1e-6, 1-1e-6)
    return np.log(p/(1-p)).reshape(-1,1)


def calibrate(folder, info):
    for stage in ["schedule","rotation"]:
        f, r = prior(stage)
        require(r["parent"] == str(prior("prepare")[0]) and all(
            r["code"][k] == code()[k] for k in ("models.py","metrics.py","rotations.py")),
            "Repeat development comparisons")
        info[stage] = f.as_posix()
    info["inputs"] = fingerprints()
    build(folder,info,2,"reserve")
    cols = COLS
    v = pd.read_parquet(folder / "month2.parquet", columns=cols)
    require(v.day.min()==46 and v.day.max()==59, "Wrong calibration window")
    v = v[v.eligible]
    check = v[v.day>=53]
    train = v[(v.day<53) & mature(v, check.cut.min())]
    packed = {}
    info["allowlists"] = ARMS
    for study, names in [("schedule", ["constant","linear","tree"]), ("rotation", ["B0","B1","B2"])]:
        t = cohort(study)
        t = t[mature(t, v.cut.min())]
        info[study+"_fit"] = dict(n=len(t), last=int(t.atd.max()), first_cut=int(v.cut.min()))
        for name in names:
            arm = name if name.startswith("B") else "A"
            packed[name] = fit(t,arm,FAMILIES[name])
        if study=="schedule":
            packed["groups"] = group_reference(t)
            packed["routes"] = set(zip(t.Origin,t.Dest))
            traffic = t.Origin.value_counts()
            packed["tiers"] = pd.qcut(traffic.rank(method="first"),3,labels=["low","mid","high"]).to_dict()
        del t
    model = packed["tree"]
    p, _ = predict(model,train,"A")
    raw, _ = predict(model,check,"A")
    median = np.full(len(check),packed["constant"][1])
    require(train.DepDel15.sum() >= 200 and check.DepDel15.sum() >= 200, "Calibration support")
    sig = LogisticRegression(C=1, max_iter=300).fit(logit(p),train.DepDel15)
    alt = sig.predict_proba(logit(raw))[:,1]
    before, after = scores(check,raw,median), scores(check,alt,median)
    accept = (after["brier"] < before["brier"] and after["ap"] >= before["ap"]-.01 and
              after["capacity"]["0.1"][1] >= before["capacity"]["0.1"][1]-.02)
    packed["sigmoid"] = sig if accept else None
    packed["threshold"] = float(np.quantile(alt if accept else raw,.90))
    info.update(raw=before, sigmoid=after, accepted=bool(accept), threshold=packed["threshold"],
                calibration_train=len(train), baselines=FAMILIES)
    print("Calibration", len(train), len(check), before["brier"], after["brier"], accept,
          packed["threshold"], flush=True)
    # Only this project-generated bundle is ever read, after frozen digest verification.
    target = folder / "fitted.pkl"
    with target.open("xb") as stream:
        pickle.dump(packed, stream, protocol=5)
    info["bundle"] = sha(target)
    # Keep demonstration scores out-of-fold. Use their own threshold from the preceding fold.
    base = prior("schedule")[0]
    past = pd.read_parquet(base / "forward22.parquet")
    replay = pd.read_parquet(base / "forward32.parquet")
    replay = replay[(replay.cut // 60) == (33*24+15)].copy()
    threshold = float(past.tree_p.quantile(.9))
    replay["alert"] = replay.tree_p >= threshold
    replay.to_parquet(folder / "replay.parquet",index=False)
    info["replay"] = dict(n=len(replay),threshold=threshold, alerts=int(replay.alert.sum()),
                          events=int(replay.DepDel15.sum()),hits=int(replay.loc[replay.alert,"DepDel15"].sum()))
    print(info["replay"])
