"""Audit late-arrival reporting separately from departure eligibility."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .core import C, prior, require, run, save, sha
from .inputs import CAUSES
from .week1 import development

COUNTS = [75239, 11025, 79087, 657, 63994]
MINUTES = [3624040, 871337, 2246318, 14869, 3590366]
MATRIX = [[35759, 7616], [9763, 41463]]
DISPLAY = ["Carrier", "Weather", "National airspace", "Security", "Late aircraft"]
BUCKETS = ["canceled", "diverted", "missing", "below", "late"]


def fraction(num, den):
    return float(num/den) if den else None


def components(counts, minutes, n):
    total = sum(minutes)
    return [dict(field=k, flights=int(x), minutes=int(y), flight_share=fraction(x, n),
                 minute_share=fraction(y, total))
            for k, x, y in zip(CAUSES, counts, minutes, strict=True)]


def public_summary(evidence):
    c = evidence["causes"]
    require(c["late"] == c["complete"] == 146807 and c["multiple"] == 70661, "Report counts")
    require(set(c["counts"]) == set(c["attributed"]) == set(CAUSES), "Component keys")
    counts = [c["counts"][k] for k in CAUSES]
    minutes = [c["attributed"][k] for k in CAUSES]
    require(counts == COUNTS and minutes == MINUTES and sum(minutes) == 10346930, "Reported minutes")
    flags = ["false", "true"]
    linked = c["linked"]
    require(set(linked) == set(flags) and all(set(v) == set(flags) for v in linked.values()),
            "Linked keys")
    matrix = [[linked[col][row] for col in flags] for row in flags]
    require(matrix == MATRIX, "Linked orientation or counts")
    daily = evidence["daily"]
    sizes = daily["size"]
    require(daily["day"] == list(range(1, 46)) and len(sizes) == 45 and min(sizes) >= 0, "Daily grid")
    groups = evidence["links"]["groups"].values()
    hist = evidence["hist"]
    require(len(hist) == 9 and min(hist) >= 0 and sum(hist) == sum(sizes) ==
            sum(r["n"] for r in groups) == evidence["links"]["eligible"] == 760476, "Schedule totals")
    require(sum(hist[-5:]) == sum(r["events"] for r in groups), "Departure events")
    folds = [r for r in evidence["folds"] if r["arm"] == "A"]
    keys = {(r["lo"], r["hi"], r["model"]) for r in folds}
    require(len(folds) == len(keys) == 9 and keys == {(lo, hi, name) for lo, hi in C["folds"]
            for name in ("constant", "linear", "tree")}, "Schedule keys")
    for r in folds:
        require(sum(sizes[r["lo"]-1:r["hi"]]) == r["valid_n"], "Daily fold totals")
    return dict(complete=c["complete"], multiple=c["multiple"], minutes=sum(minutes),
                components=components(counts, minutes, c["complete"]), matrix=matrix,
                row_totals=[sum(row) for row in matrix], column_totals=list(map(sum, zip(*matrix))),
                positive_by_inbound=[fraction(row[1], sum(row)) for row in matrix],
                discordant=fraction(matrix[0][1]+matrix[1][0], sum(map(sum, matrix))),
                checked=["daily", "histogram", "link groups", "schedule folds"],
                pending="Individual balances, status, missing fields and co-occurrence require local data")


def population(d):
    require(d.rid.is_unique, "Repeated source row")
    flags = d[["exact", "conflict", "status_error"]]
    require(not flags.isna().any().any(), "Unknown exclusion flag")
    clean = d.loc[~flags.any(axis=1)].copy()
    require(clean[["Cancelled", "Diverted"]].isin([0, 1]).all().all() and
            (clean.Cancelled+clean.Diverted <= 1).all(), "Conflicting status")
    ordinary = clean.Cancelled.eq(0) & clean.Diverted.eq(0)
    masks = pd.DataFrame(dict(canceled=clean.Cancelled.eq(1), diverted=clean.Diverted.eq(1),
                              missing=ordinary & clean.ArrDelay.isna(), below=ordinary & clean.ArrDelay.lt(15),
                              late=ordinary & clean.ArrDelay.ge(15)))
    require(masks.sum(axis=1).eq(1).all(), "Population overlap")
    clean["bucket"] = masks.idxmax(axis=1)
    return clean, dict(scheduled=len(d), excluded=len(d)-len(clean),
                       flags={k: int(flags[k].sum()) for k in flags})


def reconcile(x):
    v = x[CAUSES]
    present = v.notna().sum(axis=1)
    complete = present.eq(5)
    total = v.sum(axis=1, min_count=5)
    residual = x.ArrDelay - total
    a = v.to_numpy(dtype=float, na_value=np.nan)
    finite = np.isfinite(a)
    summary = dict(late=len(x), complete=int(complete.sum()), absent=int(present.eq(0).sum()),
                   partial=int(present.between(1, 4).sum()), zeros=int(total.eq(0).sum()),
                   nonfinite=int((~finite & ~np.isnan(a)).sum()), negative=int((a < 0).sum()),
                   fractional=int((finite & (a != np.floor(a))).sum()),
                   excess=int(v.gt(x.ArrDelay, axis=0).sum().sum()),
                   positive=int(residual.gt(0).sum()), negative_residual=int(residual.lt(0).sum()),
                   mismatch=int((complete & residual.ne(0)).sum()))
    return summary, residual


def validate(summary):
    for key in ("nonfinite", "negative", "fractional", "excess", "zeros", "mismatch", "absent", "partial"):
        require(summary[key] == 0, "Unreconciled report: "+key)


def joint(v):
    hits = v.gt(0).astype("int64")
    both = hits.T @ hits
    require(both.equals(both.T) and np.array_equal(np.diag(both), hits.sum()), "Co-occurrence")
    return hits, both


def linked_table(x):
    mask = x.link.eq("linked") & x.LateAircraftDelay.notna()
    known = mask & np.isfinite(x.inbound)
    g = x[known]
    labels = [False, True]
    table = pd.crosstab(g.inbound.ge(15), g.LateAircraftDelay.gt(0)).reindex(
        index=labels, columns=labels, fill_value=0)
    require(table.to_numpy().sum() == len(g), "Linked denominator")
    return table, dict(no_link=int(x.link.ne("linked").sum()),
                       missing_attribution=int((x.link.eq("linked") & x.LateAircraftDelay.isna()).sum()),
                       unknown_prior=int((mask & ~known).sum()))


def breakdown(x):
    rows = []
    for axis in ("carrier", "Dest", "hour"):
        for label, g in x.groupby(axis, observed=True, dropna=False):
            v = g[CAUSES]
            for r in components(v.gt(0).sum(), v.sum(), len(v)):
                if len(v) < 200:
                    r.update(flight_share=None, minute_share=None)
                rows.append(dict(axis=axis, label=label, complete=len(v), supported=len(v) >= 200, **r))
    return pd.DataFrame(rows)


def figures(folder, summary):
    fig = Figure(figsize=(10, 4), layout="constrained")
    axes = fig.subplots(1, 2, sharey=True)
    for ax, key, color, title in zip(axes, ["flight_share", "minute_share"], ["#136780", "#a14c16"],
                                     ["Flights with a positive report", "Share of attributed minutes"]):
        vals = [100*r[key] for r in summary["components"]]
        bars = ax.barh(DISPLAY, vals, color=color, height=.58)
        ax.bar_label(bars, labels=[f"{v:.2f}%" for v in vals], padding=4)
        ax.set(xlim=(0, 68), xlabel="Percent", title=title)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].invert_yaxis()
    fig.suptitle("Reported causes on ordinary late arrivals · Jan 1 – Feb 14, 2025", weight="bold")
    fig.supxlabel(f"{summary['complete']:,} arrivals · {summary['minutes']:,} minutes · "
                  "One flight can have several causes.", fontsize=10)
    fig.savefig(folder / "cause_shares.png", dpi=160, metadata={"Software": "Flight delay pilot"})

    fig = Figure(figsize=(7, 4.5), layout="constrained")
    ax = fig.subplots()
    m = np.asarray(summary["matrix"])
    den = m.sum(axis=1, keepdims=True)
    pct = np.divide(100*m, den, out=np.full(m.shape, np.nan), where=den > 0)
    image = ax.imshow(pct, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    fig.colorbar(image, ax=ax, label="Within row (%)")
    for i, j in np.ndindex(m.shape):
        label = f"{m[i,j]:,}\n{pct[i,j]:.1f}%" if den[i, 0] else "Unavailable"
        ax.text(j, i, label, ha="center", va="center", color="white" if pct[i,j] > 55 else "#10273d")
    ax.set(xticks=[0, 1], xticklabels=["Zero", "Positive"], xlabel="Reported late-aircraft minutes",
           yticks=[0, 1], yticklabels=["Below 15", "15 or more"], ylabel="Prior arrival delay (min)")
    ax.set_title(f"Observed inbound vs reported attribution\n{m.sum():,} linked late arrivals · development")
    fig.savefig(folder / "inbound_attribution.png", dpi=160, metadata={"Software": "Flight delay pilot"})
    return axes, ax


def local_analysis(folder, info, evidence):
    fields = ["carrier", "Origin", "Dest", "minute", "Cancelled", "CancellationCode",
              "Diverted", "DepDelay", "ArrDelay", "exact", "conflict", "status_error", *CAUSES]
    d = development(fields, links=True)
    clean, stats = population(d)
    del d
    info.update(stats, components=CAUSES)
    clean["populated"] = clean[CAUSES].notna().any(axis=1)
    counts = clean.groupby("bucket").populated.agg(["size", "sum"]).reindex(BUCKETS, fill_value=0)
    counts.columns = ["n", "any_component"]
    counts.to_csv(folder / "population.csv")
    require(stats["scheduled"] == 784280 and counts.n.tolist() == [19616, 1647, 0, 616210, 146807]
            and counts.n.sum()+stats["excluded"] == stats["scheduled"], "Population changed")
    codes = clean.loc[clean.bucket.eq("canceled"), "CancellationCode"].astype("string").str.strip()
    codes.replace("", pd.NA).value_counts(dropna=False).to_csv(folder / "cancellations.csv")
    ordinary = clean.loc[~clean.bucket.isin(["canceled", "diverted"])]
    obs = ordinary.dropna(subset=["DepDelay", "ArrDelay"])
    info["missing_pair"] = len(ordinary)-len(obs)
    pd.crosstab(obs.DepDelay.ge(15), obs.ArrDelay.ge(15)).to_csv(folder / "departure_arrival.csv")
    x = clean.loc[clean.bucket.eq("late")].copy()
    del clean, ordinary, obs
    summary, residual = reconcile(x)
    save(folder / "completeness.json", summary)
    residual.value_counts(dropna=False).to_csv(folder / "residuals.csv")
    x[CAUSES].isna().value_counts().to_csv(folder / "nulls.csv")
    validate(summary)
    v = x.loc[x[CAUSES].notna().all(axis=1), CAUSES]
    hits, both = joint(v)
    hits.value_counts().to_csv(folder / "patterns.csv")
    both.to_csv(folder / "cooccurrence.csv")
    report = components(hits.sum(), v.sum(), len(v))
    pd.DataFrame(report).to_csv(folder / "components.csv", index=False)
    x["hour"] = (x.minute % 1440) // 60
    info["unknown_hour"] = int(x.hour.isna().sum())
    breakdown(x).to_csv(folder / "groups.csv", index=False)
    table, exclusions = linked_table(x)
    table.to_csv(folder / "linked.csv")
    info.update(balance=summary, excluded_link=exclusions, multiple=int(hits.sum(axis=1).gt(1).sum()))
    expected = public_summary(evidence)
    require(report == expected["components"] and info["multiple"] == expected["multiple"],
            "Component totals differ")
    require(exclusions["unknown_prior"] == 0 and table.to_numpy().tolist() == expected["matrix"],
            "Linked evidence differs")
    print(summary, exclusions, flush=True)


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
        figures(folder, summary)
        if mode == "development":
            parent, receipt = prior("week1")
            info.update(parent=parent.name, inputs=receipt["inputs"], days=[1, 45])
            local_analysis(folder, info, evidence)
            require(prior("week1")[0] == parent, "Development pointer changed")
        require(info["evidence_digest"] == sha(source), "Evidence changed")
        info["files"] = {p.name: sha(p) for p in folder.iterdir() if p.name != "run.json"}

    run("w2_causes_" + mode, execute)


if __name__ == "__main__":
    main()
