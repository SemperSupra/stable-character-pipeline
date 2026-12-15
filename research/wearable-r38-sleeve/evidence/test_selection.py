"""No leakage, no fallback on an unresolved contact, no unsupported threshold."""
import copy
import unittest
from evidence.selection import choose, evaluate
from robust.experiment import CUTS


def fixture():
    return {m:{v:dict(hoop=10+n,tracking_um=.54,gap=2.) for v in ("on","shift")}
            for n,m in enumerate(CUTS)}


class TestSelection(unittest.TestCase):
    def test_strict_controls(self):
        for key,bad in (("tracking_um",10.),("gap",.001)):
            train=fixture()
            for motion in train.values():
                motion["on"][key]=bad
            self.assertEqual(choose(train),(None,{}))
        train=fixture()
        train["adaptive"]["shift"]["hoop"]=float("nan")
        with self.assertRaises(ValueError):
            choose(train)

    def test_exclusion(self):
        a=fixture()
        rows={f"match-full-{m}-{v}-corrected":r for m,d in a.items() for v,r in d.items()}
        for m in CUTS:
            rows[f"match-full-{m}-challenge-corrected"]=copy.copy(a[m]["on"])
        self.assertEqual(evaluate(rows,"full")["regret_points"],0)
        rows["match-full-profile-challenge-corrected"]["hoop"]=80.
        out=evaluate(rows,"full")
        self.assertEqual((out["selected"],out["challenge_best"],out["regret_points"]),
                         ("profile","adaptive",69.))
        a["adaptive"]["challenge"]=a["adaptive"]["on"]
        with self.assertRaises(ValueError):
            choose(a)
