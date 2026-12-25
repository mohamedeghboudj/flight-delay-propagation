"""Public aggregate consistency and synthetic integration."""
import json
from pathlib import Path
import unittest

import pandas as pd

from flightdelay.rotations import pair, attach
from flightdelay.models import fit, predict
from flightdelay.metrics import scores
from test_contract import fixture, toy
from test_rotations import next_leg


class Release(unittest.TestCase):
    def test_synthetic_chain_to_forecast(self):
        days = []
        for n in range(1, 11):
            day = f"2025-01-{n:02}"
            eight = toy(FlightDate=day)
            ten = next_leg(10 if n%2 else 20, FlightDate=day)
            other = toy(FlightDate=day, Tail_Number="OTHER", Flight_Number_Reporting_Airline="77")
            days += [eight, ten, other]
        rows = fixture(*days)
        d = attach(rows, pair(rows))
        x = d[d.matched]
        self.assertEqual(len(x), 10)
        for arm in ["B0","B1","B2"]:
            model = fit(x.iloc[:8],arm,"linear")
            self.assertEqual(scores(x.iloc[8:],*predict(model,x.iloc[8:],arm))["n"],2)

    def test_evidence(self):
        data = json.loads(Path("reports/evidence.json").read_text())
        report = Path("reports/study.md").read_text(encoding="utf8")
        self.assertIn(data["run"],report)
        self.assertIn(data["revision"][:7],report)
        m = data["metrics"]
        self.assertEqual(data["coverage"]["groups"]["matched"]["n"], m["B2"]["n"])
        self.assertEqual(m["B0"]["n"],m["B2"]["n"])
        self.assertAlmostEqual(m["B2"]["brier"]-m["B1"]["brier"],m["B2-B1_p"]["3"]["delta"],places=7)
        self.assertEqual(sum(data["hist"]),data["links"]["eligible"])
        self.assertEqual(sum(data["coverage"]["reasons"].values()),m["chosen"]["n"])
        self.assertEqual(data["coverage"]["recovered"],
                         sum(x["recovered"] for x in data["coverage"]["bands"] if x["late"]))
        self.assertEqual(sum(data["causes"]["attributed"].values()),10346930)
        self.assertEqual(len(data["folds"]),18)

    def test_clean_notebook(self):
        nb = json.loads(Path("notebooks/01_study.ipynb").read_text(encoding="utf8"))
        for cell in nb["cells"]:
            self.assertFalse(cell.get("outputs"))
            self.assertIsNone(cell.get("execution_count"))
            self.assertNotIn("data/BTS", "".join(cell["source"]))
