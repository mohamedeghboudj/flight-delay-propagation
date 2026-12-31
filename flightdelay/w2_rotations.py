"""Audit retrospective rotations, selection and matched forward comparisons."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .core import C, prior, require, run, save, sha
from .metrics import scores, interval
from .models import ARMS, COLS, fit, split, predict
from .rotations import FIELDS, describe
from .week1 import compare, development

ARMS_B = ("B0", "B1", "B2")
PAIRS = (("B2", "B1"), ("B1", "B0"), ("B2", "B0"))
ID = ["rid", "day", "DepDel15", "DepDelayMinutes"]
LAGS = (0, 5, 15)
LIMITS = (240, 360, 720)


def public_summary(evidence):
    links = evidence["links"]
    g = links["groups"]
    require(set(g) == {"matched", "omitted", "unlinked"}, "Group names")
    require(sum(links["reasons"].values()) == links["eligible"] == 760476 and
            min(links["reasons"].values()) >= 0, "Reason totals")
    require(sum(r["n"] for r in g.values()) == links["eligible"] and
            g["matched"]["n"] == links["lag"]["5"] == 266783 and
            g["matched"]["n"] + g["omitted"]["n"] == links["reasons"]["linked"] == 521450,
            "Visibility totals")
    require(g["unlinked"]["late_inbound"] is None and
            g["matched"]["late_inbound"] + g["omitted"]["late_inbound"] == 88051, "Inbound totals")
    for row in g.values():
        require(0 <= row["events"] <= row["n"], "Event count")
    bands = links["bands"]
    require(len({(r["late"], r["band"]) for r in bands}) == len(bands) == 8 and
            all(type(r["late"]) is bool and 0 <= r["recovered"] <= r["n"] for r in bands)
            and sum(r["n"] for r in bands) == 521450, "Band grid")
    late = [r for r in bands if r["late"]]
    require(sum(r["n"] for r in late) == 88051 and sum(r["recovered"] for r in late) == 29005,
            "Recovery count")
    require([links["lag"][str(k)] for k in LAGS] == [306117, 266783, 192582] and
            [links["horizon"][str(k)] for k in LIMITS] == [507978, 521450, 640726], "Timing sensitivity")
    rows = [r for r in evidence["folds"] if r["arm"] in ARMS_B]
    keys = {(r["lo"], r["hi"], r["arm"]) for r in rows if r["model"] == "linear"}
    require(len(rows) == len(keys) == 9 and keys == {(i, j, k) for i, j in C["folds"] for k in ARMS_B},
            "Matched fold grid")
    folds = []
    for (lo, hi), n, events in zip(C["folds"], [41471, 65244, 84091], [2541, 3289, 5862], strict=True):
        arm = {r["arm"]: r for r in rows if r["lo"] == lo}
        for field in ("train_n", "train_events", "valid_n", "valid_events"):
            require(len({r[field] for r in arm.values()}) == 1, "Different populations")
        require((arm["B0"]["valid_n"], arm["B0"]["valid_events"]) == (n, events), "Matched count")
        diff = {a+"-"+b+"_"+k: arm[a]["valid_"+k]-arm[b]["valid_"+k]
                for a, b in PAIRS for k in ("brier", "mae")}
        folds.append(dict(lo=lo, hi=hi, n=n, events=events, diff=diff))
    weights = [f["n"] for f in folds]
    means = {k: dict(pooled=float(np.average([f["diff"][k] for f in folds], weights=weights)),
                     equal=float(np.mean([f["diff"][k] for f in folds]))) for k in folds[0]["diff"]}
    groups = {k: dict(**r, risk=r["events"]/r["n"], coverage=r["n"]/links["eligible"]) for k, r in g.items()}
    return dict(groups=groups, bands=bands, recovery=29005/88051, folds=folds, contrasts=means,
                lag=links["lag"], horizon=links["horizon"], reasons=links["reasons"],
                pending="Local identities and paired intervals")


def check_neighbors(d, x):
    """Rebuild adjacency before any eligibility or duration filter."""
    require(d.rid.is_unique and x.rid.is_unique and x.prev.notna().all() and x.prev.is_unique,
            "Duplicated leg or missing predecessor")
    cols = ["rid", "tail", "atd", "std", "ata", "Cancelled"]
    chain = d.loc[~d.exact & d["tail"].ne(""), cols].copy()
    chain["clock"] = chain.atd.where(chain.Cancelled.eq(0)).fillna(chain["std"])
    chain.sort_values(["tail", "clock", "rid"], inplace=True)
    chain["tie"] = chain.duplicated(["tail", "clock"], keep=False)
    group = chain.groupby("tail", sort=False)
    chain["expected"] = group.rid.shift()
    chain["ambiguous"] = chain.tie | group.tie.shift(fill_value=False)
    active = chain.ata.fillna(-np.inf).groupby(chain["tail"], sort=False).cummax()
    chain["active"] = active.groupby(chain["tail"], sort=False).shift()
    ordered = chain.set_index("rid").loc[x.rid]
    require(np.array_equal(ordered.expected.to_numpy(), x.prev.to_numpy()) and
            not ordered.ambiguous.any(), "Skipped or tied neighbor")
    require((ordered.active.to_numpy() <= x.atd.to_numpy()).all(), "Earlier movement active")
    del chain, ordered, group, active
    fields = ["rid", "day", "tail", "carrier", "did", "sta", "ata", "ArrDelay", "leg", "Origin", "std"]
    m = x.merge(d[fields].add_prefix("p_"), left_on="prev", right_on="p_rid", how="left",
                validate="one_to_one", indicator=True)
    require(len(m) == len(x) and m._merge.eq("both").all(), "Missing predecessor")
    valid = (m.leg & m.p_leg & m["tail"].eq(m.p_tail) & m.carrier.eq(m.p_carrier)
             & m.oid.eq(m.p_did) & m.p_day.le(m.day) & m.p_ata.le(m.atd)
             & m.available.eq(m.p_ata) & m.inbound.eq(m.p_ArrDelay)
             & m.prev_origin.eq(m.p_Origin) & m.prev_duration.eq(m.p_sta-m.p_std)
             & m.gap.eq(m["std"]-m.p_sta) & m.gap.gt(0) & m.gap.le(720)
             & m.ground.eq(m.atd-m.p_ata) & m.change.eq(m.inbound-m.DepDelay)
             & m.change.eq(m.gap-m.ground) & m.short.eq(m.gap.between(1, 19))
             & m.midnight.eq(m.day.ne(m.p_day)) & m.link.eq("linked").eq(m.gap.le(360)))
    require(valid.fillna(False).all(), "Continuity or timing identity")


def summarize(g):
    n = len(g)
    return dict(n=n, events=int(g.DepDel15.sum()), risk=float(g.DepDel15.mean()) if n else None)


def sensitivity(a):
    rows = []
    x = a[a.link.eq("linked")]
    pool = a[a.link.isin(["linked", "long_gap"])]
    previous = pd.Series(True, index=x.index)
    for lag in LAGS:
        mask = x.available + lag <= x.cut
        require(not (mask & ~previous).any(), "Non-nested lag")
        if lag == 5:
            require((mask == x.matched).all(), "Lag mismatch")
        for included in [True, False]:
            rows.append(dict(kind="lag", minutes=lag, included=included,
                             **summarize(x.loc[mask == included])))
        previous = mask
    for limit in LIMITS:
        keep = pool.gap.gt(0) & pool.gap.le(limit)
        rows.append(dict(kind="horizon", minutes=limit, included=True, **summarize(pool[keep])))
    return pd.DataFrame(rows)


def recovery_table(x):
    rows = []
    band = pd.cut(x.gap, [0, 45, 90, 180, 360])
    for label, keep in [("all", x.gap.gt(0)), ("exclude short", x.gap.ge(20))] + [
            (str(k), band.eq(k)) for k in band.cat.categories]:
        for late in [False, True]:
            g = x[keep & x.inbound.ge(15).eq(late)]
            below = g.DepDelay.lt(15).to_numpy(float)
            r = dict(band=label, late=late, **summarize(g), below=int(below.sum()),
                     fraction=float(below.mean()) if len(g) else None,
                     change_mean=float(g.change.mean()) if len(g) else None,
                     change_median=float(g.change.median()) if len(g) else None)
            for block in (3, 7):
                boot = interval(g.day, below, block)
                low, high = boot.get("ci") or [None, None]
                r.update({f"low{block}": low, f"high{block}": high, f"valid{block}": boot["valid"]})
            rows.append(r)
    return pd.DataFrame(rows)


def check_predictions(out, v):
    require(out.rid.is_unique and out[ID].equals(v[ID]), "Paired IDs or labels differ")


def contrasts(d, expected):
    result = {}
    require(d.rid.is_unique, "Repeated validation row")
    for a, b in PAIRS:
        for kind in ("brier", "mae"):
            key = a+"-"+b+"_"+kind
            if kind == "brier":
                y = d.DepDel15.to_numpy(float)
                diff = (d[a+"_p"].to_numpy()-y)**2 - (d[b+"_p"].to_numpy()-y)**2
            else:
                z = d.DepDelayMinutes.to_numpy(float)
                diff = abs(d[a+"_m"].to_numpy()-z) - abs(d[b+"_m"].to_numpy()-z)
            require(abs(diff.mean()-expected[key]["pooled"]) < 1e-6, "Pooled loss mismatch")
            result[key] = {str(k): interval(d.day, diff, k) for k in (3, 7)}
    return result


def matched_models(folder, b, evidence, info):
    rows, frames = [], []
    require(len(b) == 266783 and b.rid.is_unique and b.link.eq("linked").all(), "Matched population")
    for lo, hi in C["folds"]:
        t, v = split(b, lo, hi)
        require(t.atd.max()+15 < v.cut.min() and t.cut.max() < v.cut.min(), "Unready labels")
        out = v[ID].copy()
        for arm in ARMS_B:
            start = time.perf_counter()
            model = fit(t, arm, "linear")
            seconds = time.perf_counter()-start
            train = scores(t, *predict(model, t, arm), detailed=False)
            p, m = predict(model, v, arm)
            check_predictions(out, v)
            out[arm+"_p"], out[arm+"_m"] = p, m
            valid = scores(v, p, m)
            expected = next(r for r in evidence["folds"] if r["arm"] == arm and r["lo"] == lo)
            compare(valid, expected)
            require(train["n"] == expected["train_n"] and train["events"] == expected["train_events"],
                    "Matched training count")
            rows.append(dict(lo=lo, hi=hi, arm=arm, features=model[-1], seconds=seconds,
                             first_cut=int(v.cut.min()), purged=int((b.day < lo).sum()-len(t)),
                             train_n=train["n"], train_events=train["events"],
                             train_brier=train["brier"], train_mae=train["mae"],
                             gap_brier=valid["brier"]-train["brier"], gap_mae=valid["mae"]-train["mae"],
                             gap_risk=valid["risk"]-valid["prevalence"], **valid))
            print(lo, arm, valid["brier"], valid["mae"], flush=True)
        frames.append(out)
    pooled = pd.concat(frames, ignore_index=True)
    require(len(pooled) == 190806, "Pooled matched size")
    info["contrasts"] = contrasts(pooled, public_summary(evidence)["contrasts"])
    pd.DataFrame(rows).to_csv(folder / "matched_scores.csv", index=False)
    pooled.to_parquet(folder / "matched.parquet", index=False)
    save(folder / "contrasts.json", info["contrasts"])


def selection_plot(folder, table):
    fig = Figure(figsize=(7, 4), layout="constrained")
    ax = fig.subplots()
    for included, label in [(True, "Visible"), (False, "Omitted")]:
        g = table[(table.kind == "lag") & (table.included == included)]
        ax.plot(g.minutes, g.risk*100, marker="o", label=label)
        for row in g.itertuples():
            ax.annotate(f"{row.n:,}", (row.minutes, row.risk*100), xytext=(0, 7),
                        textcoords="offset points", ha="center")
    ax.margins(x=.12, y=.18)
    ax.set(xticks=LAGS, xlabel="Publication lag (minutes)", ylabel="Late departures (%)",
           title="Selection among linked flights · development · counts at each point")
    ax.legend(loc="center right")
    fig.savefig(folder / "selection.png", dpi=160)


def local_analysis(folder, info, evidence):
    d = development(sorted(set(FIELDS+COLS)), links=True)
    require(d.rid.is_unique and len(d) == 784280, "Movement ledger")
    eligible = d.eligible
    check_neighbors(d, d[eligible & d.link.isin(["linked", "long_gap"]) & d.gap.le(720)])
    actual = describe(d)
    for key in ("groups", "reasons", "lag", "horizon"):
        require(json.loads(json.dumps(actual[key])) == evidence["links"][key], "Ledger drift "+key)
    a = d.loc[eligible].copy()
    del d
    x = a[a.link.eq("linked")]
    info.update(links=actual, cross_day=int(x.midnight.sum()), short=int(x.short.sum()),
                features={k: ARMS[k] for k in ARMS_B}, folds=C["folds"])
    a["group"] = np.select([a.matched, a.link.eq("linked")], ["matched", "omitted"], "unlinked")
    a.groupby(["carrier", "group", "link"], observed=True).DepDel15.agg(["size", "sum"]).to_csv(
        folder / "coverage.csv")
    coverage = sensitivity(a)
    for row in coverage[coverage.included].itertuples():
        require(row.n == actual[row.kind][row.minutes], "Timing sensitivity mismatch")
    coverage.to_csv(folder / "sensitivity.csv", index=False)
    selection_plot(folder, coverage)
    rec = recovery_table(x)
    for ref in evidence["links"]["bands"]:
        r = rec[(rec.band == ref["band"]) & (rec.late == ref["late"])].iloc[0]
        require(r.n == ref["n"] and r.below == ref["recovered"] and
                abs(r.change_mean-ref["mean_change"]) < 1e-4 and r.change_median == ref["median_change"],
                "Recovery mismatch")
    rec.to_csv(folder / "recovery.csv", index=False)
    b = a.loc[a.matched].sort_values("rid", ignore_index=True)
    del a, x
    matched_models(folder, b, evidence, info)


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

    run("w2_rotations_" + mode, execute)


if __name__ == "__main__":
    main()
