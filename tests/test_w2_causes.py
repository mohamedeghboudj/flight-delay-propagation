import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from flightdelay import w2_causes as w


def reports(*rows):
    return pd.DataFrame(rows, columns=w.CAUSES).assign(ArrDelay=30)


class CauseAudit(unittest.TestCase):
    def setUp(self):
        self.e = json.loads(Path("reports/evidence.json").read_text())

    def test_public_corruption(self):
        for item, error in [("matrix", "orientation"), ("day", "Daily"), ("cause", "Component"),
                            ("fold", "Schedule")]:
            e = json.loads(json.dumps(self.e))
            if item == "matrix":
                m = e["causes"]["linked"]
                m["true"]["false"], m["false"]["true"] = m["false"]["true"], m["true"]["false"]
            elif item == "day":
                e["daily"]["day"][0] = 2
            elif item == "cause":
                e["causes"]["counts"].pop("NASDelay")
            else:
                e["folds"].append(e["folds"][0])
            with self.assertRaisesRegex(ValueError, error):
                w.public_summary(e)

    def test_eligibility(self):
        d = pd.DataFrame(dict(rid=range(6), exact=[False]*5+[True], conflict=False, status_error=False,
                              Cancelled=[1, 0, 0, 0, 0, 0], Diverted=[0, 1, 0, 0, 0, 0],
                              ArrDelay=[30, 30, np.nan, 14, 15, 60], DepDelay=[0, 0, 0, 25, 5, 60],
                              WeatherDelay=10))
        x, summary = w.population(d)
        self.assertEqual(x.bucket.tolist(), w.BUCKETS)
        self.assertEqual(summary["excluded"], 1)
        with self.assertRaisesRegex(ValueError, "status"):
            w.population(d.assign(Cancelled=1))

    def test_missing(self):
        s, residual = w.reconcile(reports([None]*5, [10, 0, 5, 0, None], [0]*5))
        self.assertEqual((s["absent"], s["partial"], s["zeros"], s["complete"]), (1, 1, 1, 1))
        self.assertTrue(residual.iloc[:2].isna().all())

    def test_residuals(self):
        s, r = w.reconcile(reports([10, 0, 5, 0, 12], [10, 0, 5, 0, 18]))
        self.assertEqual((r.sum(), s["mismatch"]), (0, 2))
        for value in [-1, np.inf, 12.5, 31, 12]:
            with self.assertRaisesRegex(ValueError, "Unreconciled"):
                w.validate(w.reconcile(reports([10, 0, 5, 0, value]))[0])

    def test_joint_and_small(self):
        x = reports([10, 0, 5, 0, 15])
        w.validate(w.reconcile(x)[0])
        hits, both = w.joint(x[w.CAUSES])
        self.assertEqual(hits.sum().sum(), 3)
        self.assertEqual(both.iloc[0, 4], 1)
        self.assertIsNone(w.fraction(1, 0))
        self.assertTrue(w.breakdown(x.assign(carrier="ZZ", Dest="AAA", hour=0)).flight_share.isna().all())

    def test_unknown_inbound(self):
        x = pd.DataFrame(dict(link="linked", LateAircraftDelay=[0, 5, 2], inbound=[np.nan, 14, 15]))
        table, drops = w.linked_table(x)
        self.assertEqual(drops["unknown_prior"], 1)
        self.assertEqual(table.to_numpy().tolist(), [[0, 1], [0, 1]])

    def test_figures(self):
        with tempfile.TemporaryDirectory() as path:
            axes, heat = w.figures(Path(path), w.public_summary(self.e))
            self.assertEqual(len(axes[0].patches), 5)
            self.assertIn("Prior arrival", heat.get_ylabel())
            for name in ["cause_shares.png", "inbound_attribution.png"]:
                with Image.open(Path(path)/name) as pic:
                    self.assertGreater(pic.width, 600)
                    pic.verify()
