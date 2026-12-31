"""Audit schedule forecasting on strictly forward, development-only windows."""
import argparse
import json
import time
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .calibration import group_predict, group_reference
from .core import C, prior, require, run, save, sha
from .metrics import interval, scores
from .models import ARMS, COLS, fit, predict, split
from .week1 import compare, development

FAMILIES = ("constant", "linear", "tree")
LOSSES = ("brier", "mae")
ID = ["rid", "day", "DepDel15", "DepDelayMinutes"]


def stability(rows):
    result = {}
    for name in sorted({r["model"] for r in rows}):
        group = [r for r in rows if r["model"] == name]
        result[name] = dict(fit_seconds=sum(r["seconds"] for r in group))
        for loss in LOSSES:
            key = "valid_" + loss
            vals = [r[key] for r in group]
            worst = max(group, key=lambda r: r[key])
            result[name][loss] = dict(
                mean=mean(vals), sd=stdev(vals), worst=worst[key], window=[worst["lo"], worst["hi"]],
                pooled=float(np.average(vals, weights=[r["valid_n"] for r in group])),
                wins=sum(r["delta_" + loss] < 0 for r in group))
    return result


def public_summary(evidence):
    rows = [dict(r) for r in evidence["folds"] if r["arm"] == "A"]
    idx = {(r["lo"], r["hi"], r["model"]): r for r in rows}
    keys = [(lo, hi, k) for lo, hi in C["folds"] for k in FAMILIES]
    require(len(rows) == len(idx) and set(idx) == set(keys), "Schedule fold grid")
    for (lo, hi, _), r in idx.items():
        base = idx[lo, hi, "constant"]
        require(r["seconds"] >= 0 and all(r[k] == base[k] for k in
                ("train_n", "train_events", "valid_n", "valid_events")), "Fold population or time")
        for loss in LOSSES:
            r["gap_" + loss] = r["valid_" + loss] - r["train_" + loss]
            r["delta_" + loss] = r["valid_" + loss] - base["valid_" + loss]
    rows = [idx[k] for k in keys]
    return dict(folds=rows, stability=stability(rows), n=sum(r["valid_n"] for r in rows
                if r["model"] == "constant"), pending="Paired intervals need local day and loss vectors")


def mask_stations(d):
    return d.assign(Origin="MASK", Dest="MASK")


def strata(t, v):
    stations = t.Origin.value_counts()
    volume = v.Origin.map(stations).fillna(0)
    # Absolute cut points avoid ties and make the definition stable between folds.
    routes = pd.MultiIndex.from_frame(t[["Origin", "Dest"]])
    seen = pd.MultiIndex.from_frame(v[["Origin", "Dest"]]).isin(routes)
    return dict(carrier=v.carrier, six_hour=(v.minute % 1440) // 360, weekend=(v.day+1) % 7 >= 5,
                route_seen=pd.Series(seen, index=v.index),
                origin_volume=pd.cut(volume, [-1, 0, 999, 9999, np.inf],
                                     labels=["unseen", "1-999", "1000-9999", "10000+"]))


def bins(y, p):
    idx = np.searchsorted(np.arange(1, 10) / 10, p, side="right")
    for j in range(10):
        mask = idx == j
        n = int(mask.sum())
        events = int(y[mask].sum())
        risk = float(p[mask].mean()) if n else None
        yield dict(lower=j/10, upper=(j+1)/10, n=n, events=events, risk=risk,
                   prevalence=events/n if n else None, gap=risk-events/n if n else None)


def error_slices(v, groups, p, m):
    for axis, labels in groups.items():
        for label, ix in labels.groupby(labels, observed=True, dropna=False).indices.items():
            x = v.iloc[ix]
            if len(x) < 200:
                continue
            result = scores(x, p[ix], m[ix], detailed=False)
            severe = x.DepDelayMinutes.to_numpy() >= 60
            err = m[ix] - x.DepDelayMinutes.to_numpy()
            yield dict(axis=axis, label=str(label), **result, gap=result["risk"]-result["prevalence"],
                       severe=int(severe.sum()), bias=float(err.mean()),
                       severe_mae=float(np.abs(err[severe]).mean()) if severe.any() else None)


def attach(out, v, name, p, m):
    require(out[ID].equals(v[ID]) and out.rid.is_unique, "Prediction identity")
    out[name+"_p"], out[name+"_m"] = p, m


def paired(d, name, base, loss):
    y, z = d.DepDel15.to_numpy(float), d.DepDelayMinutes.to_numpy(float)

    def errors(k):
        if loss == "brier":
            return (d[k+"_p"].to_numpy()-y)**2
        return np.abs(d[k+"_m"].to_numpy()-z)

    diff = errors(name)-errors(base)
    return {str(block): interval(d.day, diff, block) for block in (3, 7)}


def diagnostics(metric, base):
    gap = metric["risk"]-metric["prevalence"]
    return dict(calibration_gap=gap, excess=gap*metric["n"], flag_gap=abs(gap) > .02,
                flag_ap=metric["ap"] < base["ap"]-.01,
                flag_recall=metric["capacity"]["0.1"][1] < base["capacity"]["0.1"][1]-.02)


