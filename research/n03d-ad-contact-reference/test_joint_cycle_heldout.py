"""Joint periodic hip/foot and fixed-pole planar composition diagnostic only."""
import math
import unittest
from reference import assess, synthetic, ik2
from test_cycle_clock_heldout import sample
from test_fixed_pole_heldout import positive_pole, reflected, signed_bend


def joint_pose(i, counts, step, foot, height):
    state, (heel, toe) = sample(i, counts, step, foot)
    # Synthetic translating hip; not a calibrated pelvis or ankle model.
    hip = (step*(i/sum(counts)-.3), height)
    knee = ik2(hip, heel)
    return dict(state=state, hip_xy_m=hip, heel_xy_m=heel,
                toe_xy_m=toe, knee_xy_m=knee)


class JointCycleHeldout(unittest.TestCase):
    def test_original_root_wrap_negative(self):
        doc = synthetic()
        self.assertEqual(assess(doc)['reference_result'], 'PASS_NARROW')
        first, last = (r['hip_xy_m'] for r in (doc['rows'][0], doc['rows'][-1]))
        # If the existing hip track is repeated with the corrected foot step,
        # the wrap edge is much larger than its ordinary frame edge.
        ordinary = math.dist(first, doc['rows'][1]['hip_xy_m'])
        wrap = math.dist(last, (first[0]+.65, first[1]))
        self.assertGreater(wrap, 90*ordinary)
        print(f'original hip repeat negative: ordinary={ordinary*60:.9f} m/s wrap={wrap*60:.9f} m/s')

    def test_composed_dense_fixed_pole(self):
        margin = float('inf')
        bend = float('inf')
        max_translation_error = 0.
        for counts in ((12,12,12,24),(9,15,12,24),(15,9,15,21)):
            for step in (.48,.65,.82):
                for foot in (.16,.2,.26):
                    for height in (.70,.75,.80):
                        for j in range(600):
                            i = j/10
                            r = joint_pose(i, counts, step, foot, height)
                            n = joint_pose(i+60, counts, step, foot, height)
                            h,a,k,t = (r[key] for key in ('hip_xy_m','heel_xy_m','knee_xy_m','toe_xy_m'))
                            self.assertTrue(positive_pole(r))
                            self.assertAlmostEqual(math.dist(h,k),.45,8)
                            self.assertAlmostEqual(math.dist(k,a),.45,8)
                            self.assertAlmostEqual(math.dist(a,t),foot,12)
                            self.assertGreaterEqual(min(a[1],t[1]),-1e-12)
                            margin=min(margin,.9-math.dist(h,a))
                            bend=min(bend,signed_bend(r))
                            for key in ('hip_xy_m','heel_xy_m','toe_xy_m','knee_xy_m'):
                                x,y=r[key]
                                error=math.dist(n[key],(x+step,y))
                                max_translation_error=max(max_translation_error,error)
                                self.assertLess(error,1e-8)
                            self.assertEqual(r['state'],n['state'])
        print(f'joint cells=81 samples=48600 min_reach_margin={margin:.9f} min_signed_bend={bend:.9f} max_translation_error={max_translation_error:.9g}')

    def test_nominal_assessor_and_negatives(self):
        doc=synthetic()
        for i,row in enumerate(doc['rows']):
            p=joint_pose(i,(12,12,12,24),.65,.2,.75)
            row.update({k:list(v) if isinstance(v,tuple) else v for k,v in p.items()})
        result=assess(doc)
        self.assertEqual(result['reference_result'],'PASS_NARROW',result)
        self.assertFalse(result['mvp_accepted'])
        row=doc['rows'][18]
        row['knee_xy_m']=reflected(row)
        self.assertFalse(positive_pole(row))
        self.assertEqual(assess(doc)['reference_result'],'PASS_NARROW')
        with self.assertRaisesRegex(ValueError,'UNREACHABLE'):
            joint_pose(0,(12,12,12,24),.65,.2,.95)
        print('nominal joint assessor',result)


if __name__ == '__main__':
    unittest.main()
