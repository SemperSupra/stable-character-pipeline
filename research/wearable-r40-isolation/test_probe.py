"""Only vary the pin command where rotation is a nonzero input."""
import unittest
import factors as f


class Counterfactuals(unittest.TestCase):
    def test_isolation(self):
        for lane,(baseline,bits) in f.PROBES.items():
            case,=f.plan(lane)
            orig,=[c for c in f.plan(baseline) if c["forces"]==bits]
            diff={k for k in set(case)|set(orig) if case.get(k)!=orig.get(k)}
            self.assertEqual(diff,{"id","collision" if bits=="000" else "rim"})
            self.assertEqual(f.mesh(case),f.mesh(orig))
            self.assertEqual(f.mass(case),f.mass(orig))
            self.assertEqual(list(f.commands(case))==list(f.commands(orig)),bits=="000")
            if bits=="000":
                self.assertIs(case["collision"],False)

    def test_identical_without_rotation(self):
        for q in (12,24):
            c=f.plan(f"regular-profile-3-{q}-01")[0]
            self.assertEqual(c["forces"],"010")
            for rim in ("direct","corrected"):
                self.assertEqual(list(f.commands(dict(c,rim=rim))),[0.]*72)
