import unittest

from test_contract import fixture, toy
from flightdelay.rotations import attach, pair


def next_leg(delay=10, **kw):
    opts = dict(Origin="BBB", Dest="AAA", OriginAirportID=2, DestAirportID=1,
                CRSDepTime="1010", CRSArrTime="1110", DepTime=str(1010+delay),
                ArrTime=str(1110+delay), DepDelay=delay, DepDelayMinutes=delay,
                ArrDelay=delay, DepDel15=int(delay>=15))
    return toy(**(opts | kw))


class Links(unittest.TestCase):
    def test_turn(self):
        for inbound, outbound, delta in [(40, 10, 30), (20, 35, -15)]:
            d = fixture(toy(ArrDelay=inbound, ArrTime=str(900+inbound), ActualElapsedTime=60+inbound),
                        next_leg(outbound))
            p = attach(d, pair(d)).iloc[1]
            self.assertEqual(p.link, "linked")
            self.assertEqual(p.change, delta)
            self.assertEqual(p.ground, 70-delta)
            self.assertFalse(p.matched)

    def test_breaks(self):
        for kw in [dict(Tail_Number=""), dict(Tail_Number="SYN2"), dict(Cancelled=1),
                   dict(Reporting_Airline="XX"), dict(Diverted=1), dict(FirstDepTime="0700"),
                   dict(DestAirportID="7"), dict(ArrTime="1030", ActualElapsedTime=150, ArrDelay=90)]:
            d = fixture(toy(**kw), next_leg())
            self.assertFalse(pair(d).link.eq("linked").any())
        for row in [toy(Cancelled=1, DepTime="", CRSDepTime="0940"),
                    toy(Flight_Number_Reporting_Airline="99")]:
            d = fixture(toy(), row, next_leg())
            self.assertFalse(pair(d).link.eq("linked").any())

    def test_boundary(self):
        d = fixture(toy(CRSDepTime=2230, DepTime=2230, CRSArrTime=2330, ArrTime=2330),
                    next_leg(0, CRSDepTime="0100", DepTime="0100", CRSArrTime="0200", ArrTime="0200",
                             FlightDate="2025-01-11"))
        d["day"] += 21
        x = pair(d.sample(frac=1, random_state=2))
        self.assertEqual(list(x.link), ["first", "linked"])
        self.assertTrue(x.matched.iloc[1])
