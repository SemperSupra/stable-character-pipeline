"""Independent preflight for the ordered source panel and experiment clock."""

from collections import Counter
import hashlib
from itertools import product
import json
import math
import unittest

import design


# R21 matched.py d5398a097dd03d9e47e957dbd23c6f43ae5b5acb, R36 quad face order.
# Digests cover ordered vertices, polygon indices, and top pins in compact JSON.
FIXTURES = {
    "tri": "ebcafa38ec9cfa822a101a31fb034975d5b3c040480ed5c1472ab0d451e189b1",
    "quad": "9c5d18303a355d69c225a2afc7500dc568ebb565483f87b78400666554c41207",
    "single": "6fc836f6b0bfdeeda03fc3c982c2e601e46bdfe844cf02fb12eecc0c892dd617",
    "mirror": "b3bc9064360b1fe26e696c1d7194724a73cee441e3584734ad9cdab641f0c03e",
    "tri_x": "1efbdc51e36308fce91f3e0737ee7f3cddf3b28222bfc4bd532db1acfd105d4e",
    "quad_x": "a0e323825f794c3588df3184a0547fbebae30c1e8a2a4201c8bf0120920092d8",
    "tri_z": "70c7893462bdcf34f06cf70e0692283b126f4b588d01e0ac77a6b13324228b13",
    "quad_z": "7d9110196f16e578b4d96c7f37310f08ff75a6c260a0e714c7c35af150a9ffd7",
}


def signed_area(points, face):
    return math.fsum(points[i][0] * points[j][2] - points[i][2] * points[j][0]
                     for i, j in zip(face, face[1:] + face[:1])) / 2


class FrozenDesign(unittest.TestCase):
    def test_pairs_and_repeat(self):
        for lane, groups, params, count in (
            ("shear", 11, ("baseline", "shear_stiffness", "tension_stiffness"), 5940),
            ("bend", 4, ("baseline", "bending_stiffness"), 4796),
        ):
            rows = design.cases(lane)
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
            self.assertEqual(sum(r["frames"] for r in rows), count)
            names = {r["group"] for r in rows}
            self.assertEqual(len(names), groups)
            for name in names:
                members = [r for r in rows if r["group"] == name]
                self.assertEqual(Counter((r["parameter"], r["load"]) for r in members),
                                 Counter(product(params, (0, 4))))
        def stripped(group):
            return [{k: v for k, v in r.items() if k not in ("id", "group")}
                    for r in design.cases("shear") if r["group"] == group]
        self.assertEqual(stripped("quad"), stripped("quad_repeat"))

    def test_frozen_sources(self):
        found = set()
        for case in design.cases("shear") + design.cases("bend"):
            name = case["group"].removesuffix("_ramp").removesuffix("_repeat")
            if case["mode"] == "bend":
                name = "tri"
            source = design.fixture(case)
            raw = json.dumps(source, separators=(",", ":"), allow_nan=False).encode()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURES[name])
            found.add(name)
        self.assertEqual(found, FIXTURES.keys())

    def test_affine_winding_and_area(self):
        for case in design.cases("shear"):
            if case["parameter"] != "baseline" or case["load"] != 0:
                continue
            points, faces, pins = design.fixture(case)
            self.assertEqual(pins, list(range(56, 63)))
            for scale in (1., 0., -1.):
                moved = [(scale * x + .25 * z, y, z) for x, y, z in points]
                areas = [signed_area(moved, face) for face in faces]
                self.assertAlmostEqual(math.fsum(areas), scale * .0288, places=14)
                self.assertEqual(min(areas) > 0, scale > 0)
                if scale < 0:
                    # Unsigned total area alone misses this inverted panel.
                    self.assertAlmostEqual(math.fsum(map(abs, areas)), .0288, places=14)

    def test_physical_clock(self):
        for case in design.cases("bend"):
            self.assertEqual((case["frames"] - 1) * 24, 239 * case["fps"])
            self.assertEqual(design.gravity(case, 1), (0., case["load"], -4.))
        for case in design.cases("shear"):
            for f, fraction in ((1, 0.), (13, .5), (25, 1.), (90, 1.)):
                multiplier = fraction if case["history"] == "ramp" else 1.
                self.assertEqual(design.gravity(case, f), (case["load"] * multiplier, 0., -4.))

    def test_malformed_and_isolation(self):
        with self.assertRaises(ValueError):
            design.cases("other")
        first = design.cases("shear")[0]
        for frame in (0, 91, True, 1.0):
            with self.assertRaises(ValueError):
                design.gravity(first, frame)
        for override in (dict(id="missing"), dict(load=False), dict(load=4), dict(fps=48),
                         dict(topology="quad"), dict(spacing="y"), dict(damping=float("nan"))):
            with self.assertRaises(ValueError):
                design.fixture(first | override)
        first["load"] = 4
        self.assertEqual(design.cases("shear")[0]["load"], 0)


if __name__ == "__main__":
    unittest.main()
