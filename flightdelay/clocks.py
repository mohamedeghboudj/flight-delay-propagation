"""Clock resolution. Internal UTC minutes are relative to 2025-01-01 00:00Z."""
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
import pandas as pd

from .core import C, require
from .inputs import AIR, CAUSES

EPOCH = pd.Timestamp("2025-01-01")
MIN = pd.Timedelta(minutes=1)
KEY = ["day", "carrier", "number", "oid", "did", "CRSDepTime"]


def numeric(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def hhmm(s):
    x = numeric(s)
    ok = (x >= 0) & (x <= 2400) & (x % 100 < 60) & (x % 1 == 0)
    return ((x // 100) * 60 + x % 100).where(ok)


def zones(ref):
    ref = ref[ref.iata.ne("") & ref.tz.ne("")].drop_duplicates(["iata", "tz"])
    return ref[~ref.iata.duplicated(keep=False)].set_index("iata").tz.to_dict()


def airports():
    return zones(pd.read_csv(AIR, dtype=str, keep_default_na=False))


@lru_cache(None)
def timezone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def convert(minutes, zone, localize):
    out = pd.Series(np.nan, index=minutes.index)
    for name, idx in zone.groupby(zone).groups.items():
        tz = timezone(name)
        if tz is None:
            continue
        ts = EPOCH + pd.to_timedelta(minutes.loc[idx], unit="m")
        if localize:
            utc = ts.dt.tz_localize(tz, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
            out.loc[idx] = (utc.dt.tz_localize(None) - EPOCH) / MIN
        else:
            local = ts.dt.tz_localize("UTC").dt.tz_convert(tz)
            out.loc[idx] = local.dt.hour * 60 + local.dt.minute
    return out


def normalize(raw, lookup):
    d = raw.rename(columns=dict(Reporting_Airline="carrier", Flight_Number_Reporting_Airline="number",
                                OriginAirportID="oid", DestAirportID="did")).copy()
    d["day"] = pd.to_datetime(d.FlightDate, format="%Y-%m-%d").dt.dayofyear
    for col in ["Cancelled", "Diverted", "DepDelay", "DepDelayMinutes", "DepDel15",
                "ArrDelay", "Distance", "ActualElapsedTime", "CRSElapsedTime", *CAUSES]:
        v = numeric(d[col])
        require(not (v.isna() & d[col].str.strip().ne("")).any(), "Invalid numeric " + col)
        d[col] = v
    orig, dest = d.Origin.map(lookup), d.Dest.map(lookup)
    d["zone_gap"] = orig.isna() | dest.isna()
    d["minute"] = hhmm(d.CRSDepTime)
    d["std"] = convert((d.day - 1) * 1440 + d.minute, orig, True)
    d["cut"] = d["std"] - C["horizon"]
    d["sta"] = d["std"] + d.CRSElapsedTime.where(d.CRSElapsedTime > 0)
    need = d.sta.isna() & d["std"].notna() & d.CRSElapsedTime.isna()
    if need.any():
        local = (d.day[need] - 1) * 1440 + hhmm(d.CRSArrTime[need]) % 1440
        candidates = pd.concat([convert(local + k * 1440, dest[need], True)
                                for k in (-1, 0, 1, 2)], axis=1)
        duration = candidates.sub(d["std"][need], axis=0)
        plausible = candidates.where((duration > 0) & (duration <= 1200))
        d.loc[need, "sta"] = plausible.min(axis=1).where(plausible.count(axis=1) == 1)
    d["sched_ok"] = convert(d.sta, dest, False).eq(hhmm(d.CRSArrTime) % 1440)
    d["atd"] = d["std"] + d.DepDelay
    d["ata"] = d.sta + d.ArrDelay
    d["dep_ok"] = convert(d.atd, orig, False).eq(hhmm(d.DepTime) % 1440)
    d["arr_ok"] = convert(d.ata, dest, False).eq(hhmm(d.ArrTime) % 1440)
    d["elapsed_resid"] = d.ata - d.atd - d.ActualElapsedTime
    d["return_gate"] = d.FirstDepTime.str.strip().ne("")
    d["tail"] = d.Tail_Number.str.strip().str.upper()
    good = d["tail"].str.fullmatch(r"[A-Z0-9-]{3,10}") & ~d["tail"].str.fullmatch(
        r"0+|N0+|NONE|UNK(NOWN)?|NAN|XXXXX+|MISSING|-+")
    d["tail"] = d["tail"].where(good, "")
    d["missing_label"] = d[["DepDelay", "DepDel15", "DepDelayMinutes"]].isna().any(axis=1)
    d["label_error"] = ((d.DepDel15 != (d.DepDelay >= 15).astype(int)) |
                        (d.DepDelayMinutes != d.DepDelay.clip(lower=0))) & ~d.missing_label
    d["status_error"] = (~d.Cancelled.isin([0, 1]) | ~d.Diverted.isin([0, 1]) |
                         ((d.Cancelled == 1) & (d.Diverted == 1)))
    d["departed"] = d.atd <= d.cut
    d["key_gap"] = d[KEY].eq("").any(axis=1)
    d["rid"] = d.rid.astype("int32")
    d["day"] = d.day.astype("int16")
    for c in d.select_dtypes("float64"):
        d[c] = d[c].astype("float32")
    require(len(d) == len(raw), "Airport lookup multiplied rows")
    return d


def classify(d):
    dup = d.duplicated(KEY, keep=False)
    conflict = dup & ~d.duplicated("digest", keep=False)
    if dup.any():
        conflict.loc[dup] = d[dup].groupby(KEY).digest.transform("nunique") > 1
    d["conflict"] = conflict
    d["exact"] = d.duplicated("digest")
    flags = dict(conflict=conflict, duplicate=d.exact, key_gap=d.key_gap,
                 status=d.status_error, canceled=d.Cancelled.eq(1), invalid_schedule=d["std"].isna(),
                 missing_label=d.missing_label, label_error=d.label_error,
                 bad_gate=~d.dep_ok, already_departed=d.departed)
    d["reason"] = pd.Categorical(np.select(list(flags.values()), list(flags), "eligible"))
    d["eligible"] = d.reason.eq("eligible")
    d["leg"] = (d.eligible & d.sched_ok & d.arr_ok & d.elapsed_resid.eq(0) &
                (d.ActualElapsedTime > 0) & d.Diverted.eq(0) & ~d.return_gate)
    require(d.rid.is_unique and not d[d.eligible].duplicated(KEY).any(), "Duplicate occurrence")
    return d
