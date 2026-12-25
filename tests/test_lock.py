import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flightdelay.lock import authorize, claim, validate
from flightdelay.inputs import check, chunks
from flightdelay.core import prior, save
from flightdelay.calibration import group_predict, group_reference
from test_contract import fixture, toy


class Lock(unittest.TestCase):
    def test_single_use(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"opened"
            claim(path)
            with self.assertRaises(FileExistsError):
                claim(path)
        with self.assertRaises(PermissionError):
            authorize(object())
        with self.assertRaises(PermissionError):
            next(chunks(3, {}, release=True))

    def test_config(self):
        record = dict(config="monthly",code={},revision="abc")
        validate(record,"monthly",{},"abc")
        for args in [("other",{},"abc"), ("monthly",{"leak":1},"abc"), ("monthly",{},"other")]:
            with self.assertRaises(ValueError):
                validate(record,*args)

    def test_missing(self):
        with tempfile.TemporaryDirectory() as root, patch("flightdelay.inputs.AIR",Path(root)/"absent"):
            with self.assertRaises(FileNotFoundError):
                check(None,{})

    def test_group(self):
        t = fixture(toy())
        v = t.assign(carrier="NEW")
        p,m = group_predict(group_reference(t),v,(.3,1))
        self.assertAlmostEqual(float(p[0]),.3)
        self.assertEqual(float(m[0]),1)

    def test_cache(self):
        with tempfile.TemporaryDirectory() as root, patch("flightdelay.core.ROOT",Path(root)):
            folder = Path(root)
            save(folder/"run.json",dict(status="complete",config="wrong"))
            save(folder/"fake.json",dict(run=str(folder),digest="bad"))
            with self.assertRaises(ValueError):
                prior("fake")
