"""Run against the pinned source annotation; preserve the original adverse target."""
import copy
import json
import sys
import unittest
from pathlib import Path
from phase_schedule import prop_bounds, prop_fraction, lip_bounds, lip_fraction

FIXTURE = json.loads(Path(sys.argv.pop(1)).read_text())

class PropPhaseTest(unittest.TestCase):
    def test_pinned_bounds_and_original_red(self):
        bounds = prop_bounds(FIXTURE)
        self.assertEqual(bounds, (0, 12000, 52000, 70000))
        clamp = lambda x: max(0., min(1., x))
        original = lambda t: clamp((t-6000)/18000)*(1-clamp((t-56000)/18000))
        self.assertNotEqual(original(12000), 1.)
        self.assertEqual([prop_fraction(t,bounds) for t in (0,6000,12000,52000,62000,70000,94000)],
                         [0.,.5,1.,1.,8/18,0.,0.])
    def test_source_shift_changes_schedule(self):
        d = copy.deepcopy(FIXTURE)
        next(r for r in d["observations"] if r["id"]=="video_approach_end")["sample"] = 16000
        self.assertEqual(prop_fraction(12000,prop_bounds(d)), .75)
    def test_hostile_anchors(self):
        for kind in ("missing","duplicate","shift","order","inferred"):
            with self.subTest(kind=kind):
                d = copy.deepcopy(FIXTURE)
                rows = d["observations"]
                row = next(r for r in rows if r["id"]=="video_approach_end")
                if kind=="missing": rows.remove(row)
                elif kind=="duplicate": rows.append(copy.deepcopy(row))
                elif kind=="shift": row["sample"] += 1
                elif kind=="order": row["sample"] = 54000
                else: row["origin"] = "inferred"
                with self.assertRaises(ValueError): prop_bounds(d)

class LipPhaseTest(unittest.TestCase):
    def test_exact_anchors_and_original_red(self):
        bounds = lip_bounds(FIXTURE)
        self.assertEqual(bounds, (24000,30000,42000,52000))
        old = lambda t: max(0.,min(1.,(t-20000)/8000,(55000-t)/8000))
        self.assertEqual(old(24000), .5)
        self.assertEqual([lip_fraction(t,bounds) for t in (22000,24000,26000,30000,42000,46000,52000,94000)],
                         [0.,0.,1/3,1.,1.,.6,0.,0.])
    def test_moved_inside_anchor(self):
        d = copy.deepcopy(FIXTURE)
        next(r for r in d["observations"] if r["id"]=="image_lip_inside")["sample"] = 32000
        self.assertEqual(lip_fraction(30000,lip_bounds(d)), .75)
    def test_inferred_audio_not_authority(self):
        d = copy.deepcopy(FIXTURE)
        next(r for r in d["observations"] if r["id"]=="audio_swallow_start")["sample"] = 1
        self.assertEqual(lip_bounds(d),lip_bounds(FIXTURE))
    def test_bad_anchors(self):
        for kind in ("missing","duplicate","shift","order","inferred","boolean"):
            with self.subTest(kind=kind):
                d = copy.deepcopy(FIXTURE)
                rows = d["observations"]
                row = next(r for r in rows if r["id"]=="image_lip_inside")
                if kind=="missing": rows.remove(row)
                elif kind=="duplicate": rows.append(copy.deepcopy(row))
                elif kind=="shift": row["sample"] += 1
                elif kind=="order": row["sample"] = 22000
                elif kind=="inferred": row["origin"] = "inferred"
                else: row["sample"] = True
                with self.assertRaises(ValueError): lip_bounds(d)

if __name__ == "__main__":
    unittest.main()
