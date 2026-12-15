"""Check geometry, original caps, budget, load and fixed endpoint correspondence."""
import math
import unittest
import factors as f


class Relief(unittest.TestCase):
    def test_cells(self):
        rows=[c for lane in f.RELIEF for c in f.plan(lane)]
        self.assertEqual(len({c["id"] for c in rows}),18)
        for c in rows:
            self.assertEqual(c["panel"],"relief")
            original=next(x for lane in f.ALL_LANES for x in f.plan(lane) if
                          all(x[k]==v for k,v in c.items() if k not in ("id","panel")))
            self.assertEqual(list(f.commands(c)),list(f.commands(original)))
            self.assertEqual(f.surface(c,55),f.surface(original,55))
            self.assertEqual(f.gravity(c),f.gravity(original))

    def test_budget(self):
        self.assertEqual(sum(f.EASE),66)
        self.assertTrue(all(4<=v<=9 for v in f.EASE))
        areas=[]
        for lane in f.RELIEF:
            c=f.plan(lane)[0]
            v,q,p=f.mesh(c)
            base,faces,pins=f.grid.mesh(c)
            self.assertEqual((q,p),(faces,pins))
            n=c["mesh"]
            w=24*n
            self.assertEqual((v[:w],v[-w:]),(base[:w],base[-w:]))
            area=f.grid.area(v,q)
            areas.append(area)
            self.assertAlmostEqual(f.mass(c)*len(v)/area,f.grid.RHO)
            for i,(_,r) in enumerate(f.surface(c,1)[2:-2]):
                for k in range(24):
                    a=i*n*w+k*n
                    b=i*n*w+((k+1)%24)*n
                    mid=math.hypot((v[a][0]+v[b][0])/2,(v[a][1]+v[b][1])/2)
                    self.assertAlmostEqual((mid-r)*1000,f.EASE[i])
        self.assertLess(max(areas)-min(areas),1e-14)
