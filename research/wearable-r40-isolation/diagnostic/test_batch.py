"""Factor checks with generated controls. No archive or Blender needed."""
import json
from math import cos, sin
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from diagnostic import batch as b
from diagnostic.test_localize import pack, tube
from diagnostic.localize import topology


def control(path, case, *, gravity=None, motion=None, header=None):
    """A fixed 264-vertex sleeve with the scheduled collider motion."""
    c = case if motion is None else motion
    h = dict(schema="sleeve/2", fps=24., units_m=1., case=header or case,
             gravity=b.factors.gravity(case) if gravity is None else gravity,
             pins=list(range(240,264)), faces=topology(24,10),
             support_faces=topology(48,14))
    cloth = pack(tube(24,11,.05,.03,.024))
    with path.open("wb") as stream:
        stream.write(json.dumps(h).encode() + b"\n")
        for f in range(1,73):
            phi = b.factors.rotation(c, f)
            skin, _ = b.factors.design.support(b.factors.surface(c, f))
            a, u = cos(phi), sin(phi)
            stream.write(struct.pack("<I", f))
            stream.write(pack((x*a-y*u, x*u+y*a, z) for x,y,z in skin))
            stream.write(cloth)
            stream.write(bytes(240))


class TestBatch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "sample.bin"
        self.cases = b.factors.plan("regular-profile-1-12")

    def test_all_toggles(self):
        for case in self.cases:
            with self.subTest(forces=case["forces"]):
                control(self.path, case)
                result = b.one(self.path, case)
                self.assertEqual(set(result), {"first","extrema"})
                self.assertEqual(result["extrema"]["hoop_pct"], 0.)

    def test_mislabeled_controls(self):
        case = self.cases[0]
        for kw, reason in ((dict(header=self.cases[7]),"case identity"),
                           (dict(gravity=[0.,0.,-9.81]),"gravity"),
                           (dict(motion=self.cases[1]),"expansion or rotation"),
                           (dict(motion=self.cases[2]),"expansion or rotation")):
            with self.subTest(reason=reason):
                control(self.path, case, **kw)
                with self.assertRaisesRegex(ValueError, reason):
                    b.binding(self.path, case)

    def test_census(self):
        names = set()
        for lane in b.factors.ALL_LANES:
            target = self.root / ("r40-" + lane) / "raw"
            target.mkdir(parents=True)
            for case in b.factors.plan(lane):
                path = target / (case["id"] + ".bin")
                path.touch()
                names.add(case["id"])
        self.assertEqual(len(names), 80)
        with patch.object(b,"one",side_effect=lambda p,c: p.stem) as one:
            self.assertEqual(b.batch(self.root), {name:name for name in names})
            self.assertEqual(one.call_count,80)
            one.reset_mock()
            path.unlink()
            with self.assertRaisesRegex(ValueError,"census"):
                b.batch(self.root)
            path.touch()
            (target / "unplanned.bin").touch()
            with self.assertRaisesRegex(ValueError,"census"):
                b.batch(self.root)
            one.assert_not_called()
