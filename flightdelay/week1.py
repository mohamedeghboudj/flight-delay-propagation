"""Isolated Week 1 replication. Does not require the reserve or March receipts."""
import json
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .clocks import KEY, airports
from .core import C, code, prior, require, run, sha
from .inputs import AIR, members, source
from .models import ARMS, COLS, fit, matrix, predict, scores, split
from .prepare import build
from .rotations import FIELDS, attach, describe, pair

EVIDENCE = Path("reports/evidence.json")
DEPENDENCIES = ("__init__.py", "core.py", "week1.py", "inputs.py", "clocks.py",
                "prepare.py", "rotations.py", "models.py", "metrics.py")


def inputs():
    result = {"airports": sha(AIR)}
    for month in (1, 2):
        path = source(month)
        with zipfile.ZipFile(path) as z:
            members(z, month)
            doc = z.read("readme.html")
            require(b"DepDel15" in doc and b"Tail_Number" in doc, "Incomplete dictionary")
        result[str(month)] = sha(path)
    return result


def _rows(folder, columns):
    cols = list(dict.fromkeys(["rid", "day", *columns]))
    parts = []
    for month, bounds in [(1, (1, 31)), (2, (32, 45))]:
        frame = pd.read_parquet(folder / f"month{month}.parquet", columns=cols)
        require(set(frame.day) == set(range(bounds[0], bounds[1]+1)), "Wrong service dates")
        require((frame.rid // 10_000_000 == month).all(), "Wrong source ordinal")
        parts.append(frame)
    result = pd.concat(parts, ignore_index=True)
    require(result.rid.is_unique, "Duplicate source ID")
    return result


def development(columns, *, links=False):
    """Load only verified Week 1 outputs. Always include rid and day."""
    folder, receipt = prior("week1")
    current = code()
    require(all(receipt["code"][k] == current[k] for k in DEPENDENCIES), "Rebuild Week 1 code")
    require(receipt["inputs"] == inputs(), "Development source changed")
    names = ["month1.parquet", "month2.parquet"]
    if links:
        names.append("pairs.parquet")
    for name in names:
        require(sha(folder / name) == receipt["files"][name], "Changed " + name)
    d = _rows(folder, columns)
    return attach(d, pd.read_parquet(folder / "pairs.parquet")) if links else d


def diagnostics(folder, month):
    """Keep schedule, outcome and linkage diagnostics segregated from predictors."""
    d = pd.read_parquet(folder / f"month{month}.parquet")
    a = d[d.eligible]
    require(not a.duplicated(KEY).any(), "Duplicate eligible key")
    require((a.DepDel15 == (a.DepDelay >= 15)).all() and
            (a.DepDelayMinutes == a.DepDelay.clip(lower=0)).all(), "Inconsistent labels")
    require((a.cut == a["std"] - 60).all() and (a.atd > a.cut).all(), "Cutoff violation")
    require(matrix(a, "A").equals(matrix(a[["day", "carrier", "Origin", "Dest", "minute",
                                            "CRSElapsedTime", "Distance"]], "A")), "Outcome dependence")
    retrospective = ["rid", "atd", "ata", "DepDelay", "ArrDelay", "elapsed_resid",
                     "dep_ok", "arr_ok", "sched_ok", "return_gate", "leg"]
    d[retrospective].to_parquet(folder / f"events{month}.parquet", index=False)
    missing = d.isna().sum()
    for field in d.select_dtypes(include=["object", "string"]):
        missing[field] += int(d[field].eq("").sum())
    missing.to_csv(folder / f"missing{month}.csv", header=["missing"])
    d.groupby(["carrier", "reason", "Cancelled", "Diverted", "zone_gap", "sched_ok",
               "dep_ok", "arr_ok", "elapsed_resid"], dropna=False, observed=True).size().to_csv(
                   folder / f"clocks{month}.csv")
    a.groupby("day").DepDel15.agg(["size", "sum", "mean"]).to_csv(folder / f"daily{month}.csv")
    unknown = (set(d.Origin) | set(d.Dest)) - set(airports())
    return dict(eligible=len(a), events=int(a.DepDel15.sum()), severe=int((a.DepDelay >= 60).sum()),
                signed_quantiles=a.DepDelay.quantile([0, .25, .5, .75, .9, .99, 1]).to_dict(),
                unmatched=sorted(unknown), waterfall=d.reason.value_counts().to_dict())


def ledger(folder, expected):
    d = _rows(folder, FIELDS)
    links = pair(d)
    links.to_parquet(folder / "pairs.parquet", index=False)
    a = attach(d, links)
    summary = describe(a)
    require(summary["reasons"] == expected["reasons"] and summary["groups"] == expected["groups"],
            "Development cohort differs from the released pilot")
    a[a.eligible].groupby(["carrier", "link", "matched"]).DepDel15.agg(["size", "sum"]).to_csv(
        folder / "coverage.csv")
    return summary


def compare(actual, expected):
    for key in ("n", "events"):
        require(actual[key] == expected["valid_" + key], "Validation population changed")
    for key in ("brier", "mae"):
        require(np.isclose(actual[key], expected["valid_" + key], atol=1e-6, rtol=0),
                "Development metric changed: " + key)


def baselines(folder, reference):
    d = _rows(folder, COLS)
    d = d[d.eligible].sort_values("rid", ignore_index=True)
    results = []
    for lo, hi in C["folds"]:
        train, valid = split(d, lo, hi)
        cutoff = valid.cut.min()
        require(train.atd.max()+15 < cutoff and train.cut.max() < cutoff, "Immature training event")
        forecasts = valid[["day", "rid", "cut", "DepDel15", "DepDelayMinutes"]].copy()
        for family in ("constant", "linear"):
            start = time.perf_counter()
            model = fit(train, "A", family)
            elapsed = time.perf_counter()-start
            p, m = predict(model, valid, "A")
            forecasts[family+"_p"], forecasts[family+"_m"] = p, m
            measured = scores(valid, p, m)
            expected = [r for r in reference if (r["arm"], r["model"], r["lo"], r["hi"])
                        == ("A", family, lo, hi)]
            require(len(expected) == 1 and len(train) == expected[0]["train_n"], "Wrong fold")
            compare(measured, expected[0])
            results.append(dict(lo=lo, hi=hi, model=family, seconds=elapsed, first_cut=int(cutoff),
                                purged=int((d.day < lo).sum()-len(train)), train_n=len(train),
                                valid=measured))
            print(lo, family, len(train), len(valid), measured["brier"], measured["mae"], flush=True)
        forecasts.to_parquet(folder / f"forward{lo}.parquet", index=False)
    return results


def replicate(folder, info):
    published = json.loads(EVIDENCE.read_text(encoding="utf8"))
    info.update(inputs=inputs(), evidence=sha(EVIDENCE), features=ARMS["A"], folds=C["folds"])
    for month in (1, 2):
        build(folder, info, month)
        info[f"audit{month}"] = diagnostics(folder, month)
    info["links"] = ledger(folder, published["links"])
    info["scores"] = baselines(folder, published["folds"])
    require(info["inputs"] == inputs(), "Input changed during reproduction")
    info["files"] = {p.name: sha(p) for p in folder.iterdir() if p.name != "run.json"}
    print("Week 1 verified against published development evidence")


if __name__ == "__main__":
    run("week1", replicate)
