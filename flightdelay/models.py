"""Fixed-budget, forward-only development comparisons."""
import time
import warnings

import numpy as np
import pandas as pd
import psutil
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from . import visible
from .core import C, prior, require, save
from .metrics import scores
from .prepare import read
from .rotations import paired

COLS = ("rid day carrier Origin Dest minute CRSElapsedTime Distance cut atd DepDel15 "
        "DepDelayMinutes eligible Diverted").split()
BASE = "carrier Origin Dest weekday sin cos CRSElapsedTime Distance".split()
PLAN = ["prev_origin", "prev_duration", "gap"]
ARMS = {"A": BASE, "B0": BASE, "B1": BASE + PLAN, "B2": BASE + PLAN + ["inbound"]}
CATS = ["carrier", "Origin", "Dest", "prev_origin", "weekday"]


def matrix(d, arm):
    if arm.startswith("B"):
        require(d.matched.all() and visible(d.available, d.cut, C["lag"]).all(), "Future arrival")
    x = d[["carrier", "Origin", "Dest", "CRSElapsedTime", "Distance"]].copy()
    x["weekday"] = (d.day+1) % 7
    phase = d.minute * (2*np.pi / 1440)
    x["sin"], x["cos"] = np.sin(phase), np.cos(phase)
    if arm in ("B1", "B2"):
        x[PLAN] = d[PLAN]
    if arm == "B2":
        x["inbound"] = d.inbound
    require(set(x) == set(ARMS[arm]), "Feature allowlist violation")
    return x[ARMS[arm]]


def preprocess(x, arm, tree):
    require(list(x) == ARMS[arm], "Unexpected predictor")
    cats = [k for k in CATS if k in x]
    numbers = [k for k in x if k not in cats]
    scale = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    # Dense trees use only low-cardinality one-hot categories.
    if tree:
        cats = [k for k in cats if k in ("carrier", "weekday")]
    return ColumnTransformer([("categorical", OneHotEncoder(handle_unknown="ignore",
                              sparse_output=not tree, dtype=np.float32), cats),
                              ("continuous", scale, numbers)], sparse_threshold=1.0)


def mature(d, cutoff, lag=15):
    return (d.cut < cutoff) & (d.atd + lag < cutoff)


def split(d, lo, hi):
    v = d[d.day.between(lo, hi)]
    require(len(v), "No validation rows")
    t = d[(d.day < lo) & mature(d, v.cut.min())]
    require(len(t) and t.rid.is_unique and v.rid.is_unique and not t.rid.isin(v.rid).any(),
            "Invalid split")
    return t, v


def fit(t, arm, family):
    y, z = t.DepDel15.to_numpy(), t.DepDelayMinutes.to_numpy()
    require(len(np.unique(y)) == 2, "Need two training classes")
    if family == "constant":
        return (float(y.mean(dtype=float)), float(np.median(z)))
    x = matrix(t, arm)
    tree = family == "tree"
    prep = preprocess(x, arm, tree)
    X = prep.fit_transform(x)
    if tree:
        args = dict(**C["trees"], random_state=C["seed"], early_stopping=False)
        clf = HistGradientBoostingClassifier(**args)
        reg = HistGradientBoostingRegressor(loss="absolute_error", **args)
    else:
        clf = LogisticRegression(C=C["C"], max_iter=400, tol=1e-6, random_state=C["seed"])
        reg = Ridge(alpha=C["ridge"], solver="lsqr", tol=1e-6)
    with warnings.catch_warnings(), threadpool_limits(limits=2):
        warnings.simplefilter("error", ConvergenceWarning)
        clf.fit(X,y)
        reg.fit(X,z)
    return prep, clf, reg, X.shape[1]


def predict(model, d, arm):
    if len(model) == 2:
        return tuple(np.full(len(d), k) for k in model)
    prep, clf, reg, _ = model
    x = prep.transform(matrix(d, arm))
    with threadpool_limits(limits=2):
        return clf.predict_proba(x)[:, 1], np.maximum(0, reg.predict(x))


def cohort(study):
    d = read(cols=COLS)
    require(d.day.max() == 45 and d.day.min() == 1, "Need full selection period")
    d = d[d.eligible]
    if study == "rotation":
        d = paired(d)
        d = d[d.matched]
    return d.sort_values("rid", ignore_index=True)


def train(folder, info, study):
    d = cohort(study)
    info.update(parent=str(prior("prepare")[0]), study=study, allowlists=ARMS,
                inputs=prior("prepare")[1]["inputs"], n=len(d), folds=C["folds"])
    results = []
    for lo, hi in C["folds"]:
        t, v = split(d,lo,hi)
        if lo == 15:
            smoke = t.iloc[:20000].copy()
            smoke["DepDel15"] = np.random.default_rng(C["seed"]).permutation(smoke.DepDel15)
            p, m = predict(fit(smoke,"A","linear"),v,"A")
            info["shuffled"] = scores(v,p,m)
            require(info["shuffled"]["ap"] < v.DepDel15.mean()+.07, "Inspect shuffled labels")
        preds = v[["day", "rid", "cut", "DepDel15", "DepDelayMinutes"]].copy()
        arms = ["A"] if study == "schedule" else ["B0", "B1", "B2"]
        for arm in arms:
            families = ["constant","linear","tree"] if arm=="A" else ["linear"]
            for family in families:
                start = time.perf_counter()
                model = fit(t, arm, family)
                elapsed = time.perf_counter()-start
                train_score = scores(t,*predict(model,t,arm),detailed=False)
                p,m = predict(model,v,arm)
                require(preds.rid.equals(v.rid), "Comparison rows changed")
                result = scores(v,p,m)
                row = dict(lo=lo,hi=hi,arm=arm,model=family,train=train_score,valid=result,
                           seconds=elapsed, features=model[-1] if len(model)>2 else 0,
                           rss=psutil.Process().memory_info().rss)
                results.append(row)
                print(lo,arm,family,train_score["brier"],result["brier"],result["ap"],
                      result["mae"],result["risk"]-result["prevalence"],round(elapsed,2),flush=True)
                prefix = family if arm=="A" else arm
                preds[prefix+"_p"],preds[prefix+"_m"] = p,m
                save(folder / "scores.json",results)
                del model
        preds.to_parquet(folder / f"forward{lo}.parquet",index=False)
    info["scores"] = results
