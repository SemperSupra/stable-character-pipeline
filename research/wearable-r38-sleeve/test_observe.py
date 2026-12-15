"""Known-answer and hostile replays independent of Blender."""
import copy
import math
import unittest

import design
import observe
import pattern


def reference():
    case = design.plan("regular")[0]
    v,faces,pins = pattern.sleeve("regular","tube")
    tri = [t for a,b,c,d in faces for t in ([a,b,c],[a,c,d])]
    frames = []
    for frame in range(1,73):
        profile = pattern.profile("regular",frame)
        pts,body_faces = design.support(profile)
        angle = .08*math.sin(2*math.pi*(frame-1)/36)
        zs = [complex(x,y)*complex(math.cos(angle),math.sin(angle)) for x,y,z in pts]
        skin = [(q.real,q.imag,p[2]) for p,q in zip(pts,zs)]
        frames.append(dict(frame=frame,skin=skin,triangles=tri,xyz=v))
    # Match the serialized input contract used by native captures.
    import json
    frames = json.loads(json.dumps(frames))
    return case, dict(case=case, schema="sleeve/1", blender=[5,2,5],fps=24,units_m=1.,
        gravity=[0.,0.,-9.81],faces=faces,support_faces=body_faces,pins=pins,
        settings=dict(mass=.01,quality=12,vertex_group_mass="Upper rim",tension_stiffness=15.,
                      compression_stiffness=15.,shear_stiffness=5.,bending_stiffness=.3),
        collision=True,distance_m=.0015,collision_quality=5,thickness_m=.0015,collider=True,
        frames=frames)


class MotionTests(unittest.TestCase):
    def test_stationary_tube(self):
        case, data = reference()
        r = observe.summarize(case,data,[5,2,5])
        self.assertAlmostEqual(r["minimum_gap_m"],-.002,places=12)
        self.assertEqual(r["worst_frame"],55)
        self.assertAlmostEqual(r["peak_relative_rotation_rad"],.08)
        self.assertEqual(r["peak_absolute_strain"],{"axial":0.,"hoop":0.})

    def test_corrupted_observations(self):
        case, data = reference()
        for key,val in (("fps",12),("units_m",.001),("pins",[]),("blender",[5,2,4]),
                        ("collision",False),("collider",False),("support_faces",[]),
                        ("frames",data["frames"][:-1])):
            with self.assertRaises(ValueError,msg=key):
                observe.summarize(case,data|{key:val},[5,2,5])
        second = data["frames"][1]
        for field in ("skin","triangles","xyz","frame"):
            mutated = copy.deepcopy(second[field])
            if field == "skin":
                # Preserve all radii but shift correspondence one angular station.
                mutated[:48] = mutated[1:48]+mutated[:1]
            elif field == "xyz":
                mutated[240] = [0.,0.,.27]
            elif field == "triangles":
                mutated[0].reverse()
            else:
                mutated = 1
            q = data["frames"].copy()
            q[1] = second|{field:mutated}
            with self.assertRaises(ValueError,msg=field):
                observe.summarize(case,data|{"frames":q},[5,2,5])

    def test_controlled_design(self):
        rows = [c for s in design.SHAPES for c in design.plan(s)]
        self.assertEqual(len({c["id"] for c in rows}),16)
        for case in rows:
            self.assertEqual(design.body(case,1),pattern.profile(case["shape"],1))
            self.assertAlmostEqual(max(r-s for (z,r),(_,s) in zip(design.body(case,55),
                                   design.body(case,1))),.008)


if __name__=="__main__":
    unittest.main()
