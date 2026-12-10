"""Independent planar reference diagnostics; not native gait acceptance."""
import copy
import math
import unittest
from reference import assess, synthetic, stance_point, ik2


def signed_bend(row):
    h, a, k = (row[key] for key in ('hip_xy_m', 'heel_xy_m', 'knee_xy_m'))
    dx, dy = a[0]-h[0], a[1]-h[1]
    d = math.hypot(dx, dy)
    if not math.isfinite(d) or d <= 1e-8:
        return None
    value = (dx*(k[1]-h[1])-dy*(k[0]-h[0]))/d
    return value if math.isfinite(value) else None


def positive_pole(row):
    b = signed_bend(row)
    return b is not None and b > 1e-8


def reflected(row):
    h, a, k = (row[key] for key in ('hip_xy_m', 'heel_xy_m', 'knee_xy_m'))
    dx, dy = a[0]-h[0], a[1]-h[1]
    t = ((k[0]-h[0])*dx+(k[1]-h[1])*dy)/(dx*dx+dy*dy)
    return [2*(h[0]+t*dx)-k[0], 2*(h[1]+t*dy)-k[1]]


def swing_candidate(u, step, foot):
    """Position-continuous endpoint treatment, not a velocity/force law."""
    x0 = foot*(1-math.cos(.25))
    y0 = foot*math.sin(.25)
    heel = (x0+(step-x0)*u, y0*(1-u)+.12*math.sin(math.pi*u))
    theta = -.25+.5*u
    return heel, (heel[0]+foot*math.cos(theta), heel[1]+foot*math.sin(theta))


def seam_errors(swing, step, foot):
    end = stance_point('TOE', 1, step, foot)
    start = swing(0, step, foot)
    last = swing(1, step, foot)
    nxt = [(x+step, y) for x,y in stance_point('HEEL', 0, step, foot)]
    return max(math.dist(a,b) for a,b in zip(end,start)), max(math.dist(a,b) for a,b in zip(last,nxt))


class FixedPoleHeldout(unittest.TestCase):
    def test_exact_parent_false_pass_and_independent_pole(self):
        base = synthetic()
        self.assertEqual(assess(base)['reference_result'], 'PASS_NARROW')
        self.assertTrue(all(positive_pole(r) for r in base['rows']))
        for indices in ([18], list(range(60))):
            mutant = copy.deepcopy(base)
            for i in indices:
                r = mutant['rows'][i]
                r['knee_xy_m'] = reflected(r)
            # Historical false pass is an observed baseline, not a green product gate.
            self.assertEqual(assess(mutant)['reference_result'], 'PASS_NARROW')
            self.assertEqual([i for i,r in enumerate(mutant['rows']) if not positive_pole(r)], indices)

    def test_ambiguous_pole_fails_closed(self):
        row = dict(hip_xy_m=[0.,0.], heel_xy_m=[0.,1.], knee_xy_m=[0.,.5])
        self.assertFalse(positive_pole(row))
        row['heel_xy_m'] = [0.,0.]
        self.assertFalse(positive_pole(row))
        row['heel_xy_m'] = [0.,1.]
        row['knee_xy_m'] = [float('nan'),.5]
        self.assertFalse(positive_pole(row))
        with self.assertRaisesRegex(ValueError, 'UNREACHABLE'):
            ik2((0.,.9), (0.,0.))

    def test_heldout_endpoint_matrix(self):
        for step in (.48,.65,.82):
            for foot in (.16,.2,.26):
                with self.subTest(step=step, foot=foot):
                    old = seam_errors(lambda u,s,f: stance_point('SWING',u,s,f),step,foot)
                    self.assertGreater(min(old), .039)
                    new = seam_errors(swing_candidate,step,foot)
                    self.assertLess(max(new), 1e-12)
                    for i in range(1001):
                        h,t = swing_candidate(i/1000,step,foot)
                        self.assertGreaterEqual(min(h[1],t[1]), -1e-12)
                        self.assertAlmostEqual(math.dist(h,t),foot,12)
                    print(f'DOE {step=} {foot=} old_mm={[round(v*1000,6) for v in old]} candidate_mm={[round(v*1000,9) for v in new]}')


if __name__ == '__main__':
    unittest.main()
