"""Synthetic C1 seam diagnostic, not native motion or force qualification."""
import math
import unittest
from reference import stance_point
from test_fixed_pole_heldout import swing_candidate


def hermite(u, a, b, da, db):
    return (2*u**3-3*u*u+1)*a+(u**3-2*u*u+u)*da+(-2*u**3+3*u*u)*b+(u**3-u*u)*db


def c1_swing(u, step, foot, toe_time, swing_time, heel_time):
    """Match one-sided stance endpoint velocities in seconds, not phase units."""
    omega = .25/toe_time
    x0, y0 = foot*(1-math.cos(.25)), foot*math.sin(.25)
    x = hermite(u, x0, step, swing_time*foot*math.sin(.25)*omega, 0.)
    y = hermite(u, y0, 0., swing_time*foot*math.cos(.25)*omega, 0.) + .12*16*u*u*(1-u)**2
    theta = hermite(u, -.25, .25, -swing_time*omega, -swing_time*.25/heel_time)
    return (x,y), (x+foot*math.cos(theta), y+foot*math.sin(theta))


def velocity_jump(swing, step, foot, durations, dt):
    t, s, h = durations
    toe = lambda u: stance_point('TOE',u,step,foot)
    heel = lambda u: stance_point('HEEL',u,step,foot)
    def diff(a,b):
        return [((q[0]-p[0])/dt,(q[1]-p[1])/dt) for p,q in zip(a,b)]
    left = diff(toe(1-dt/t),toe(1))
    right = diff(swing(0),swing(dt/s))
    end = diff(swing(1-dt/s),swing(1))
    nxt = diff(heel(0),heel(dt/h))
    return max(math.dist(a,b) for a,b in zip(left+end,right+nxt))


class ContactVelocityHeldout(unittest.TestCase):
    def test_derivative_and_nonpenetration(self):
        # Original reference sample spans: 11, 23, 11 intervals at 60 Hz.
        # Two additional asymmetric duration combinations are synthetic holdouts.
        for durations in ((11/60,23/60,11/60),(.14,.46,.22),(.24,.31,.16)):
            for step in (.48,.65,.82):
                for foot in (.16,.2,.26):
                    with self.subTest(durations=durations, step=step, foot=foot):
                        old = lambda u: swing_candidate(u,step,foot)
                        new = lambda u: c1_swing(u,step,foot,*durations)
                        before = velocity_jump(old,step,foot,durations,1e-7)
                        after = velocity_jump(new,step,foot,durations,1e-7)
                        self.assertGreater(before,.5)
                        self.assertLess(after,1e-4)
                        for i in range(1001):
                            h,t = new(i/1000)
                            self.assertGreaterEqual(min(h[1],t[1]),-1e-12)
                            self.assertAlmostEqual(math.dist(h,t),foot,12)
                        print(f'C1 {durations=} {step=} {foot=} before={before:.9f} after={after:.9f}')

    def test_clock_unit_negative(self):
        d=(11/60,23/60,11/60)
        # Using equal phase lengths instead of seconds breaks C1.
        mutant=lambda u: c1_swing(u,.65,.2,1.,1.,1.)
        self.assertGreater(velocity_jump(mutant,.65,.2,d,1e-7),.1)


if __name__ == '__main__':
    unittest.main()
