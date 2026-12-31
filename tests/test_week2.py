import json
import tempfile
import unittest
from pathlib import Path

from flightdelay.core import sha
from tools.week2 import verify_run


class IntegrationGuard(unittest.TestCase):
    def test_commit_parent_and_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            data = folder / "sample.txt"
            data.write_text("fixture")
            parent = (folder, {"inputs": {"1": "abc"}})
            r = dict(commit="x", code={"module": "y"}, inputs=parent[1]["inputs"],
                     parent=folder.name, files={data.name: sha(data)})
            verify_run(folder, r, "x", r["code"], parent)
            for key, bad in [("commit", "z"), ("code", {}), ("inputs", {}), ("parent", "older")]:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Mixed"):
                    verify_run(folder, dict(r, **{key: bad}), "x", r["code"], parent)
            data.write_text("changed")
            with self.assertRaisesRegex(ValueError, "Changed"):
                verify_run(folder, r, "x", r["code"], parent)


class WeekTwoEvidence(unittest.TestCase):
    def test_reference_and_report(self):
        d = json.loads(Path("reports/week2.json").read_text(encoding="utf8"))
        self.assertEqual(d["reference_sha256"], sha(Path("reports/evidence.json")))
        self.assertEqual(len(set(d["runs"].values())), 7)
        s = Path("reports/week2.md").read_text(encoding="utf8")
        self.assertIn(d["revision"][:7], s)
        self.assertIn(d["runs"]["week1"], s)
        for name in ("schedule", "rotations"):
            key = "folds" if name == "schedule" else "scores"
            rows = d[name][key]
            self.assertEqual(len(rows), 15 if name == "schedule" else 9)
            for row in rows:
                value = row["valid_brier"] if name == "schedule" else row["brier"]
                self.assertIn(f"{value:.6f}", s)
        c = d["causes"]
        self.assertEqual(c["balance"]["mismatch"], 0)
        self.assertEqual(sum(r["n"] for r in c["population"]), 784280)
        self.assertEqual(sum(c["row_totals"]), 94601)
        for i, r in enumerate(c["components"]):
            self.assertEqual(c["cooccurrence"][i][i], r["flights"])
        for entry in d["schedule"]["tree_slices"]:
            self.assertGreaterEqual(entry["n"], 200)
