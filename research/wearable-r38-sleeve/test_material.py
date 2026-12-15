"""Independent controls on tabulated loads, withheld rows and coverage limits."""
import unittest
from unittest.mock import patch

import material as m


class TextileTests(unittest.TestCase):
    def test_tabulated_anchors_and_orientation(self):
        for fabric, axis, f10, f20 in [
            ("S1", "wale", 2.60, 4.53), ("S1", "course", 2.31, 3.43),
            ("R1", "wale", 5.11, 10.60), ("R1", "course", 1.02, 1.89),
        ]:
            self.assertAlmostEqual(m.loop_load_n(fabric, axis, .10), f10)
            self.assertAlmostEqual(m.loop_load_n(fabric, axis, .20), f20)
            self.assertAlmostEqual(m.loop_load_n(fabric, axis, .15), (f10+f20)/2)

    def test_outside_protocol(self):
        for x in (True, None, "15%", float("nan"), float("inf"), -.1, .099, .201, .201817, 15):
            with self.assertRaises(ValueError):
                m.loop_load_n("S1", "wale", x)
        for fabric, axis in (("XX", "course"), ("S1", "x"), ("R1", None), ([], "wale")):
            with self.assertRaises(ValueError):
                m.loop_load_n(fabric, axis, .15)

    def test_holdout_isolation(self):
        with patch.dict(m.WITHHELD, {("S1","wale"): 1.23}, clear=True):
            self.assertAlmostEqual(m.loop_load_n("S1", "wale", .15), 3.565)

    def test_keep_miss_and_provenance(self):
        result = m.benchmark()
        self.assertEqual(len(result["rows"]), 4)
        self.assertEqual(result["directional_wins"], 3)
        rows = {(r["fabric"], r["axis"]): r for r in result["rows"]}
        self.assertEqual(set(rows), set(m.ENDPOINTS))
        self.assertEqual(rows["S1", "course"]["directional_error_n"], .480)
        self.assertGreater(rows["S1", "course"]["directional_relative_error"], .14)
        self.assertEqual(rows["R1", "course"]["pooled_error_n"], 3.165)
        self.assertEqual(result["mean_absolute_error_n"]["directional"], .16375)
        self.assertNotEqual(result["independent_recovery"]["doi"], result["doi"])
        for flag in ("allowable_strain", "fatigue_life_cycles", "blender_mapping"):
            self.assertIsNone(result[flag])
