"""Source-only phase target checks; no GLB, skin, contact or human acceptance."""
import math
import unittest
import gait_v2 as g


class PhaseBoundaryTests(unittest.TestCase):
    def test_pitch_wrap_is_continuous(self):
        eps = 1e-6
        for cycle in (1, 2, 3):
            before, after = g.leg_target(cycle-eps), g.leg_target(cycle)
            self.assertEqual((before[3], after[3]), ('swing', 'stance'))
            self.assertAlmostEqual(before[2], after[2], delta=1e-7)

    def test_toe_off_and_stance_target_preserved(self):
        eps = 1e-6
        before, after = g.leg_target(g.D-eps), g.leg_target(g.D)
        self.assertEqual((before[3], after[3]), ('stance', 'swing'))
        for a,b in zip(before[:3],after[:3]):
            self.assertAlmostEqual(a,b,delta=1e-5)
        self.assertAlmostEqual(g.leg_target(0)[2], .055)
        self.assertAlmostEqual(g.leg_target(g.D)[2], -.20)
        self.assertTrue(all(math.isfinite(x) for x in g.leg_target(.9)[:3]))

    def test_wrap_forward_position_and_velocity(self):
        e=1e-6
        l,c,r = (g.leg_target(x)[0] for x in (1-e,1,1+e))
        self.assertAlmostEqual((c-l)/e/g.T,-g.SPEED,delta=1e-4)
        self.assertAlmostEqual((r-c)/e/g.T,-g.SPEED,delta=1e-4)

if __name__ == '__main__':
    unittest.main()
