import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from flightdelay import w2_rotations as w
from flightdelay.models import matrix
from flightdelay.rotations import pair, attach


def ledger(gap=70, inbound=40, departure=10, **change):
    rows = [dict(rid=1, day=31, carrier="ZZ", tail="ONE", oid=1, did=2,
                 Origin="AA", Dest="BB", std=400, sta=460, atd=400, ata=460+inbound,
                 DepDelay=0, ArrDelay=inbound, leg=True, exact=False, Cancelled=0, cut=340)]
    rows.append(dict(rows[0], rid=2, day=32, oid=2, did=3, Origin="BB", Dest="CC",
                     std=460+gap, sta=520+gap, atd=460+gap+departure, ata=520+gap+departure,
                     DepDelay=departure, DepDel15=int(departure >= 15), ArrDelay=departure,
                     cut=400+gap))
    rows[1].update(change)
    d = pd.DataFrame(rows)
    return attach(d, pair(d))


class RotationAudit(unittest.TestCase):
    def test_public(self):
        e = json.loads(Path("reports/evidence.json").read_text())
        w.public_summary(e)
        g = e["links"]["groups"]
        g["matched"], g["omitted"] = g["omitted"], g["matched"]
        with self.assertRaisesRegex(ValueError, "Visibility"):
            w.public_summary(e)

    def test_turns(self):
        for gap in [0, 1, 19, 20, 360, 361]:
            d = ledger(gap, 0, 0)
            expected = "schedule_overlap" if not gap else "long_gap" if gap > 360 else "linked"
            self.assertEqual(d.link.iloc[1], expected)
            self.assertEqual(d.short.iloc[1], 0 < gap < 20)
            if gap:
                w.check_neighbors(d, d.iloc[[1]])
        d = ledger()
        self.assertEqual((d.change.iloc[1], d.ground.iloc[1]), (30, 40))
        self.assertTrue(d.midnight.iloc[1])
        self.assertEqual(ledger(70, 20, 35).change.iloc[1], -15)

    def test_breaks(self):
        for changes, reason in [({"oid": 9}, "airport"), ({"atd": 400}, "tie"),
                                ({"atd": 499}, "overlap"), ({"carrier": "Z"}, "carrier"),
                                ({"Cancelled": 1}, "cancellation"), ({"tail": "TWO"}, "first")]:
            r = ledger(**changes).iloc[1]
            self.assertEqual(r.link, reason)
            self.assertFalse(r.matched)
        d = ledger()
        x = d.iloc[[1]]
        for damaged in [x.assign(change=9), x.assign(prev=2), pd.concat([x, x])]:
            with self.assertRaises(ValueError):
                w.check_neighbors(d, damaged)
        middle = d.iloc[[0]].assign(rid=3, std=510, atd=np.nan, Cancelled=1, ata=np.nan)
        all_rows = pd.concat([d, middle], ignore_index=True)
        self.assertEqual(pair(all_rows).set_index("rid").loc[2, "link"], "cancellation")
        with self.assertRaisesRegex(ValueError, "Skipped"):
            w.check_neighbors(all_rows, x)

    def test_lag(self):
        for delay in (5, 6):
            row = ledger(70, delay, 0).iloc[[1]]
            self.assertEqual(row.matched.iloc[0], delay == 5)
            w.sensitivity(row)
            if delay == 6:
                for arm in w.ARMS_B:
                    with self.assertRaisesRegex(ValueError, "Future arrival"):
                        matrix(row, arm)

    def test_recovery(self):
        g = pd.concat([ledger(45, 15, 14).iloc[[1]], ledger(46, 15, 15).iloc[[1]]], ignore_index=True)
        table = w.recovery_table(g)
        late = table[table.late].set_index("band")
        self.assertEqual(late.loc["(0, 45]", "below"], 1)
        self.assertEqual(late.loc["(45, 90]", "below"], 0)
        self.assertTrue(pd.isna(late.loc["(90, 180]", "fraction"]))
        self.assertEqual(late.loc["all", "valid3"], 0)

    def test_pairs(self):
        d = ledger().assign(DepDelayMinutes=0, DepDel15=0)
        for bad in [d.iloc[::-1], d.assign(DepDel15=1), d.assign(rid=1)]:
            with self.assertRaises(ValueError):
                w.check_predictions(d, bad)
        self.assertEqual(w.interval(np.arange(9), np.zeros(9))["ci"], [0, 0])
