"""Cross-check the pinned geometry, analytical oracle and an ordinary linear FE path."""
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

if __package__:
    from . import membrane as m
else:
    import membrane as m


class MembraneTests(unittest.TestCase):
    def test_upstream_geometry_and_motion(self):
        # Load the historical modules separately to isolate their import paths.
        program = """
import grid, json, math
out={}
for lane in ('regular-profile','full-adaptive'):
    c=grid.plan(lane)[0]
    xyz=grid.mesh(c)[0]
    half_edges=[tuple((a+b)/2 for a,b in zip(xyz[24*i],xyz[24*i+1])) for i in range(11)]
    poses=[grid.experiment.surface(c,f)[2:-2] for f in range(1,73)]
    out[lane]=[[[z,p[2],r-math.hypot(*p[:2])] for (z,r),p in zip(row,half_edges)] for row in poses]
print(json.dumps(out))
"""
        r39=Path(__file__).resolve().parents[2]/"wearable-r39-refinement"
        rows=json.loads(subprocess.check_output([sys.executable,"-B","-c",program],cwd=r39))
        self.assertEqual(set(rows),set(m.EASE_MM))
        for case,frames in rows.items():
            for f,stations in enumerate(frames,1):
                bounds=m.obstacle(case,f)
                for i,(z,rest,b) in enumerate(stations):
                    self.assertAlmostEqual(z,rest)
                    self.assertAlmostEqual(z,.03+i*m.H)
                    self.assertAlmostEqual(b,bounds[i],places=14)

    def test_force_balance_and_windows(self):
        for case,start,end in (("regular-profile",50,60),("full-adaptive",52,58)):
            self.assertEqual(m.audit(case)["active_frames"],list(range(start,end+1)))
            g=m.obstacle(case,55)
            # Integrate the distributed restoring force with composite Simpson.
            weights=[1]+[2+2*(i%2) for i in range(1,1000)]+[1]
            hoop=m.K*m.L/3000*math.fsum(
                w*m.exact(g,m.L*(i/1000))[0] for i,w in enumerate(weights))
            q=math.sqrt(m.K/m.T)
            top=m.T*q*g[4]/math.sinh(q*(m.L-m.A))
            for n in (1,2,3):
                result=m.solve(g,n)
                self.assertAlmostEqual(result["top_N"],top,places=13)
                self.assertAlmostEqual(result["hoop_N"],hoop,places=11)
                self.assertAlmostEqual(result["reaction_N"],hoop+top,places=11)

    def test_unilateral_control(self):
        for case,d in (("regular-profile",.002),("full-adaptive",.00085)):
            g=m.obstacle(case,55)
            for n in (1,2,3):
                held=m.solve(g,n)
                released=m.solve(g,n,contact=False)
                self.assertAlmostEqual(held["gap_m"],0,places=14)
                self.assertEqual(held["active"],[4*n])
                self.assertGreater(held["reaction_N"],0)
                self.assertEqual(released["reaction_N"],0)
                self.assertAlmostEqual(released["gap_m"],-d,places=14)
                self.assertEqual(held["u"][-1],0.)
        # Touching at the weak peak, yet without load.
        touch=m.solve(m.obstacle("regular-profile",19),3)
        self.assertAlmostEqual(touch["gap_m"],0.)
        self.assertEqual(touch["reaction_N"],0.)
        for case in m.EASE_MM:
            for f in (1,37,61,72):
                self.assertEqual(m.solve(m.obstacle(case,f),2)["reaction_N"],0.)

    def test_oracle_and_continuum_feasibility(self):
        for case in m.EASE_MM:
            for f in range(1,73):
                g=m.obstacle(case,f)
                for n in (1,2,3):
                    trial=m.solve(g,n)
                    for i,value in enumerate(trial["u"]):
                        z=m.L*(i/(10*n))
                        u,F=m.exact(g,z)
                        self.assertAlmostEqual(value,u,places=13)
                        self.assertAlmostEqual(trial["reaction_N"],F,places=12)
                    self.assertLess(trial["residual_N"],1e-12)
                    self.assertLess(trial["complementarity_J"],1e-15)
                for j in range(10):
                    for step in (0,.25,.5,.75,1):
                        z=(j+step)*m.H
                        y,_=m.exact(g,z)
                        self.assertGreaterEqual(y+1e-14,g[j]+step*(g[j+1]-g[j]))

    def test_virtual_work_and_refinement(self):
        for case in m.EASE_MM:
            g=m.obstacle(case,55)
            _,F=m.exact(g,m.A)
            h=1e-7
            for n in (1,2,3):
                energies=[]
                for delta in (-h,h):
                    b=list(g)
                    b[4]+=delta
                    energies.append(m.solve(b,n)["energy_J"])
                self.assertAlmostEqual((energies[1]-energies[0])/(2*h),F,places=10)
                self.assertAlmostEqual(m.solve(g,n)["energy_J"],.5*F*g[4],places=14)
            errors=[abs(m.solve(g,n,linear=True)["reaction_N"]/F-1.) for n in (1,2,4,8)]
            self.assertGreater(errors[0],.01)
            self.assertTrue(all(3.9<a/b<4.1 for a,b in zip(errors,errors[1:])))
            self.assertLess(abs(m.solve(g,12,linear=True)["reaction_N"]/F-1),.00008)

    def test_wrong_boundary_and_unsupported_oracle(self):
        for g in ([0.]*10+[.01], [math.nan]*11, [0.]*10):
            with self.assertRaises(ValueError):
                m.solve(g,2)
        for f in (True,0,73):
            with self.assertRaises(ValueError):
                m.obstacle("regular-profile",f)
        for n in (True,0,65):
            with self.assertRaises(ValueError):
                m.solve([0.]*11,n)
        raised=[-.001]*11
        raised[2]=raised[8]=.002
        self.assertEqual(m.solve(raised,3)["active"],[6,24])
        with self.assertRaises(ValueError):
            m.exact(raised,m.A)
