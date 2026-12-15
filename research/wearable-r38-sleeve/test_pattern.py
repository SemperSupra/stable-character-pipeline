"""Independent geometry and fit checks on the R38 pattern fixtures."""
from collections import Counter
import itertools
import math
import unittest

import pattern as p


def vec(b, a):
    return tuple(x-y for x, y in zip(b, a))


def dot(a, b):
    return math.fsum(x*y for x,y in zip(a,b))


def cross(a, b):
    return tuple(a[i]*b[j]-a[j]*b[i] for i,j in ((1,2),(2,0),(0,1)))


def triangle_audit(flat, xyz):
    # Solve the full 3x2 triangle Jacobian from observed correspondences.
    a,b,c = flat
    u,v,w = xyz
    dx,dy = vec(b,a)
    ex,ey = vec(c,a)
    det = dx*ey-dy*ex
    if not det > 0:
        raise ValueError("turned pattern")
    edge1, edge2 = vec(v,u), vec(w,u)
    fx = [(i*ey-j*dy)/det for i,j in zip(edge1,edge2)]
    fy = [(j*dx-i*ex)/det for i,j in zip(edge1,edge2)]
    xx,xy,yy = dot(fx,fx), dot(fx,fy), dot(fy,fy)
    stretch = math.sqrt((xx+yy+math.hypot(xx-yy, 2*xy))/2)
    return det/2, math.hypot(*cross(edge1,edge2))/2, stretch-1


class PatternTests(unittest.TestCase):
    def test_clock_and_winding(self):
        for shape in p.SHAPES:
            frames = [p.profile(shape, f) for f in range(1,73)]
            self.assertEqual(len(frames[0]), 15)
            self.assertEqual(frames[0], frames[36])
            self.assertEqual(frames[0][0][0], -.03)
            self.assertEqual(frames[0][-1][0], .33)
            for stations in frames:
                self.assertEqual(stations[-3:], frames[0][-3:])
                self.assertTrue(all(b[0]>a[0] for a,b in zip(stations,stations[1:])))
            for f,value in ((19, .006),(55,.008)):
                self.assertAlmostEqual(max(b[1]-a[1] for a,b in zip(frames[0],frames[f-1])),value)
            for method in p.METHODS:
                xyz,faces,pins = p.sleeve(shape,method)
                self.assertEqual((len(xyz),len(faces),pins), (264,240,list(range(240,264))))
                edges=Counter()
                for face in faces:
                    a,b,c,d = [xyz[i] for i in face]
                    n = cross(vec(b,a),vec(c,a))
                    self.assertGreater(dot(n, (a[0],a[1],0)),0)
                    self.assertAlmostEqual(dot(n,vec(d,a)),0,places=14)
                    edges.update(zip(face,face[1:]+face[:1]))
                self.assertEqual(max(edges.values()),1)
                self.assertEqual(sum((b,a) not in edges for a,b in edges),48)
                for i,(x,y,z) in enumerate(xyz):
                    self.assertAlmostEqual(z,.03+.024*(i//24))
                    self.assertAlmostEqual(x,math.hypot(x,y)*math.cos(math.pi*(i%24)/12))
                    self.assertAlmostEqual(y,math.hypot(x,y)*math.sin(math.pi*(i%24)/12))

    def test_initial_and_heldout_radial_gaps(self):
        for s,m in itertools.product(p.SHAPES,p.METHODS):
            v,_,_ = p.sleeve(s,m)
            # Directly sample face centerlines without using the apothem formula.
            edge = [math.hypot((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b in zip(v[::24],v[1::24])]
            def gaps(f):
                return [e-r for e,(_,r) in zip(edge,p.profile(s,f)[2:-2])]
            result = p.screen(s,m)
            self.assertGreater(min(gaps(1)),.003)
            if m != "tube":
                self.assertAlmostEqual(math.fsum(gaps(1)),.066)
            worst = min(min(gaps(f)) for f in range(37,73))
            self.assertAlmostEqual(result['larger_pulse']['radial_gap_m'],worst)
            if m == "adaptive":
                self.assertGreater(worst,0.)
                self.assertLess(result['shifted_peak_ring2_gap_m'],0.)
            else:
                self.assertAlmostEqual(worst,-.002)
        self.assertAlmostEqual(p.screen("full", "adaptive")["larger_pulse"]["radial_gap_m"],.0006)

    def test_unroll_and_sew(self):
        for shape,method in itertools.product(p.SHAPES,p.METHODS):
            v,faces,_ = p.sleeve(shape,method)
            acceptable=[]
            for g in p.GORES:
                plan = p.flatten(shape, method, g)
                xy = plan["net_panel_xy"]
                maps = plan["panel_to_mesh"]
                stitched=[]
                for k,indices in enumerate(maps):
                    for right,left in plan["sew_right_to_next_left"]:
                        self.assertEqual(indices[right], maps[(k+1)%g][left])
                        self.assertEqual(xy[right],(-xy[left][0],xy[left][1]))
                    stitched.extend(tuple(indices[i] for i in quad) for quad in plan["panel_quads"])
                self.assertCountEqual(stitched, faces)
                peak = area = 0.
                for a,b,c,d in plan["panel_quads"]:
                    for tri in ((a,b,c),(a,c,d)):
                        flat, mapped, stretch = triangle_audit(
                            [xy[i] for i in tri], [v[maps[0][i]] for i in tri])
                        self.assertAlmostEqual(flat,mapped,places=14)
                        area += flat*g
                        peak = max(peak,stretch)
                self.assertAlmostEqual(area,plan["metrics"]["total_net_area_m2"])
                self.assertAlmostEqual(peak,plan["metrics"]["max_principal_stretch_minus_one"],places=12)
                if peak <= .05:
                    acceptable.append(g)
            self.assertEqual(p.choose(shape,method), min(acceptable))
            self.assertIn(24,acceptable)
        # Seam closure and area equality do not guarantee low material distortion.
        self.assertGreater(p.flatten("full","adaptive",1)["metrics"]["max_principal_stretch_minus_one"],.70)

    def test_constrained_fit(self):
        rs = [.04]*11
        self.assertEqual(p.fit(rs,"adaptive"),p.fit(rs,"profile"))
        rs[5] = .10
        ease=[r*math.cos(math.pi/24)-b for r,b in zip(p.fit(rs,"adaptive"),rs)]
        self.assertAlmostEqual(sum(ease),.066)
        self.assertAlmostEqual(max(ease),.009)

    def test_refusals(self):
        for bad in (0,73,True,1.,None):
            with self.assertRaises(ValueError):
                p.profile('regular',bad)
        for bad in (0,5,True,1.,25):
            with self.assertRaises(ValueError):
                p.flatten('regular','adaptive',bad)
        for bad in ('', 'foreign', None):
            with self.assertRaises(ValueError):
                p.sleeve(bad, 'profile')
            with self.assertRaises(ValueError):
                p.sleeve('full', bad)
        for bad in [float("nan"),float("inf"),False,-1,0.,.20]:
            with self.assertRaises(ValueError):
                p.fit([.05]*10+[bad],"adaptive")
        with self.assertRaises(ValueError):
            triangle_audit(((0,0),(0,1),(1,0)), ((0,0,0),(1,0,0),(0,1,0)))


if __name__ == "__main__":
    unittest.main()
