"""Centred differences, independent shear energy, tie reactions and adverse nets."""
import copy
import json
import math
import unittest
if __package__:
    from . import seam
else:
    import seam


def prescribed_energy(net):
    # At zero slide, a cell centre offset q from the panel centre line
    # experiences simple shear from its change of pitch between rings.
    # Integrate the exact Green strain density over whole trapezoids.
    xy = net["net_panel_xy"]
    terms = []
    for a,b,c,d in net["panel_quads"]:
        rise = xy[d][1]-xy[a][1]
        lower = xy[b][0]-xy[a][0]
        upper = xy[c][0]-xy[d][0]
        midshift = ((xy[c][0]+xy[d][0])-(xy[a][0]+xy[b][0]))/2
        gamma = midshift/rise
        terms.append((lower+upper)*rise/2*(gamma**2/2+gamma**4/4))
    return math.fsum(terms)


class SeamChecks(unittest.TestCase):
    def setUp(self):
        self.net = seam.pattern.flatten("regular","adaptive",8)
        self.model = seam.setup(self.net)

    def test_direct_energy(self):
        for shape in seam.pattern.SHAPES:
            for n in (4,8,12,24):
                net = seam.pattern.flatten(shape,"adaptive",n)
                m = seam.setup(net)
                e = seam.evaluate(m,[0.]*len(m[0]))[0]
                self.assertAlmostEqual(e,prescribed_energy(net),delta=1e-17)

    def test_gradient_and_tangent(self):
        # Directional differentiation at a nonsymmetric deformed state.
        u = [math.sin(i)*.0001 for i in range(len(self.model[0]))]
        direction = [math.cos(i*.51) for i in range(len(u))]
        h = 2.e-8
        _,g,H = seam.evaluate(self.model,u)
        def shifted(sign):
            return seam.evaluate(self.model,[x+sign*h*y for x,y in zip(u,direction)])
        hi,g1,_ = shifted(1)
        lo,g2,_ = shifted(-1)
        self.assertAlmostEqual((hi-lo)/(2*h),seam.dot(g,direction),delta=2e-11)
        for i,row in enumerate(H):
            self.assertAlmostEqual((g1[i]-g2[i])/(2*h),seam.dot(row,direction),delta=3e-9)
            self.assertLess(max(abs(v-H[j][i]) for j,v in enumerate(row)),1e-12)

    def test_stitch_and_cut(self):
        locked = seam.solve(self.model,True)
        cut = seam.solve(self.model,False)
        u = locked["displacement_m"]
        _,g,_ = seam.evaluate(self.model,u)
        self.assertEqual(locked["max_tangential_gap_m"],0.)
        self.assertGreater(locked["peak_tie_N"],.0006)
        self.assertLess(cut["peak_tie_N"],1e-11)
        self.assertGreater(cut["max_tangential_gap_m"],.0006)
        self.assertLess(cut["panel_energy_J"],locked["panel_energy_J"])
        # Off-axis loads on one side must be balanced by the next panel.
        for r,l in self.model[3]:
            if r not in self.model[2]:
                self.assertAlmostEqual(g[r],-g[l],delta=1e-11)
        # Double the material scale. Displacement stays unchanged on this
        # unloaded fixture. The normalized seam reaction must double.
        stiff = seam.solve(self.model,True,mu=2.)
        self.assertAlmostEqual(stiff["peak_tie_N"],2*locked["peak_tie_N"],delta=1e-10)
        self.assertLess(math.dist(stiff["displacement_m"],u),1e-10)

    def test_rigid_symmetry(self):
        xyz,t,p,e,c = self.model
        m = ([(-y,x,z+.2) for x,y,z in xyz],[(-y,x,z) for x,y,z in t],p,e,c)
        a,b = [seam.solve(x,True) for x in (self.model,m)]
        self.assertAlmostEqual(a["panel_energy_J"],b["panel_energy_J"],delta=1e-16)
        self.assertAlmostEqual(a["peak_tie_N"],b["peak_tie_N"],delta=1e-11)

    def test_invalid_inputs(self):
        # Both swapped rows have equal partner counts. Wrong provenance must fail.
        for field in ("sew_right_to_next_left","panel_to_mesh","net_panel_xy","panel_quads"):
            bad = copy.deepcopy(self.net)
            bad[field][0],bad[field][1] = bad[field][1],bad[field][0]
            with self.assertRaises(ValueError):
                seam.setup(bad)
        with self.assertRaises(ValueError):
            seam.element(((0.,0.),(0.,1.),(1.,0.)))
        with self.assertRaises(ValueError):
            seam.newton([[0.]],[0.])
        for bad in (0.,-1.,math.nan):
            with self.assertRaises(ValueError):
                seam.solve(self.model,True,bad)
        # A JSON roundtrip through the R38 export is still accepted.
        self.assertEqual(seam.setup(json.loads(json.dumps(self.net))),self.model)

    def test_design_and_nulls(self):
        rows = seam.report()["cases"]
        self.assertEqual(len(rows),10)
        for row in rows:
            self.assertLess(row["max_residual_N"],1e-11)
            self.assertLess(row["preformed_J"],1e-28)
            if row["gores"]==24 or row["method"]=="tube":
                self.assertLess(row["sewn_J"],1e-28)
                self.assertLess(row["peak_tie_N"],1e-14)
            else:
                self.assertGreater(row["sewn_J"],row["released_J"])
                self.assertGreater(row["peak_tie_N"],.0002)
                self.assertTrue(min(row["right_tie_force_N"])<0<max(row["right_tie_force_N"]))
                self.assertLessEqual(row["sewn_J"],row["initial_flat_J"]+1e-16)


if __name__=="__main__":
    unittest.main()
