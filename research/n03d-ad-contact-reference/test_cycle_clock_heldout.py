"""Synthetic periodic half-open clock and four-seam C1 diagnostic only."""
import math
import unittest
from reference import assess, synthetic, stance_point, ik2


def hermite(u, a, b, da, db):
    return (2*u**3-3*u*u+1)*a+(u**3-2*u*u+u)*da+(-2*u**3+3*u*u)*b+(u**3-u*u)*db


def pose(state, u, step, foot, counts, hz=60):
    """Half-open intervals; quadratic stance roll stops at FLAT seams."""
    h, f, t, s = (n/hz for n in counts)
    if state == 'HEEL':
        return stance_point(state, 2*u-u*u, step, foot)
    if state == 'TOE':
        return stance_point(state, u*u, step, foot)
    if state == 'FLAT':
        return stance_point(state, u, step, foot)
    omega = .5/t
    x = hermite(u, foot*(1-math.cos(.25)), step, s*foot*math.sin(.25)*omega, 0.)
    y = hermite(u, foot*math.sin(.25), 0., s*foot*math.cos(.25)*omega, 0.) + .12*16*u*u*(1-u)**2
    theta = hermite(u, -.25, .25, -s*omega, -s*.5/h)
    return (x,y), (x+foot*math.cos(theta),y+foot*math.sin(theta))


def sample(i, counts, step, foot):
    cycle, frame = divmod(i, sum(counts))
    for state, n in zip(('HEEL','FLAT','TOE','SWING'), counts):
        if frame < n:
            return state, tuple((x+cycle*step,y) for x,y in pose(state,frame/n,step,foot,counts))
        frame -= n
    raise AssertionError('unreachable')


def seam_metrics(fun, counts, step, foot, dt=1e-7):
    states=('HEEL','FLAT','TOE','SWING')
    gap=jump=0.
    for i, a in enumerate(states):
        b=states[(i+1)%4]
        offset=step if i==3 else 0.
        p0=fun(a,1-dt/(counts[i]/60),step,foot,counts)
        p1=fun(a,1,step,foot,counts)
        q0=fun(b,0,step,foot,counts)
        q1=fun(b,dt/(counts[(i+1)%4]/60),step,foot,counts)
        for p,r,q,z in zip(p0,p1,q0,q1):
            gap=max(gap,math.dist(r,(q[0]+offset,q[1])))
            jump=max(jump,math.dist(tuple((v-w)/dt for v,w in zip(r,p)),tuple((v-w)/dt for v,w in zip(z,q))))
    return gap,jump


class CycleClockHeldout(unittest.TestCase):
    def test_exact_module_and_nominal_candidate(self):
        doc=synthetic()
        self.assertEqual(assess(doc)['reference_result'],'PASS_NARROW')
        counts=(12,12,12,24)
        # Original inclusive phase grids duplicate phase endpoints at distinct timestamps.
        self.assertEqual(doc['rows'][11]['heel_xy_m'],doc['rows'][12]['heel_xy_m'])
        self.assertEqual(doc['rows'][11]['toe_xy_m'],doc['rows'][12]['toe_xy_m'])
        self.assertAlmostEqual(doc['rows'][12]['time_s']-doc['rows'][11]['time_s'],1/60)
        for i,r in enumerate(doc['rows']):
            state,(heel,toe)=sample(i,counts,.65,.2)
            self.assertEqual(state,r['state'])
            r['heel_xy_m'],r['toe_xy_m']=list(heel),list(toe)
            r['knee_xy_m']=list(ik2(tuple(r['hip_xy_m']),heel))
        result=assess(doc)
        self.assertEqual(result['reference_result'],'PASS_NARROW',result)
        self.assertFalse(result['mvp_accepted'])
        print('nominal full assessor',result)

    def test_four_seams_and_cycle_clock(self):
        for counts in ((12,12,12,24),(9,15,12,24),(15,9,15,21)):
            for step in (.48,.65,.82):
                for foot in (.16,.2,.26):
                    with self.subTest(counts=counts,step=step,foot=foot):
                        gap,jump=seam_metrics(pose,counts,step,foot)
                        self.assertLess(gap,1e-12)
                        self.assertLess(jump,1e-4)
                        for i in range(-60,121):
                            state,(h,t)=sample(i,counts,step,foot)
                            nstate,(nh,nt)=sample(i+60,counts,step,foot)
                            self.assertEqual(state,nstate)
                            self.assertLess(math.dist(nh,(h[0]+step,h[1])),1e-12)
                            self.assertLess(math.dist(nt,(t[0]+step,t[1])),1e-12)
                            self.assertGreaterEqual(min(h[1],t[1]),-1e-12)
                            self.assertAlmostEqual(math.dist(h,t),foot,12)
                        print(f'cycle {counts=} {step=} {foot=} {gap=:.9g} {jump=:.9g}')

    def test_wrong_phase_rate_negative(self):
        def mutant(state,u,step,foot,counts):
            if state in ('HEEL','TOE'):
                return stance_point(state,u,step,foot)
            return pose(state,u,step,foot,counts)
        gap,jump=seam_metrics(mutant,(12,12,12,24),.65,.2)
        self.assertLess(gap,1e-12)
        self.assertGreater(jump,.1)
        print('wrong phase rate jump',jump)


if __name__ == '__main__':
    unittest.main()
