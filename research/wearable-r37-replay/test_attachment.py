"""Portable controls for the attachment replay. No Blender dependency."""
import cmath
import copy
import math
import unittest

import attachment as a


def reference():
    # Separate closed-form fixture via complex rotation in the XZ plane.
    layers = ('intact', 'lift', 'dent')
    faces = [[k, k+u, k+v] for k in (0, 1, 2, 4, 5, 6, 8, 9, 10)
             for u, v in ((1, 5), (5, 4))]
    frames = []
    for frame in range(1, 73):
        phase = cmath.exp(2j*math.pi*(frame-1)/72)

        def transform(x, y, z):
            w = complex(x, z)*cmath.exp(-.3j*phase.imag)
            return [w.real+.04*phase.imag, y+.02*phase.real, w.imag+.8]

        poles = [transform(*(sign*.1*(i == j) for j in range(3)))
                 for i in range(3) for sign in (1, -1)]
        samples = {}
        for case in layers:
            points = []
            for y in (-10, -4, 2, 8):
                for x in (-8, -2, 4, 10):
                    z = .114 if case == 'lift' and frame == 25 else .102
                    if case == 'dent' and frame == 37 and max(abs(y), abs(x)) <= 4:
                        z = .099
                    points.append(transform(x/100, y/100, z))
            samples[case] = dict(xyz_m=points, triangles=copy.deepcopy(faces))
        frames.append(dict(frame=frame, time_s=(frame-1)/24, layers=samples,
                           support=dict(xyz_m=poles, triangles=[])))
    return dict(schema='moving-layer/v1', blender=[0, 0, 0], fps=24, frames=frames)


class AttachmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = reference()

    def test_closed_triangle(self):
        tri = ((0, 0, 0), (1, 0, 0), (0, 1, 0))
        for point, distance in (((.2, .2, 3), 3), ((1, 1, 0), math.sqrt(.5)),
                                ((-3, -4, 0), 5), ((.5, .5, 0), 0)):
            self.assertAlmostEqual(a.triangle_distance(point, *tri), distance)
        with self.assertRaises(ValueError):
            a.triangle_distance((0, 0, 0), tri[0], tri[1], tri[0])

    def test_known_faults(self):
        layers = a.replay(self.raw)['layers']
        self.assertEqual(layers['intact']['faults'], [])
        self.assertAlmostEqual(layers['intact']['min_gap_m'], .002)
        lift, = layers['lift']['faults']
        self.assertTrue(lift['detached'])
        self.assertEqual(lift['frame'], 25)
        self.assertAlmostEqual(lift['anchor_error_m'], .012)
        dent, = layers['dent']['faults']
        self.assertTrue(dent['penetrated'])
        self.assertEqual((dent['frame'], dent['closest_face']), (37, 9))
        self.assertAlmostEqual(dent['gap_m'], -.001)
        self.assertGreater(dent['vertex_gap_m'], .0029)

    def test_reject_stale_or_corrupted(self):
        def patch(field, value):
            data = copy.deepcopy(self.raw)
            node = data
            for key in field[:-1]:
                node = node[key]
            node[field[-1]] = value
            with self.assertRaises(ValueError, msg=str(field)):
                a.replay(data)
        first = ['frames', 0]
        layer = first + ['layers', 'intact']
        patch(['fps'], 25)
        patch(['frames'], self.raw['frames'][:-1])
        patch(first+['frame'], True)
        patch(first+['time_s'], .001)
        patch(first+['support', 'xyz_m', 0, 0], .099)
        patch(layer+['triangles', 0], [1, 0, 5])
        patch(layer+['triangles', 0, 0], False)
        patch(layer+['xyz_m', 2, 0], float('nan'))
        patch(layer+['xyz_m', 3, 0], True)
        patch(layer+['xyz_m', 10, 2], .901)
        patch(['frames', 24, 'layers', 'lift'], self.raw['frames'][24]['layers']['intact'])
        patch(['frames', 36, 'layers', 'dent'], self.raw['frames'][36]['layers']['intact'])
        with self.assertRaises(ValueError):
            a.unique([('a', 1), ('a', 2)])


if __name__ == '__main__':
    unittest.main()
