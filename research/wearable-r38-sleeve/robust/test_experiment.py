"""Preserve experiment contrasts even if a material conclusion changes."""
import math
import unittest
from robust import experiment
import design
import pattern


class TestExtension(unittest.TestCase):
    def test_comparison(self):
        for shape in design.SHAPES:
            cases = experiment.cases(shape)
            self.assertEqual(len(set(c["id"] for c in cases)),15)
            for m in experiment.MOTIONS:
                rows = [c for c in cases if c["variant"]==m]
                self.assertEqual({(c["method"],c["rim"]) for c in rows},
                    {("profile","fixed"),("adaptive","fixed"),("minimax","fixed"),("minimax","follow"),
                     ("minimax","corrected")})
                for c in rows:
                    self.assertEqual(experiment.surface(c,1),pattern.profile(shape,1))
                    if m!="challenge":
                        self.assertEqual(experiment.surface(c,55),design.body(c,55))
                    else:
                        self.assertAlmostEqual(experiment.surface(c,55)[6][1]-pattern.neutral(shape)[4],.008)
                    v,faces,pins = experiment.shell(c)
                    self.assertEqual((len(v),len(faces),len(pins)),(264,240,24))
                self.assertEqual(experiment.shell(rows[-3]),experiment.shell(rows[-1]))
                prior = 0.
                for f, u in enumerate(experiment.commands(rows[-1]), 1):
                    self.assertAlmostEqual(u+(u-prior)/12, design.rotation(rows[-1],f))
                    prior = u

    def test_pin_reference(self):
        v,q,pins = pattern.sleeve("full","profile")
        rot = [(-y,x,z) for x,y,z in v]
        self.assertAlmostEqual(experiment.error(rot,v,pins,math.pi/2),0.)
        self.assertGreater(experiment.error(v,v,pins,math.pi/2),.08)
        self.assertGreater(experiment.error(rot,v,pins,0.),.08)
        self.assertEqual(experiment.error(v,v,pins,0.),0.)

    def test_matched(self):
        for shape in design.SHAPES:
            plan = experiment.plan(False,True)
            rows = plan(shape)
            self.assertEqual(len({r["id"] for r in rows}),9)
            self.assertEqual({r["rim"] for r in rows},{"corrected"})
            for c in rows:
                baseline = next(x for x in experiment.cases(shape) if
                    x["variant"]==c["variant"] and x["rim"]=="corrected")
                self.assertEqual(list(experiment.commands(c)),list(experiment.commands(baseline)))
                self.assertEqual(experiment.surface(c,55),experiment.surface(baseline,55))
        with self.assertRaises(ValueError):
            experiment.plan(True,True)
