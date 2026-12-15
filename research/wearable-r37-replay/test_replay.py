"""Cross-check numerical decisions and provenance on analytic and malformed inputs."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

import cohort
import design
import gauges
import replay
import retrospective


class ReplayTests(unittest.TestCase):
    def test_separate_units_and_drift(self):
        def sample(angle):
            return dict(dy_m=.01, dz_m=.005, angle_rad=angle)
        unstable = gauges.window([sample(0.), sample(.0002)])
        self.assertTrue(unstable["displacement_only"])
        self.assertFalse(unstable["within_window"])
        prior = gauges.window([sample(0.)]*15)
        result = gauges.window([sample(.00015)]*15, prior)
        self.assertTrue(result["within_window"])
        self.assertFalse(result["adjacent_stable"])
        self.assertFalse(gauges.small({"angle_rad": .0001}))
        self.assertTrue(gauges.small({"dz_m": .00015}))

    def test_signed_gauges(self):
        rest, _, _ = design.fixture(design.cases("shear")[0])
        tilted = [(x+.25*z, y, z) for x,y,z in rest]
        q = gauges.gauge("shear", tilted, rest)
        self.assertAlmostEqual(q["skew_cos"], .25/math.hypot(.25, 1))
        self.assertAlmostEqual(q["skew_cos"], q["area_skew_cos"])
        bent = [(x, min(z-.18, 0), z) for x,y,z in rest]
        self.assertAlmostEqual(gauges.gauge("bend", bent, rest)["angle_rad"], -math.pi/4)
        tilted[1] = tilted[0]
        with self.assertRaises(ValueError):
            gauges.gauge("shear", tilted, rest)

    def test_condition(self):
        a = dict(dx_m=.0002, skew_cos=0., dz_m=0.)
        b = dict(dx_m=0., skew_cos=.0001, dz_m=0.)
        self.assertEqual(gauges.condition(dict(shear_stiffness=a, tension_stiffness=b)), 1.)
        self.assertIsNone(gauges.condition(dict(shear_stiffness=a, tension_stiffness=a)))

    def test_reject_incomplete_or_wrong_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing"):
                replay.replay("transfer", directory, [5,2,5])
            (directory/"attachment.json").write_text(json.dumps({"blender": [4,3,2]}))
            with self.assertRaisesRegex(ValueError, "runtime"):
                replay.replay("attachment", directory, [5,2,5])

    def test_frozen_panel(self):
        case = design.cases("shear")[0]
        xyz, faces, pins = design.fixture(case)
        raw = dict(case=case, faces=faces, pins=pins, gravity_enabled=True, quality=10,
                   fps=24, fps_base=1., mass=1/9, damping=5.,
                   settings=dict(tension_stiffness=1.275, compression_stiffness=1.275,
                                 shear_stiffness=.425, bending_stiffness=.0255),
                   frames=[[f, [0., 0., -4.], list(map(list, xyz))] for f in range(1,91)])
        self.assertTrue(gauges.inspect(case, raw)["windows"]["early"]["within_window"])
        for path, value in [(("pins",0),1), (("frames",1,0),1), (("frames",2,1,0),.1),
                            (("frames",4,2,60,2),1.), (("frames",3,2,0,1),float("nan")),
                            (("faces",0),[0,8,1]), (("settings","shear_stiffness"),.7),
                            (("case","load"),False), (("quality",),20), (("frames",),[])]:
            obj = data = copy.deepcopy(raw)
            for k in path[:-1]:
                obj = obj[k]
            obj[path[-1]] = value
            with self.assertRaises(ValueError, msg=str(path)):
                gauges.inspect(case, data)

    def test_transfer(self):
        self.assertEqual(retrospective.audit()["directional_candidate"]["within_5pct"], 0)
        rows = []
        for c in cohort.plan():
            nx, nz, layout, spacing = c["grid"]
            mass, k, load = 7/(nx*nz), c["k"], c["load"]
            r = dict(nx=nx, nz=nz, layout=layout, spacing=spacing, mass=mass, load=load,
                     geometry=dict(vertices=nx*nz, faces=2*(nx-1)*(nz-1), area=.0288),
                     span=[0.]*4, mean=[load/4000]*4, settled=True,
                     pin_drift=0., max_displacement=load/10000)
            p = dict(mass=mass, quality=10, air_damping=5., tension_stiffness=15*k,
                     compression_stiffness=15*k, shear_stiffness=5*k, bending_stiffness=.3*k)
            rows.append(dict(case=c, observation=r, settings=p, fps=24., end_frame=90,
                             gravity=[0.,0.,-load]))
        self.assertEqual(replay.transfer(rows)["summary"]["fresh_truss"]["passed"], 6)
        rows[-1]["observation"]["mean"][0] *= 1.051
        self.assertEqual(replay.transfer(rows)["summary"]["fresh_truss"]["passed"], 5)
        rows[-1]["observation"]["settled"] = False
        with self.assertRaisesRegex(ValueError, "settlement"):
            replay.transfer(rows)
        with self.assertRaisesRegex(ValueError, "binding"):
            replay.transfer(rows[::-1])


if __name__ == "__main__":
    unittest.main()
