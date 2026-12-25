"""Adjacent observed legs only. All pair construction is retrospective."""
import numpy as np
import pandas as pd

from . import visible
from .core import C, prior, require, save, sha
from .prepare import read

FIELDS = ("rid day carrier tail oid did Origin Dest std sta atd ata cut DepDelay "
          "ArrDelay DepDel15 eligible leg exact conflict Cancelled Diverted return_gate").split()


def pair(d):
    d = d.loc[~d.exact & d["tail"].ne("")].copy()
    d["order"] = d.atd.fillna(d["std"])
    # A cancellation or unresolved movement is a barrier at its scheduled time.
    d.loc[d.Cancelled.eq(1), "order"] = d.loc[d.Cancelled.eq(1), "std"]
    d.sort_values(["tail", "order", "rid"], inplace=True, ignore_index=True)
    d["tie"] = d.duplicated(["tail", "order"], keep=False)
    prior_cols = ["rid", "day", "carrier", "did", "sta", "ata", "ArrDelay", "leg",
                  "tie", "Origin", "Cancelled", "std", "order"]
    g = d.groupby("tail", sort=False)
    p = g[prior_cols].shift()
    gap = d["std"] - p.sta
    actual = d.atd - p.ata
    delta = p.ArrDelay - d.DepDelay
    unknown = d.loc[d.order.isna(), ["tail", "day"]]
    keys = pd.MultiIndex.from_frame(unknown)
    conflict = pd.Series(False, index=d.index)
    for offset in (0, 1):
        conflict |= pd.MultiIndex.from_arrays([d["tail"], d.day - offset]).isin(keys)
    # Flag a movement still in progress even when an intervening row is invalid.
    active = d.ata.fillna(-np.inf).groupby(d["tail"]).cummax().groupby(d["tail"]).shift()
    flags = {
        "unknown_order": conflict, "first": p.rid.isna(),
        "tie": d.tie | p.tie.eq(True), "cancellation": d.Cancelled.eq(1) | p.Cancelled.eq(1),
        "unresolved_leg": ~d.leg | ~p.leg.eq(True),
        "carrier": d.carrier.ne(p.carrier), "airport": d.oid.ne(p.did),
        "overlap": d.atd.lt(active) | actual.lt(0), "future_date": p.day.gt(d.day),
        "schedule_overlap": gap.le(0), "long_gap": gap.gt(C["max_turn"])
    }
    reason = np.select([a.fillna(True).to_numpy(bool) for a in flags.values()], list(flags), "linked")
    out = pd.DataFrame(dict(rid=d.rid, prev=p.rid.astype("Int32"), link=reason, gap=gap,
                            ground=actual, change=delta, inbound=p.ArrDelay, available=p.ata,
                            prev_origin=p.Origin, prev_duration=p.sta - p["std"],
                            midnight=p.day.ne(d.day), short=gap.between(1, 19)))
    keep = out.link.eq("linked")
    require(out.loc[keep, "prev"].is_unique and out.rid.is_unique, "Branch or duplicated successor")
    require((delta[keep] == (gap - actual)[keep]).all(), "Turn identity failure")
    out["matched"] = keep & visible(p.ata, d.cut, C["lag"])
    out["link"] = out.link.astype("category")
    return out


def attach(d, links):
    links = links.copy()
    links["link"] = links.link.astype("str")
    out = d.merge(links, on="rid", how="left", validate="one_to_one")
    out["link"] = out.link.fillna("no_identifier_or_duplicate")
    out["matched"] = out.matched.eq(True)
    return out


def recovery(x):
    ans = []
    band = pd.cut(x.gap, [0, 45, 90, 180, 360, 720])
    for (b, late), v in x.groupby([band, x.inbound.ge(15)], observed=True):
        ans.append(dict(band=str(b), late=bool(late), n=len(v), recovered=int(v.DepDelay.lt(15).sum()),
                        mean_change=float(v.change.mean()), median_change=float(v.change.median())))
    return ans


def describe(d):
    a = d[d.eligible]
    x = a[a.link == "linked"]
    potential = a[a.link.isin(["linked", "long_gap"])]
    late = x[x.inbound >= 15]
    return dict(eligible=len(a), with_tail=int(a["tail"].ne("").sum()), linked=len(x),
                late_inbound=len(late), recovered=int((late.DepDelay < 15).sum()),
                reasons=a.link.value_counts().to_dict(), bands=recovery(x),
                lag={k: int(visible(x.available, x.cut, k).sum()) for k in (0, 5, 15)},
                horizon={k: int(potential.gap.le(k).sum()) for k in (240, 360, 720)},
                groups={k: dict(n=len(v), events=int(v.DepDel15.sum()),
                                late_inbound=int(v.inbound.ge(15).sum()) if k != "unlinked" else None)
                        for k, v in [("matched", x[x.matched]), ("omitted", x[~x.matched]),
                                     ("unlinked", a[a.link.ne("linked")])]})


def rotations(folder, info):
    d = read(cols=FIELDS)
    info["parent"] = str(prior("prepare")[0])
    links = pair(d)
    f = folder / "pairs.parquet"
    links.to_parquet(f, index=False)
    info["pairs"] = sha(f)
    a = attach(d, links)
    summary = describe(a)
    info.update(summary)
    print({k: v for k, v in summary.items() if k != "bands"})
    a[a.eligible].groupby(["carrier", "link", "matched"]).DepDel15.agg(["size", "sum"]).to_csv(
        folder / "coverage.csv")
    sample = a.groupby("link").head(2)
    for mask in [a.midnight.eq(True), a.inbound.gt(180), a.day.eq(32), a.short.eq(True)]:
        sample = pd.concat([sample, a[mask & a.link.eq("linked")].head(4)])
    sample.drop_duplicates("rid").to_csv(folder / "inspection.csv", index=False)


def paired(d):
    from .core import code
    folder, info = prior("rotations")
    f = folder / "pairs.parquet"
    require(info["code"]["rotations.py"] == code()["rotations.py"] and
            info["parent"] == str(prior("prepare")[0]) and sha(f) == info["pairs"],
            "Rebuild rotations")
    return attach(d, pd.read_parquet(f))
