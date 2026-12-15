"""Preflight the complete factorial and reject a mislabeled control."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
import factors
import audit
from factors import grid


class Isolation(unittest.TestCase):
    def setUp(self):
        self.rows=[c for lane in factors.ALL_LANES for c in factors.plan(lane)]

    def test_complete(self):
        self.assertEqual(len(factors.ALL_LANES),16)
        self.assertEqual(len({c["id"] for c in self.rows}),80)
        for cell in factors.CELLS:
            cases=[c for c in self.rows if tuple(c[k] for k in ("shape","method","mesh","quality"))==cell]
            self.assertEqual(Counter(c["forces"] for c in cases),Counter(f"{i:03b}" for i in range(8)))
            self.assertEqual(len({grid.mass(c) for c in cases}),1)

    def test_switched_inputs(self):
        for c in self.rows:
            g,e,r=c["forces"]
            self.assertEqual(factors.gravity(c)[2],-9.81*int(g))
            self.assertEqual(factors.surface(c,1),grid.experiment.surface(c,1))
            self.assertEqual(factors.surface(c,55)!=factors.surface(c,1),e=="1")
            self.assertEqual(factors.rotation(c,10)!=0,r=="1")
            self.assertEqual(list(factors.commands(c)),list(grid.commands(c)) if int(r) else [0.]*72)

    def test_reference(self):
        for c in self.rows:
            if c["forces"]!="111":
                continue
            lane="refine" if c["mesh"]==3 else c["shape"]+"-"+c["method"]
            prior,=[x for x in grid.plan(("direct-" if c["quality"]==24 else "")+lane)
                    if (x["mass"],x["quality"],x["mesh"])==("total",c["quality"],c["mesh"])]
            self.assertEqual(grid.mesh(c),grid.mesh(prior))
            self.assertEqual(list(factors.commands(c)),list(grid.commands(prior)))
            for f in range(1,73):
                self.assertEqual(factors.surface(c,f),grid.experiment.surface(prior,f))

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,"census"):
                audit.replay(factors.ALL_LANES[0],Path(td),[5,2,5])
        c=self.rows[0]
        h=dict(case=c,schema="sleeve/2",blender=[5,2,5],build="5f2fd03c4701",
               use_gravity=True,gravity=[0.,0.,-9.81],fps=24,units_m=1.)
        for change,why in (({},"clock"),({"case":self.rows[1]},"identity"),({"build":"x"},"build")):
            with self.assertRaisesRegex(ValueError,why):
                audit.header(dict(h,**change),c,[5,2,5])
