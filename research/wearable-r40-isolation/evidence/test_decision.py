"""Preserve disqualifying controls even when distortion improves."""
import unittest
from pathlib import Path
import tempfile
from zipfile import ZipFile

import factors
from evidence import decision as d, verify


def fixture():
    rows,diag={},{}
    for lane in factors.AVAILABLE:
        for c in factors.plan(lane):
            k=c["id"]
            peak=5 if c.get("panel") else 7
            m=dict(gap_mm=1.,tracking_um=0.,hoop_pct=peak)
            rows[k]=dict(m,case=c,eligible=True,samples=[dict(m,frame=f) for f in range(1,73)])
            diag[k]=dict(first=dict.fromkeys(("inward","area_half","hoop25","hoop50","vertex_inside")),
                         extrema=dict(hoop_pct=peak))
    return rows,diag


class Evidence(unittest.TestCase):
    def test_strict_boundaries(self):
        a=dict(case=dict(id="a"),gap_mm=.001,tracking_um=0,hoop_pct=0)
        self.assertFalse(d.eligible(a))
        self.assertFalse(d.eligible(dict(a,gap_mm=1.,tracking_um=10)))
        a["gap_mm"]=1.
        self.assertTrue(d.comparison(a,dict(a,gap_mm=1.5,hoop_pct=5))["passed"])
        self.assertFalse(d.comparison(a,dict(a,gap_mm=1.50001))["passed"])
        self.assertFalse(d.comparison(a,dict(a,hoop_pct=5.00001))["passed"])

    def test_counterexample(self):
        rows,diag=fixture()
        self.assertTrue(d.evaluate(rows,diag)["advance"])
        diag["relief-3-12-111"]["first"]["inward"]={"frame":57}
        verdict=d.evaluate(rows,diag)
        self.assertEqual(verdict["relief"]["eligible"],18)
        self.assertFalse(verdict["advance"])

    def test_corruption(self):
        for mutation in ("omit","status","clock","nonfinite","extrema","onset"):
            rows,diag=fixture()
            k="regular-profile-3-12-111"
            r=rows[k]
            if mutation=="omit": del rows[k]
            if mutation=="status": r["eligible"]=False
            if mutation=="clock": r["samples"].pop()
            if mutation=="nonfinite": r["samples"][5]["gap_mm"]=float("nan")
            if mutation=="extrema": diag[k]["extrema"]["hoop_pct"]=1.
            if mutation=="onset": diag[k]["first"]["inward"]={"frame":0}
            with self.assertRaises(ValueError,msg=mutation):
                d.evaluate(rows,diag)

    def test_conditional_effects(self):
        block={f"{i:03b}":dict(hoop_pct=i) for i in range(8)}
        self.assertEqual([e["mean_pp"] for e in d.contrasts(block).values()],[4,2,1])

    def test_archives(self):
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)/"test.zip"
            with ZipFile(p,"w") as z:
                z.writestr("a","v")
                z.writestr("extra","x")
            with self.assertRaisesRegex(ValueError,"census"):
                verify.unpack(p,verify.digest(p.read_bytes()),work,{"a"})
            with self.assertRaisesRegex(ValueError,"archive mismatch"):
                verify.unpack(p,"bad",work,{"a","extra"})
