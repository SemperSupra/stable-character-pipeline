"""Independent area, nested geometry, mass, clock and parser controls."""
import io
import itertools
import math
import unittest

import grid
from grid import experiment
import measure


class RefinementTests(unittest.TestCase):
    def test_partition(self):
        names=[c["id"] for l in grid.LANES for c in grid.plan(l)]
        self.assertEqual(len(names),67)
        self.assertEqual(len(set(names)),67)
        for lane in grid.LANES[:-1]:
            c=grid.plan(lane)[0]
            coarse,faces,pins=experiment.shell(c)
            expected=0.
            for a,b,d,e in faces:
                mid1=tuple((x+y)/2 for x,y in zip(coarse[a],coarse[b]))
                mid2=tuple((x+y)/2 for x,y in zip(coarse[e],coarse[d]))
                expected+=(math.dist(coarse[a],coarse[b])+math.dist(coarse[e],coarse[d]))*math.dist(mid1,mid2)/2
            for n in (1,2,3):
                new=c|{"mesh":n}
                v,q,p=grid.mesh(new)
                self.assertEqual(len(v),24*n*(10*n+1))
                self.assertEqual(len(q),240*n*n)
                self.assertEqual(p,list(range(len(v)-24*n,len(v))))
                self.assertAlmostEqual(grid.area(v,q),expected,places=13)
                for i,point in enumerate(coarse):
                    self.assertLess(math.dist(v[(i//24*n*24+i%24)*n],point),1e-14)
                self.assertAlmostEqual(grid.mass(new)*len(v)/expected,grid.RHO)
                self.assertAlmostEqual(grid.mass(new|{"mass":"active"})*(len(v)-len(p))/expected,
                                       grid.RHO*240/264)
                self.assertEqual(len(measure.edges(v,n)[1]),264)

    def test_unchanged_mass_control(self):
        c=grid.plan("regular-profile")
        self.assertAlmostEqual(grid.mass(c[-1])/grid.mass(c[2]),1008/264)
        self.assertAlmostEqual(grid.mass(c[5]),.0025)
        self.assertNotEqual(grid.mass(c[5]),grid.mass(c[2]))

    def test_independent_clock(self):
        for c in itertools.chain.from_iterable(map(grid.plan,grid.LANES)):
            last=0.
            for f,angle in enumerate(grid.commands(c),1):
                measured=angle+(angle-last)/c["quality"]
                self.assertAlmostEqual(measured,.08*math.sin(math.pi*(f-1)/18))
                last=angle

    def test_truncation_and_diagonals(self):
        for mask in (b"",b"\x00\x01",b"\x02"):
            with self.assertRaises(ValueError):
                measure.triangles([(0,1,2,3)],mask)
        with self.assertRaises(ValueError):
            measure.points(io.BytesIO(b"x"*11),1)
        self.assertEqual(measure.triangles([(0,1,2,3)],b"\1"),[(0,1,3),(1,2,3)])

    def test_only_quality24_direct(self):
        rows=[c for lane in grid.LANES for c in grid.plan("direct-"+lane)]
        self.assertEqual(len({c["id"] for c in rows}),19)
        for c in rows:
            same={**c,"rim":"corrected","id":c["id"].removeprefix("direct-")}
            self.assertEqual(c["quality"],24)
            self.assertEqual(grid.mesh(c),grid.mesh(same))
            self.assertEqual(grid.mass(c),grid.mass(same))
            self.assertEqual(list(grid.commands(c)),[grid.design.rotation(c,f) for f in range(1,73)])

    def test_isolated_controls(self):
        ref=grid.plan("refine")[2]
        native={(r["quality"],r["contact_iterations"],r["mass"]) for lane in grid.PROBES
                for r in grid.plan(lane)}
        self.assertEqual(native,{(12,10,"total"),(48,5,"total"),(48,10,"total"),
                                 (12,5,"fixed"),(12,5,"active")})
        for lane in grid.PROBES:
            r,=grid.plan(lane)
            self.assertEqual(grid.mesh(r),grid.mesh(ref))
            if r["mass"]=="total":
                self.assertEqual(grid.mass(r),grid.mass(ref))
