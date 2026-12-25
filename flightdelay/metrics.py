"""Scores compare exact row sets. Quantities are per forecast, in minutes or probability."""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from .core import C, require


def capacity(d, p):
    ordered = pd.DataFrame({"hour": d.cut.to_numpy() // 60, "p": p, "rid": d.rid.to_numpy(),
                            "y": d.DepDel15.to_numpy()}).sort_values(
                                ["hour", "p", "rid"], ascending=[True, False, True])
    grouped = ordered.groupby("hour")
    rank = grouped.cumcount()
    n = grouped.y.transform("size")
    out = {}
    for pct in C["capacity"]:
        take = rank < np.ceil(pct * n)
        hits = ordered.y[take].sum()
        out[str(pct)] = [float(hits / take.sum()), float(hits / ordered.y.sum()) if ordered.y.sum() else None]
    return out


def scores(d, p, m, detailed=True):
    if not len(d):
        return {"n": 0, "unavailable": "empty cohort"}
    y = d.DepDel15.to_numpy(float)
    z = d.DepDelayMinutes.to_numpy(float)
    require(np.isfinite(p).all() and np.isfinite(m).all() and (m >= 0).all()
            and (p >= 0).all() and (p <= 1).all(), "Invalid predictions")
    err = m-z
    out = dict(n=len(d), events=int(y.sum()), prevalence=float(y.mean()), risk=float(p.mean()),
               brier=float(np.mean((p-y)**2)), mae=float(np.abs(err).mean()))
    if detailed:
        out.update(ap=float(average_precision_score(y,p)) if 0 < y.sum() < len(y) else None,
                   capacity=capacity(d, p), median_error=float(np.median(abs(err))),
                   rmse=float(np.sqrt(np.mean(err**2))), bias=float(err.mean()),
                   zero=float(np.mean(m == 0)), severe=int((z>=60).sum()),
                   severe_mae=float(abs(err[z>=60]).mean()) if (z>=60).any() else None)
    return out


def interval(days, values, block=3):
    """Recompute a paired difference of mean losses from daily sums and counts."""
    if not len(days):
        return {"valid": 0}
    grid = np.arange(np.min(days), np.max(days)+1)
    if len(grid) < block:
        return {"valid": 0}
    ix = np.asarray(days, int)-grid[0]
    totals = np.bincount(ix, weights=values, minlength=len(grid))
    sizes = np.bincount(ix, minlength=len(grid))
    rng = np.random.default_rng(C["seed"])
    starts = rng.integers(0, len(grid)-block+1, size=(C["bootstrap"], int(np.ceil(len(grid)/block))))
    ids = (starts[:,:,None]+np.arange(block)).reshape(len(starts),-1)[:,:len(grid)]
    den = sizes[ids].sum(axis=1)
    valid = den>0
    reps = totals[ids].sum(axis=1)[valid]/den[valid]
    return dict(delta=float(np.mean(values)), valid=len(reps),
                ci=np.percentile(reps, [2.5,97.5]).tolist() if len(reps) else None)
