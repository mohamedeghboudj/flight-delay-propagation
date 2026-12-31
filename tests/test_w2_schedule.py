import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from flightdelay import w2_schedule as w
from flightdelay.models import matrix
from flightdelay.metrics import capacity


class ScheduleAudit(unittest.TestCase):
    def setUp(self):
        self.e = json.loads(Path("reports/evidence.json").read_text())
        self.d = pd.DataFrame(dict(rid=range(10), day=range(1, 11), DepDel15=[1]*4+[0]*6,
                                   DepDelayMinutes=[20]*4+[0]*6, carrier="ZZ", minute=30,
                                   Origin="AAA", Dest="BBB", Distance=200, CRSElapsedTime=60, cut=1))

    def test_grid(self):
        a = w.public_summary(self.e)
        self.e["folds"].reverse()
        self.assertEqual(a, w.public_summary(self.e))
        row = self.e["folds"].pop()
        with self.assertRaisesRegex(ValueError, "grid"):
            w.public_summary(self.e)
        self.e["folds"].extend([row, row])
        with self.assertRaisesRegex(ValueError, "grid"):
            w.public_summary(self.e)

    def test_group_unseen_and_future(self):
        # Four events in this cell, four out of twenty in the whole training set.
        train = pd.concat([self.d, self.d.assign(carrier="YY", rid=self.d.rid+10,
                                                 DepDel15=0, DepDelayMinutes=0)])
        groups = w.group_reference(train)
        v = self.d.iloc[:2].copy()
        v.loc[1, "carrier"] = "NEW"
        before = w.group_predict(groups, v, (.2, 3))
        np.testing.assert_allclose(before, [[24/110, .2], [0, 3]])
        v["DepDel15"] = 0
        np.testing.assert_allclose(before, w.group_predict(groups, v, (.2, 3)))
        self.assertFalse(groups.equals(w.group_reference(pd.concat([train, v]))))

    def test_masking_and_unseen(self):
        v = self.d.assign(Dest="NEW", tail="ignored", atd=999)
        masked = w.mask_stations(v)
        self.assertTrue(v.Dest.eq("NEW").all() and masked.Dest.eq("MASK").all())
        self.assertFalse(set(matrix(v, "A")) & {"tail", "atd"})
        model = w.fit(self.d, "A", "linear")
        pred = w.predict(model, v, "A")
        np.testing.assert_allclose(pred, w.predict(model, v.assign(DepDel15=0, DepDelayMinutes=0), "A"))
        self.assertFalse(w.strata(self.d, v)["route_seen"].any())

    def test_bins_and_capacity(self):
        b = list(w.bins(np.array([0, 1]), np.array([0., 1.])))
        self.assertEqual([b[0]["n"], b[-1]["n"], b[4]["risk"]], [1, 1, None])
        v = pd.concat([self.d, self.d.iloc[[0]].assign(rid=10)], ignore_index=True)
        self.assertEqual(capacity(v, np.ones(11))["0.1"], [1., .4])
        small = self.d.iloc[[5, 0]]
        self.assertAlmostEqual(w.scores(small, np.array([.2, .8]), np.zeros(2))["brier"], .04)
        self.assertIsNone(w.scores(v.iloc[:2], np.zeros(2), np.zeros(2))["ap"])

    def test_pairing_and_sign(self):
        d = self.d[w.ID].copy()
        with self.assertRaisesRegex(ValueError, "identity"):
            w.attach(d, self.d.iloc[::-1], "bad", np.zeros(10), np.zeros(10))
        w.attach(d, self.d, "good", self.d.DepDel15, np.zeros(10))
        w.attach(d, self.d, "bad", np.zeros(10), np.zeros(10))
        self.assertAlmostEqual(w.paired(d, "good", "bad", "brier")["3"]["delta"], -.4)
        self.assertEqual(w.paired(d.iloc[:2], "bad", "good", "mae")["3"]["valid"], 0)
