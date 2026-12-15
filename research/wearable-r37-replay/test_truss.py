import math
import unittest

import truss


class TrussTests(unittest.TestCase):
    def test_one_cell(self):
        # A free horizontal translation unloads the sole diagonal.
        # Each vertical bar therefore carries one full nodal weight.
        w, h = .12, .24
        mean = (2*w + 2*h + math.hypot(w, h)) / 5
        for layout in ("single", "mirror", "alternating"):
            actual = truss.compliance(2, 2, layout, "uniform")
            self.assertAlmostEqual(actual, (7/4) * mean / h, places=12)

    def test_mirror_and_diagonal(self):
        for spacing in ("uniform", "z"):
            x, y, z = [truss.compliance(6, 9, layout, spacing)
                       for layout in ("single", "mirror", "alternating")]
            self.assertAlmostEqual(x, y, places=11)
            self.assertGreater(abs(x - z), 0.01)

    def test_anchor_and_independent_dense_reference(self):
        self.assertEqual(truss.setting(*truss.ANCHOR), .085)
        # Independent dense solve of the same ideal truss, no native observations.
        for geometry, ratio in [
            ((8, 10, "alternating", "uniform"), .85614628),
            ((10, 8, "mirror", "uniform"), .86860328),
            ((7, 11, "single", "x"), 1.59023437),
        ]:
            self.assertAlmostEqual(truss.setting(*geometry) / .085, ratio, delta=1e-8)

    def test_reject_invalid_geometry_or_boundary_shift(self):
        for g in [(2, 1, "single", "uniform"), (7., 9, "single", "x"),
                  (7, 9, "quad", "uniform"), (7, 9, "single", "y"),
                  (8, 9, "mirror", "x"), (7, 10, "alternating", "z"),
                  (999, 9, "single", "uniform")]:
            with self.assertRaises(ValueError):
                truss.setting(*g)

    def test_reject_singular_system(self):
        with self.assertRaises(ValueError):
            truss._solve([[1., 1.], [1., 1.]], [1., 1.], 1)
