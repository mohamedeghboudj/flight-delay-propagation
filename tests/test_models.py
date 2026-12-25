import unittest

import numpy as np
import pandas as pd

from flightdelay.metrics import scores, interval
from flightdelay.models import fit, matrix, predict, preprocess, split
from test_contract import fixture, toy


class Models(unittest.TestCase):
    def setUp(self):
        d = fixture(toy())
        self.d = pd.concat([d]*60,ignore_index=True)
        self.d["rid"] = range(60)
        self.d["day"] = np.repeat([1,2,3],20)
        self.d["cut"] = self.d.day*1440
        self.d["atd"] = self.d.cut+60
        self.d["DepDel15"] = self.d.rid % 3 == 0
        self.d["DepDelayMinutes"] = self.d.DepDel15 * 20
        self.d.loc[40:,"Origin"] = "NEW"

    def test_future(self):
        t,v = split(self.d,3,3)
        x = matrix(t,"A")
        changed = self.d.sample(frac=1, random_state=5).assign(DepDel15=1, DepDelayMinutes=500,
                                                         atd=None, inbound=888, matched=False)
        pd.testing.assert_frame_equal(matrix(changed,"A").sort_index().loc[x.index],x)
        with self.assertRaises(ValueError):
            preprocess(x.assign(proxy=t.DepDel15),"A",False)
        with self.assertRaises(ValueError):
            matrix(v.assign(matched=True,available=v.cut-4),"B2")
        model = fit(t,"A","linear")
        self.assertNotIn("NEW",model[0].named_transformers_["categorical"].categories_[1])
        a,b = predict(model,v,"A")
        p,m = predict(fit(t,"A","linear"),changed.sort_index().loc[v.index],"A")
        np.testing.assert_allclose(a,p,atol=1e-8)
        np.testing.assert_allclose(b,m,atol=1e-8)
        self.assertTrue((b>=0).all() and ((a>=0)&(a<=1)).all())

    def test_embargo(self):
        self.d.loc[0,"atd"] = 3*1440-15
        t,v = split(self.d,3,3)
        self.assertNotIn(0,t.index)
        self.assertTrue((t.atd+15<v.cut.min()).all())

    def test_metrics(self):
        x = self.d.iloc[:2]
        r = scores(x,np.array([.5,.5]),np.array([0.,0.]))
        self.assertEqual((r["brier"],r["mae"]),(.25,10))
        self.assertIsNone(scores(x.iloc[:1],np.ones(1),np.ones(1))["ap"])
        self.assertEqual(scores(x.iloc[:0],[],[])["n"],0)
        self.assertEqual(interval([1],[2])["valid"],0)
        with self.assertRaises(ValueError):
            scores(x,np.ones(2)*1.1,np.ones(2))
