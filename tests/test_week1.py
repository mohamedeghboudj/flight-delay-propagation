"""Synthetic guards on the isolated replication path."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from flightdelay import week1
from flightdelay.models import matrix
from test_contract import fixture, toy


class WeekOne(unittest.TestCase):
    def test_months_and_reserved_rows(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            for month, days in [(1, range(1, 32)), (2, range(32, 46))]:
                d = pd.DataFrame(dict(day=days, rid=[month*10_000_000+i for i in days]))
                d.to_parquet(root / f"month{month}.parquet", index=False)
            self.assertEqual(len(week1._rows(root, [])), 45)
            d.loc[len(d)] = [46, 20_000_046]
            d.to_parquet(root / "month2.parquet", index=False)
            with self.assertRaisesRegex(ValueError, "service dates"):
                week1._rows(root, [])

    @patch("builtins.print")
    def test_isolated_orchestration(self, _print):
        with tempfile.TemporaryDirectory() as root, patch.object(week1, "inputs", return_value={}), \
                patch.object(week1, "build") as build, patch.object(week1, "diagnostics"), \
                patch.object(week1, "ledger"), patch.object(week1, "baselines"):
            week1.replicate(Path(root), {})
            self.assertEqual([c.args[2] for c in build.call_args_list], [1, 2])

    def test_outcome_mask_and_proxy(self):
        a = fixture(toy(), toy(FlightDate="2025-01-11"))
        b = a.iloc[:1].drop(columns=["atd", "ata", "DepDelay", "DepDel15", "DepDelayMinutes"])
        pd.testing.assert_frame_equal(matrix(a, "A").iloc[:1], matrix(b, "A"))
        # The negative control must actually detect a future label disguised as a feature.
        def contaminated(d):
            return matrix(d, "A").assign(proxy=d.DepDel15.shift(-1))
        with self.assertRaises(AssertionError):
            pd.testing.assert_frame_equal(contaminated(a).iloc[:1], contaminated(a.iloc[:1]))

    def test_data_drift(self):
        measured = dict(n=2, events=1, brier=.25, mae=3.)
        reference = {"valid_"+k:v for k,v in measured.items()}
        week1.compare(measured, reference)
        for change in [dict(n=1), dict(events=0), dict(brier=.26), dict(mae=float("nan"))]:
            with self.assertRaises(ValueError):
                week1.compare(measured | change, reference)

    def test_fallback_arrival_and_midnight(self):
        a = fixture(toy(CRSElapsedTime="", CRSDepTime="2400", DepTime="0000",
                        CRSArrTime="0100", ArrTime="0100"))
        self.assertEqual(a["std"].iloc[0], 10*1440 + 300)
        self.assertEqual(a.sta.iloc[0] - a["std"].iloc[0], 60)
        self.assertTrue(a.leg.iloc[0])
