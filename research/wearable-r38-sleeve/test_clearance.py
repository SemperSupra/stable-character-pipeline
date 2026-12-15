"""Analytic, supporting-plane and independently sampled clearance controls."""
import itertools
import math
import random
import unittest

from clearance import measure


FACE = [(0,1,2)]


class ClearanceTests(unittest.TestCase):
    def test_interior_knot_beats_all_vertices_and_edges(self):
        points = [(.099,-.03,0.), (.099,.03,0.), (.099,0.,.20)]
        profile = [(0.,.08), (.10,.10), (.2,.08)]
        # The two sloping edges at the knot are already clear. Moving away
        # decreases radius 0.20 m/m, faster than either edge moves inward.
        self.assertGreater(math.hypot(.099, .015), .10)
        for perm in itertools.permutations(range(3)):
            obs = measure(points, [perm], profile)
            self.assertAlmostEqual(obs["vertex_gap_m"], .019)
            self.assertAlmostEqual(obs["gap_m"], -.001)
            self.assertEqual(obs["witness_m"], (.099,0.,.10))

    def test_stationary_point_on_slanted_edge(self):
        # z=y+.09. At x=.04, d(gap)/dy = y/rho-.6, hence y=.03.
        tri = [(.04,-.09,0), (.04,.09,.18), (.07,0,.09)]
        r = measure(tri, FACE, [(0.,.026), (.18,.134)])
        self.assertAlmostEqual(r["gap_m"], -.048)
        self.assertLess(math.dist(r["witness_m"], (.04,.03,.12)), 1e-14)
        # A steeper cone has no internal edge minimum.
        r = measure(tri, FACE, [(0.,.026), (.18,.30)])
        self.assertEqual(r["witness_m"], tri[1])

    def test_interior_axis_and_horizontal_edge(self):
        tri = [(-.06,-.06,.08), (.06,-.06,.10), (0,.12,.12)]
        result = measure(tri, FACE, [(0.,.03), (.2,.13)])
        self.assertAlmostEqual(result["gap_m"], -.08)
        self.assertAlmostEqual(result["witness_m"][2], .10)
        planar = [(.099,-.03,0), (.099,.03,0), (.13,0,0)]
        result = measure(planar, FACE, [(0.,.1), (.2,.1)])
        self.assertGreater(result["vertex_gap_m"], 0.)
        self.assertAlmostEqual(result["gap_m"], -.001)

    def test_multiple_faces_and_rotation(self):
        points = [(.15,-.03,0), (.15,.03,0), (.099,.03,.2), (.099,-.03,.2)]
        for angle in (0., .41, 1.28, 4.65):
            c, s = math.cos(angle), math.sin(angle)
            moved = [(c*x-s*y, s*x+c*y, z+.5) for x,y,z in points]
            result = measure(moved, [(0,1,2),(0,2,3)], [(.5,.1),(.7,.1)])
            self.assertAlmostEqual(result["gap_m"], -.001)
            self.assertEqual(result["triangle"], 1)

    def test_optimality_certificate(self):
        # For affine radius the objective is convex. A tangent plane at
        # the witness supports the whole triangle iff its directional
        # derivative toward each vertex is nonnegative.
        rng = random.Random(6811)
        for _ in range(120):
            a,b = rng.uniform(.02,.13), rng.uniform(.02,.13)
            pts = [(rng.uniform(.02,.12), rng.uniform(-.10,.10),rng.uniform(0.,.2))
                   for _ in range(3)]
            result = measure(pts, FACE, [(0.,a),(.2,b)])
            x,y,z = result["witness_m"]
            norm, slope = math.hypot(x,y), (b-a)/.2
            self.assertAlmostEqual(norm-a-slope*z, result["gap_m"], places=13)
            for u,v,w in pts:
                derivative = ((u-x)*x+(v-y)*y)/norm - slope*(w-z)
                self.assertGreaterEqual(derivative, -1e-13)
            self.check_witness(pts, (x,y,z))

    def check_witness(self, pts, p):
        # Area partition in 3D equals whole area only for a point in the face.
        def area(a,b,c):
            x,y,z = math.dist(a,b), math.dist(b,c), math.dist(c,a)
            h = (x+y+z)/2
            return math.sqrt(max(0.,h*(h-x)*(h-y)*(h-z)))
        pieces = sum(area(p,pts[i],pts[i-1]) for i in range(3))
        self.assertAlmostEqual(pieces, area(*pts), delta=2e-9)

    def test_nonconcave_profile_sample_bound(self):
        points = [(.051,.05,0.), (.1,-.04,.1), (.05,-.03,.2)]
        support = [(0.,.02),(.055,.08),(.10,.03),(.137,.09),(.2,.04)]
        obs = measure(points, FACE, support)
        self.check_witness(points, obs["witness_m"])

        def direct(p):
            x,y,z = p
            for (lo,r), (hi,s) in zip(support,support[1:]):
                if lo <= z <= hi:
                    return math.hypot(x,y)-r-(s-r)*(z-lo)/(hi-lo)
            self.fail("sample out of domain")

        n = 80
        samples = ([(i*a+j*b+(n-i-j)*c)/n for a,b,c in zip(*points)]
                   for i in range(n+1) for j in range(n+1-i))
        sampled = min(map(direct, samples))
        limit = math.hypot(1.,max(abs((s-r)/(hi-lo)) for (lo,r),(hi,s)
                                  in zip(support,support[1:])))
        diameter = max(math.dist(a,b) for a,b in itertools.combinations(points,2))
        self.assertAlmostEqual(direct(obs["witness_m"]), obs["gap_m"])
        self.assertLessEqual(obs["gap_m"], sampled+1e-13)
        self.assertGreaterEqual(obs["gap_m"], sampled-limit*diameter/n)

    def test_reject_invalid(self):
        pts = [(0,0,0.), (0,1,.1), (0,0,.2)]
        pr = [(0,.1),(.2,.1)]
        for bad in [[], [(0,.1)], [(.2,.1),(0,.1)], [(0,.1),(0,.2)],
                    [(0,.1),(.2,0.)], [(.01,.1),(.2,.1)], [(0,.1),(.19,.1)],
                    [(0,.1),(.2,math.inf)], [(0,.1),(.2,True)]]:
            with self.assertRaises(ValueError):
                measure(pts, FACE, bad)
        for bad in [[],[(0,1,1)],[(0,1,3)],[(0,1,-1)],[(0,1,False)],[(0,1)],[(0,1,2.)]]:
            with self.assertRaises(ValueError):
                measure(pts, bad, pr)
        for bad in [[], pts+[(0,0,.12)], pts[:2]+[pts[0]],
                    [(0.,0.,0.),(0.,0.,.1),(0.,0.,.2)],
                    pts[:2]+[(0,math.nan,.2)], pts[:2]+[(False,0,.2)],
                    pts[:2]+[(0,math.inf,.2)], pts[:2]+[(0,0,0,1)]]:
            with self.assertRaises(ValueError):
                measure(bad, FACE, pr)


if __name__ == "__main__":
    unittest.main()
