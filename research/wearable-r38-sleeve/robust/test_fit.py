"""Audit R38's post hoc static fit by independent clock and subset checks."""
from fractions import Fraction as Q
import itertools
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design
import pattern
from robust import fit


class RobustTests(unittest.TestCase):
    def test_exact_bound(self):
        for shape, expected in zip(pattern.SHAPES, [Q(1), Q(1), Q(83,100)]):
            d = fit.envelope(shape)
            e, g, _ = fit.solve(d)
            self.assertEqual(g, expected)
            self.assertEqual(sum(e),66)
            self.assertTrue(all(4 <= x <= 9 for x in e))
            # Independent upper bound using every nonempty station subset.
            limit = min((66-4*(11-k)-sum(group))/k for k in range(1,12)
                        for group in itertools.combinations(d,k))
            self.assertEqual(min(limit,9-max(d)), min(x-y for x,y in zip(e,d)))
            self.assertTrue(fit.feasible(d,g))
            self.assertFalse(fit.feasible(d,g+Q(1,1000)))
            self.assertFalse(fit.feasible(d,g+Q(1,10**12)))

    def test_static_mesh_against_all_frames(self):
        for shape in pattern.SHAPES:
            selected = fit.ease(shape)
            self.assertAlmostEqual(math.fsum(selected),.066)
            v, f, pins = fit.sleeve(shape)
            self.assertEqual((f,pins),pattern.sleeve(shape,"profile")[1:])
            self.assertEqual(len(v),264)
            apo = [math.hypot((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b in zip(v[::24],v[1::24])]
            for z, row, r, e in zip(pattern.HEIGHTS, v[::24], apo, selected):
                self.assertEqual(z,row[2])
                self.assertAlmostEqual(r,dict(pattern.profile(shape,1))[z]+e)
            known, unseen = [], []
            for frame in range(1,73):
                for variant in ("on","shift","challenge"):
                    if variant == "challenge":
                        body = fit.challenge(shape,frame)
                    else:
                        body = design.body(dict(shape=shape,variant=variant),frame)
                    if variant == "shift":
                        self.assertEqual(body,fit.challenge(shape,frame,2))
                    values = unseen if variant=="challenge" else known
                    values.append(min(r-s for r,(_,s) in zip(apo,body[2:-2]))*1000)
            report = fit.audit(shape)
            self.assertAlmostEqual(min(known),report["best_gap_mm"],places=10)
            self.assertAlmostEqual(min(unseen),report["station4_gap_mm"],places=10)
            self.assertLess(min(unseen),0.)
            self.assertGreater(min(known),0.)

    def test_unknown_peak(self):
        cases = [([8]*11,Q(-2)), ([4]+[8]*9+[4], Q(-14,9))]
        for loads, target in cases:
            e,g,_ = fit.solve(loads)
            self.assertEqual(g,target)
            self.assertEqual(sum(e),66)
            self.assertFalse(fit.feasible(loads,0))
        self.assertEqual(fit.solve([8]*11)[0],[6]*11)
        self.assertEqual(fit.solve([0]*11)[1],6)
        self.assertEqual(fit.solve([10]+[0]*10)[1],-1)

    def test_invalid_inputs(self):
        for d in ([1]*10,[1]*12,[-1]*11,[True]*11,[float("nan")]*11,[float("inf")]*11):
            with self.assertRaises(ValueError):
                fit.solve(d)
        for i in (-1,11,True,4.0):
            with self.assertRaises(ValueError):
                fit.challenge("full",55,i)
        with self.assertRaises(ValueError):
            fit.ease("unknown")
        with self.assertRaises(ValueError):
            fit.challenge("regular",73)


if __name__ == "__main__":
    unittest.main()
