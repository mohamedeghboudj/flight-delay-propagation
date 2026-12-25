"""Stream inputs, apply outcome-blind calendar partitions and reconcile exclusions."""
import pandas as pd

from .clocks import airports, classify, normalize
from .core import prior, require, sha, code
from .inputs import AIR, chunks, source


def fingerprints():
    info = prior("check")[1]["inputs"]
    require(sha(AIR) == info["airports"] and all(sha(source(i)) == info[str(i)]["zip"]
            for i in (1, 2, 3)), "Inputs changed. Repeat check.")
    return info


def quality(d):
    flags = ["zone_gap", "key_gap", "exact", "conflict", "missing_label", "status_error",
             "label_error", "departed", "return_gate", "eligible", "leg", "Cancelled", "Diverted"]
    counts = {k: int(d[k].sum()) for k in flags}
    counts.update(rows=len(d), no_tail=int(d["tail"].eq("").sum()),
                  bad_schedule=int((~d.sched_ok).sum()),
                  bad_gate=int((~d.dep_ok & d.DepDelay.notna()).sum()),
                  bad_arrival=int((~d.arr_ok & d.ArrDelay.notna()).sum()),
                  elapsed_conflicts=int(d.elapsed_resid.fillna(0).ne(0).sum()))
    return counts


def build(folder, info, month, mode="development", release=None):
    lookup = airports()
    pieces = []
    for raw in chunks(month, info, 2000 if mode == "sample" else None, release=release):
        if month == 2:
            late = raw.FlightDate.ge("2025-02-15")
            raw = raw[late if mode == "reserve" else ~late].reset_index(drop=True)
        if len(raw):
            pieces.append(normalize(raw, lookup))
    require(pieces, "Empty partition")
    d = pd.concat(pieces, ignore_index=True)
    del pieces
    classify(d)
    q = quality(d)
    table = d.groupby(["day", "carrier", "reason"], observed=True).size().reset_index(name="n")
    require(table.n.sum() == len(d), "Unreconciled exclusions")
    table.to_parquet(folder / f"waterfall{month}.parquet", index=False)
    f = folder / f"month{month}.parquet"
    d.to_parquet(f, index=False)
    info.setdefault("outputs", {})[str(month)] = dict(sha=sha(f), counts=q)
    print(month, q, flush=True)


def prepare(folder, info, months=(1, 2), mode="development"):
    info["inputs"] = fingerprints()
    for m in months:
        require(m in (1, 2), "March locked")
        build(folder, info, m, mode)


def read(stage="prepare", cols=None):
    folder, info = prior(stage)
    require(info["inputs"] == fingerprints(), "Stale inputs")
    for name in ("core.py", "clocks.py", "inputs.py", "prepare.py"):
        require(info["code"][name] == code()[name], "Rebuild changed preparation")
    frames = []
    for m, detail in info["outputs"].items():
        f = folder / f"month{m}.parquet"
        require(sha(f) == detail["sha"], "Changed partition")
        frames.append(pd.read_parquet(f, columns=cols))
    return pd.concat(frames, ignore_index=True)
