"""Known-answer and hostile checks for a two-clock synthetic motion handoff."""
import math
import unittest

if __package__:
    from . import bridge as b
else:
    import bridge as b


class MotionHandoff(unittest.TestCase):
    def test_axes(self):
        bone = {"tail":[1.,2.,3.],"head":[1.3,2.,3.4]}
        for facing in (1,-1):
            rotate = b.transform(bone,facing)
            for p,q in (((0,0,0),(1,2,3)),((0,0,.5),bone["head"]),
                        ((1,0,0),(1+.8*facing,2.,3-.6*facing)),
                        ((0,1,0),(1.,2.+facing,3.))):
                self.assertLess(math.dist(rotate(p),q),1e-14)
                self.assertLess(math.dist(b.reference(p,bone,facing),q),1e-14)
        with self.assertRaises(ValueError):
            b.transform({"head":bone["tail"],"tail":bone["tail"]},1)

    def test_ordered_clock(self):
        frames = [dict(frame=i,time_seconds=round(i/12,9)) for i in range(72)]
        b.clock(frames,0,12)
        for rows in (frames[:-1], list(reversed(frames)), [dict(frames[0],frame=False)]+frames[1:],
                     [dict(frames[0],time_seconds=.1)]+frames[1:]):
            with self.assertRaises(ValueError):
                b.clock(rows,0,12)
        with self.assertRaises(ValueError):
            b.clock(frames,0,24)

    def test_material_direction(self):
        skin = [None]*(12*48)+[[.057,0.,.27],None,[0.,.057,.27]]
        a,c = b.targets(dict(skin=skin),[.061,.061])
        self.assertAlmostEqual(math.dist(a,c),.061*math.sqrt(2))
        with self.assertRaises(ValueError):
            list(b.targets(dict(skin=[None]*(12*48)+[[0.,0.,.27]]),[.061]))

    def test_binding_and_census(self):
        with self.assertRaisesRegex(ValueError,"motion source"):
            b.load_sources(b"raise RuntimeError",b"")
        with self.assertRaisesRegex(ValueError,"track census"):
            b.check({"tracks":[]})
