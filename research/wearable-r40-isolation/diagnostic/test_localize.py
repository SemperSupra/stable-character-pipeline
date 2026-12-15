"""Small analytic controls independent of the Blender runtime and archived captures."""
import json
from math import cos, pi, sin, tau
import struct
import unittest

if __package__:
    from . import localize as d
else:
    import localize as d


def tube(w, n, r, start, step, twist=0.):
    return [(r*cos(i*tau/w+twist),r*sin(i*tau/w+twist),start+j*step)
            for j in range(n) for i in range(w)]


def pack(points):
    return b"".join(struct.pack("<fff",*p) for p in points)


def capture(fault=None):
    h = dict(case=dict(id="control",mesh=1),fps=24,units_m=1.,
             faces=d.topology(24,10),support_faces=d.topology(48,14),
             pins=list(range(240,264)))
    if fault=="pin":
        h["pins"].pop()
    if fault=="index":
        h["faces"][0][0]=False
    data = [json.dumps(h).encode()+b"\n"]
    support = pack(tube(48,15,.04,-.03,.03))
    cloth = pack(tube(24,11,.05,.03,.024))
    for f in range(1,73):
        pts = cloth
        if fault=="one" and f==41:
            pts=struct.pack("<fff",.039,0.,.03)+cloth[12:]
        if fault=="nonfinite" and f==1:
            pts=struct.pack("<f",float("inf"))+cloth[4:]
        data.extend((struct.pack("<I",f),support,pts,bytes([f%2])*240))
    return b"".join(data)


class TestDiagnostic(unittest.TestCase):
    def test_apothem_taper_and_rotation(self):
        for phi in (0.,.21,-.37):
            pts=tube(48,15,.04,0.,.03,phi)
            model=d.support([(x*(1+z),y*(1+z),z) for x,y,z in pts])
            z=.015
            r=.04*(1+z)
            for angle,limit in ((phi,r),(phi+pi/48,r*cos(pi/48))):
                p=(.05*cos(angle),.05*sin(angle),z)
                self.assertAlmostEqual(d.vertex_gap(p,model),.05-limit,places=12)
            with self.assertRaisesRegex(ValueError,"outside"):
                d.vertex_gap((.05,0.,-.1),model)
            pts[48],pts[49]=pts[49],pts[48]
            with self.assertRaisesRegex(ValueError,"non-coaxial"):
                d.support(pts)

    def test_both_splits_and_normal(self):
        self.assertEqual(d.split([0,1,25,24],0),((0,1,25),(0,25,24)))
        self.assertEqual(d.split([0,1,25,24],1),((0,1,24),(1,25,24)))
        self.assertEqual(d.topology(24,10)[23],[23,0,24,47])
        a,b,c=(1.,0.,0.),(1.,1.,0.),(1.,0.,1.)
        self.assertEqual(d.normal(a,b,c),(1.,3.))
        self.assertEqual(d.normal(a,c,b),(1.,-3.))
        self.assertEqual(d.normal(a,b,(1.,0.,.5)),(.5,1.5))

    def test_alternating_diagonals_do_not_trigger(self):
        report=d.parse(capture())
        self.assertFalse(any(report["first"].values()))
        self.assertFalse(any(report["frames"].values()))
        self.assertEqual(report["extrema"]["area_ratio"],1.)
        self.assertAlmostEqual(report["extrema"]["vertex_gap_mm"],10.,places=5)

    def test_transient_single_vertex(self):
        report=d.parse(capture("one"))
        event=report["first"]["vertex_inside"]
        self.assertEqual((event["frame"],event["vertex"]),(41,0))
        self.assertAlmostEqual(event["gap_mm"],-1.,places=5)
        self.assertEqual(report["frames"]["vertex_inside"],1)

    def test_malformed_captures(self):
        good=capture()
        off=good.index(b"\n")+1
        for bad,reason in (
            (capture("index"),"ordered topology"),(capture("pin"),"ordered topology"),
            (capture("nonfinite"),"nonfinite"),(good[:-1],"diagonals"),
            (good[:-1]+b"\x02","diagonals"),(good+b"0","trailing"),
            (good[:off]+b"\x02"+good[off+1:],"clock"),(good[:off+50],"truncated"),
            (b'{"fps":24,'+good[1:],"duplicate")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError,reason):
                d.parse(bad)