def reliability(folder, frame):
    fig = Figure(figsize=(12, 7), layout="constrained")
    axes = fig.subplots(2, 3, height_ratios=[3, 1])
    for j, (lo, hi) in enumerate(C["folds"]):
        top, bottom = axes[:, j]
        top.plot([0, 1], [0, 1], color="gray", ls="--")
        for i, (key, b) in enumerate(frame[frame.lo == lo].groupby("model")):
            b = b[b.n > 0]
            line, = top.plot(b.risk, b.prevalence, marker="o", label=key)
            bottom.bar(b.lower+.02+i*.02, b.n, width=.019, color=line.get_color())
        top.set(title=f"Service days {lo}–{hi}", xlabel="Mean risk", ylabel="Observed frequency",
                xlim=(0, 1), ylim=(0, 1))
        bottom.set(yscale="log", xlabel="Risk bin", ylabel="Flights (log)", xlim=(0, 1))
    axes[0, 0].legend()
    fig.suptitle("Eligible departures · forward validation · nonempty probability bins")
    fig.savefig(folder / "calibration.png", dpi=160)


def local_analysis(folder, info, evidence):
    a = development(COLS)
    a = a.loc[a.eligible].sort_values("rid", ignore_index=True)
    require(len(a) == 760476 and a.rid.is_unique, "Schedule population")
    info.update(eligible=len(a), features=ARMS["A"], tree_excludes=["Origin", "Dest"],
                group=["carrier", "minute // 240"], folds=C["folds"])
    reference = public_summary(evidence)["folds"]
    rows, tables, slices, frames = [], [], [], []
    for lo, hi in C["folds"]:
        t, v = split(a, lo, hi)
        require(t.atd.max()+15 < v.cut.min() and t.cut.max() < v.cut.min(), "Immature label")
        groups = strata(t, v)
        batch = v.groupby(v.cut // 60).size()
        shares = {str(p): float(np.ceil(batch*p).sum()/len(v)) for p in C["capacity"]}
        out = v[ID].copy()
        for name in (*FAMILIES, "grouped", "masked"):
            train = None
            start = time.perf_counter()
            if name == "grouped":
                model = group_reference(t)
                seconds = time.perf_counter()-start
                features = 2
                p, m = group_predict(model, v, constant)
            else:
                masked = name == "masked"
                source, target = (mask_stations(t), mask_stations(v)) if masked else (t, v)
                model = fit(source, "A", "linear" if masked else name)
                seconds = time.perf_counter()-start
                features = model[-1] if len(model) > 2 else 0
                if name == "constant":
                    constant = model
                train = scores(source, *predict(model, source, "A"), detailed=False)
                p, m = predict(model, target, "A")
                require(target[ID].equals(v[ID]), "Masked validation changed")
            valid = scores(v, p, m)
            if name == "constant":
                base = valid
            if name in FAMILIES:
                expected = next(r for r in reference if r["lo"] == lo and r["model"] == name)
                compare(valid, expected)
                require(train["n"] == expected["train_n"] and train["events"] == expected["train_events"],
                        "Training population")
            attach(out, v, name, p, m)
            gaps = {k: valid[k]-train[k] if train else None for k in LOSSES}
            rows.append(dict(lo=lo, hi=hi, model=name, train=train, valid=valid, gaps=gaps,
                             seconds=seconds, features=features, first_cut=int(v.cut.min()),
                             purged=int((a.day < lo).sum()-len(t)), review_fraction=shares,
                             **diagnostics(valid, base), valid_n=len(v),
                             **{"valid_"+k: valid[k] for k in LOSSES},
                             **{"delta_"+k: valid[k]-base[k] for k in LOSSES}))
            if name != "masked":
                tables.extend(dict(lo=lo, model=name, **r) for r in bins(v.DepDel15.to_numpy(), p))
                slices.extend(dict(lo=lo, model=name, **r) for r in error_slices(v, groups, p, m))
            print(lo, name, round(valid["brier"], 7), round(valid["mae"], 4), flush=True)
            del model
        out.to_parquet(folder / f"forward{lo}.parquet", index=False)
        frames.append(out)
    pooled = pd.concat(frames, ignore_index=True)
    require(pooled.rid.is_unique and len(pooled) == 524065, "Forward coverage")
    pairs = [(n, "constant") for n in ("linear", "tree", "grouped")] + [("tree", "grouped")]
    contrasts = {n+"-"+b: {k: paired(pooled, n, b, k) for k in LOSSES} for n, b in pairs}
    station = {str(lo): paired(d, "masked", "linear", "brier")
               for (lo, _), d in zip(C["folds"], frames, strict=True)}
    station["pooled"] = paired(pooled, "masked", "linear", "brier")
    info.update(n=len(pooled), stability=stability(rows))
    save(folder / "forward_scores.json", dict(folds=rows, stability=info["stability"], paired=contrasts))
    save(folder / "station_contrast.json", station)
    pd.DataFrame(slices).to_csv(folder / "error_slices.csv", index=False)
    frame = pd.DataFrame(tables)
    frame.to_csv(folder / "risk_bins.csv", index=False)
    reliability(folder, frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=["public", "development"])
    mode = parser.parse_args().mode

    def execute(folder, info):
        source = Path("reports/evidence.json")
        info.update(mode=mode, evidence_digest=sha(source))
        evidence = json.loads(source.read_text(encoding="utf8"))
        summary = public_summary(evidence)
        save(folder / "summary.json", summary)
        if mode == "development":
            parent, receipt = prior("week1")
            info.update(parent=parent.name, inputs=receipt["inputs"], days=[1, 45])
            local_analysis(folder, info, evidence)
            require(prior("week1")[0] == parent, "Development pointer changed")
        require(info["evidence_digest"] == sha(source), "Evidence changed")
        info["files"] = {p.name: sha(p) for p in folder.iterdir() if p.name != "run.json"}

    run("w2_schedule_" + mode, execute)


if __name__ == "__main__":
    main()
