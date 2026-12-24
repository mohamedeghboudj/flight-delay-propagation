"""Only identity and header checks can read the locked archive during development."""
import csv
import hashlib
import io
import re
import zipfile

import pandas as pd

from .core import C, DATA, require, sha

PREFIX = "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_"
AIR = DATA / "Others/airports.csv"
CAUSES = "CarrierDelay WeatherDelay NASDelay SecurityDelay LateAircraftDelay".split()
KEEP = ("FlightDate Reporting_Airline Flight_Number_Reporting_Airline Tail_Number "
        "OriginAirportID DestAirportID Origin Dest CRSDepTime CRSArrTime DepTime ArrTime "
        "CRSElapsedTime ActualElapsedTime Distance DepDelay DepDelayMinutes DepDel15 ArrDelay "
        "Cancelled CancellationCode Diverted FirstDepTime").split() + CAUSES


def source(month):
    require(month in [1, 2, 3], "Outside pilot")
    return DATA / "BTS" / f"{PREFIX}2025_{month}.zip"


def members(z, month):
    names = [m.filename for m in z.infolist()]
    name = PREFIX.replace("1987_present", "(1987_present)") + f"2025_{month}.csv"
    require(sorted(names) == sorted([name, "readme.html"]), "Archive schema drift")
    require(z.getinfo(name).file_size < 400_000_000 and
            z.getinfo("readme.html").file_size < 100_000, "Unexpected size")
    return name


def header(row):
    require(row == C["schema"] + [""], "Unexpected BTS header")


def check(folder, info):
    fingerprints = {"airports": sha(AIR)}
    require({"iata", "icao", "tz", "lid"} <= set(pd.read_csv(AIR, nrows=0)), "Airport schema")
    for month in range(1, 4):
        p = source(month)
        require(re.search(r"2025_(\d+)\.zip$", p.name)[1] == str(month), "Partition")
        with zipfile.ZipFile(p) as z:
            name = members(z, month)
            with z.open(name) as f:
                header(next(csv.reader([f.readline(8192).decode("utf-8-sig")])))
            doc = z.read("readme.html")
            require(b"DepDel15" in doc and b"Tail_Number" in doc, "Dictionary mismatch")
            fingerprints[str(month)] = dict(zip=sha(p), member=name, dictionary=hashlib.sha256(doc).hexdigest())
    info["inputs"] = fingerprints
    size = AIR.stat().st_size + sum(source(m).stat().st_size for m in (1, 2, 3))
    print("bytes", size, "prior difference", size - 86048321, fingerprints)


def parse(stream, month, limit=None):
    reader = csv.reader(stream, strict=True)
    names = next(reader)
    header(names)
    pos = [names.index(n) for n in KEEP]
    batch = []
    for i, row in enumerate(reader, 1):
        require(len(row) == 110 and row[-1] == "" and row != names, f"Malformed record {i}")
        require(row[5].startswith(f"2025-{month:02d}-"), f"Wrong month at {i}")
        record = [row[j] for j in pos]
        record.extend([month * 10_000_000 + i, hashlib.blake2b(
            "\x1f".join(row).encode(), digest_size=16).hexdigest()])
        batch.append(record)
        if len(batch) == 20000 or i == limit:
            yield pd.DataFrame(batch, columns=KEEP + ["rid", "digest"])
            batch = []
        if i == limit:
            break
    if batch:
        yield pd.DataFrame(batch, columns=KEEP + ["rid", "digest"])


def chunks(month, info, limit=None, *, release=None):
    if month == 3:
        from .lock import authorize
        authorize(release)
    require(month in (1, 2, 3), "Outside study")
    p = source(month)
    with zipfile.ZipFile(p) as z:
        name = members(z, month)
        with z.open(name) as f:
            digest = hashlib.sha256()

            def lines():
                for line in f:
                    digest.update(line)
                    yield line.decode("utf8")

            yield from parse(lines(), month, limit)
        info.setdefault("members", {})[month] = digest.hexdigest()
