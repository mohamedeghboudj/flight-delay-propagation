import csv
import io
import unittest

import numpy as np
import pandas as pd

from flightdelay.clocks import classify, convert, hhmm, normalize, zones
from flightdelay.core import C
from flightdelay.inputs import chunks, parse

Z = {"AAA": "America/New_York", "BBB": "America/New_York"}


def toy(**kw):
    row = dict(FlightDate="2025-01-10", Reporting_Airline="ZZ", Tail_Number="SYN1",
               Flight_Number_Reporting_Airline="01", OriginAirportID="1", DestAirportID="2",
               Origin="AAA", Dest="BBB", CRSDepTime="0800", CRSArrTime="0900",
               DepTime="0800", ArrTime="0900", CRSElapsedTime="60", ActualElapsedTime="60",
               Distance="300", DepDelay="0", DepDelayMinutes="0", DepDel15="0", ArrDelay="0",
               Cancelled="0", Diverted="0")
    row.update(kw)
    return [str(row.get(c, "")) for c in C["schema"]] + [""]


def stream(*rows):
    f = io.StringIO()
    csv.writer(f).writerows([C["schema"] + [""], *rows])
    f.seek(0)
    return f


def fixture(*rows):
    return classify(normalize(next(parse(stream(*rows), 1)), Z))


class Contract(unittest.TestCase):
    def test_parser(self):
        for bad in [toy()[:-1], toy()[:-1] + ["x"], C["schema"] + [""], toy(FlightDate="2025-02-01")]:
            with self.assertRaises(ValueError):
                next(parse(stream(bad), 1))
        with self.assertRaises(ValueError):
            next(parse(io.StringIO("bad,header\n"), 1))
        with self.assertRaises(PermissionError):
            next(chunks(3, {}))

    def test_calendar(self):
        np.testing.assert_allclose(hhmm(pd.Series(["0001", "2400", "0000", "1960", "9.0", "2555"])),
                                   [1, 1440, 0, np.nan, 9, np.nan])
        times = pd.Series([67 * 1440 + 150, 305 * 1440 + 90, 0, 0])
        result = convert(times, pd.Series(["America/New_York"] * 3 + ["America/Los_Angeles"]), True)
        np.testing.assert_allclose(result, [np.nan, np.nan, 300, 480])

    def test_targets(self):
        for delay, clock in [(-5, "0755"), (0, "0800"), (14, "0814"), (15, "0815"),
                             (60, "0900"), (1500, "0900"), (-60, "0700")]:
            d = fixture(toy(DepTime=clock, DepDelay=delay, DepDelayMinutes=max(0, delay),
                            DepDel15=int(delay >= 15)))
            self.assertEqual(bool(d.eligible.iloc[0]), delay > -60)
        for row in [toy(Cancelled=1), toy(DepDelay=""), toy(DepDel15=1), toy(DepTime="1130")]:
            self.assertFalse(fixture(row).eligible.iloc[0])
        self.assertTrue(fixture(toy(Diverted=1)).eligible.iloc[0])
        self.assertTrue(fixture(toy(CRSDepTime=2330, DepTime=2330, CRSArrTime="0030", ArrTime="0030")).leg.iloc[0])

    def test_identity(self):
        self.assertEqual(fixture(toy(), toy()).eligible.sum(), 1)
        self.assertEqual(fixture(toy(), toy(Tail_Number="OTHER")).eligible.sum(), 0)
        ref = pd.DataFrame({"iata": ["AAA"] * 2, "tz": ["UTC", "Europe/Paris"]})
        self.assertEqual(zones(ref), {})
        self.assertTrue(fixture(toy(Origin="QQQ")).zone_gap.iloc[0])
