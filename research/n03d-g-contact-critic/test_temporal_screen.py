"""Test-only correction of existing N03D-G false narrow passes (all synthetic)."""
import unittest
from gate import decide, SIDES
from test_gate import fixture
from temporal_screen import inspect


def part(obs):
    return obs['actors'][0]['sides'][SIDES[0]]


def with_z_penetration(pen):
    d=fixture()
    part(d)['samples'][22]['z_m']=-pen
    return d


def with_slide(speed):
    d=fixture()
    s=part(d)['samples']
    s[1]['xy_m']=[speed*s[1]['t_s'],0.0]
    return d


class CorrectedThresholdsAndTypedEvidence(unittest.TestCase):
    def test_numeric_positive_unpromoted(self):
        d=decide(fixture())
        self.assertTrue(d['contact_metrics_pass_narrow'])
        self.assertFalse(d['mvp_accepted'])
        self.assertFalse(d['release_authorized'])

    def test_penetration_just_below_boundary(self):
        self.assertTrue(decide(with_z_penetration(.0099996))['contact_metrics_pass_narrow'])

    def test_penetration_exact_boundary(self):
        self.assertTrue(decide(with_z_penetration(.01))['contact_metrics_pass_narrow'])

    def test_penetration_above_boundary_not_rounded_away(self):
        d=decide(with_z_penetration(.0100004))
        self.assertIn('PENETRATION_GT_10MM',d['fail_reasons'])
        self.assertGreater(d['actors'][0]['numeric']['penetration_m'],.01)

    def test_slide_below_boundary(self):
        self.assertTrue(decide(with_slide(.0799996))['contact_metrics_pass_narrow'])

    def test_slide_exact_boundary(self):
        self.assertTrue(decide(with_slide(.08))['contact_metrics_pass_narrow'])

    def test_slide_above_boundary_not_rounded_away(self):
        d=decide(with_slide(.0800004))
        self.assertIn('NEAR_GROUND_SKATING_GT_0P08_MPS',d['fail_reasons'])
        self.assertGreater(d['actors'][0]['numeric']['max_near_ground_slide_mps'],.08)

    def test_nonboolean_anatomy_string_rejected(self):
        s=fixture();part(s)['anatomical_side_verified']='false'
        self.assertIn('ANATOMICAL_PARTITION_UNVERIFIED',decide(s)['fail_reasons'])

    def test_nonboolean_anatomy_integer_rejected(self):
        s=fixture();part(s)['anatomical_side_verified']=1
        self.assertIn('ANATOMICAL_PARTITION_UNVERIFIED',decide(s)['fail_reasons'])

    def test_nonboolean_rig_string_rejected(self):
        s=fixture();s['post_ik_source_rig_verified']='false'
        self.assertIn('POST_IK_RIG_NOT_VERIFIED',decide(s)['fail_reasons'])

    def test_nonboolean_rig_integer_rejected(self):
        s=fixture();s['post_ik_source_rig_verified']=1
        self.assertIn('POST_IK_RIG_NOT_VERIFIED',decide(s)['fail_reasons'])

    def test_false_rights_source_not_overridden(self):
        s=fixture();s['source_class']='PROTECTED_PERSON'
        with self.assertRaisesRegex(ValueError,'SOURCE_RIGHTS'):
            inspect(s)


class SourceOnlyTemporalScreen(unittest.TestCase):
    def test_synthetic_clock_pass_is_structural_only(self):
        d=inspect(fixture())
        self.assertEqual(d['status'],'PASS_STRUCTURAL_ONLY')
        for k in ('mvp_accepted','release_authorized','physical_gait_accepted',
                  'source_frame_phase_verified','native_shoe_material_support_verified',
                  'subframe_collision_verified','actual_ground_force_verified'):
            self.assertFalse(d[k],k)

    def test_declared24_actual30_rejected(self):
        s=fixture()
        for a in s['actors']:
            for side in SIDES:
                for i,p in enumerate(a['sides'][side]['samples']):p['t_s']=i/30
        self.assertTrue(decide(s)['contact_metrics_pass_narrow'])
        self.assertIn('CLOCK_GRID_NOT_SOURCE_PLAN_24HZ', inspect(s)['source_only_screen_reasons'])

    def test_declared24_actual23p5_rejected(self):
        s=fixture()
        for a in s['actors']:
            for side in SIDES:
                for i,p in enumerate(a['sides'][side]['samples']):p['t_s']=i/23.5
        self.assertIn('CLOCK_GRID_NOT_SOURCE_PLAN_24HZ', inspect(s)['source_only_screen_reasons'])

    def test_transition_teleport_rejected(self):
        s=fixture(); q=part(s)['samples'][72]
        q['xy_m']=[3.,0.];q['z_m']=.2
        self.assertTrue(decide(s)['contact_metrics_pass_narrow'])
        self.assertIn('ALL_PHASE_EDGE_SPEED_GT_SYNTHETIC_SCREEN',inspect(s)['source_only_screen_reasons'])

    def test_combined_teleport_and_truthy_rig_flag_not_masked(self):
        s=fixture();q=part(s)['samples'][72];q['xy_m']=[3.,0.];q['z_m']=.2
        s['post_ik_source_rig_verified']='false'
        d=inspect(s)
        self.assertIn('POST_IK_RIG_NOT_VERIFIED',d['upstream_fail_reasons'])
        self.assertIn('ALL_PHASE_EDGE_SPEED_GT_SYNTHETIC_SCREEN',d['source_only_screen_reasons'])
        self.assertEqual(d['status'],'HOLD_NARROW')

    def test_legitimate_z_only_swing_is_not_xy_teleport(self):
        s=fixture();part(s)['samples'][72]['z_m']=.2
        d=inspect(s)
        self.assertNotIn('ALL_PHASE_EDGE_SPEED_GT_SYNTHETIC_SCREEN',d['source_only_screen_reasons'])

    def test_hover_not_promoted_by_structural_grid(self):
        s=fixture('hover')
        d=inspect(s)
        self.assertEqual(d['status'],'HOLD_NARROW')
        self.assertFalse(d['native_shoe_material_support_verified'])

    def test_centroid_near_ground_not_a_support_witness(self):
        s=fixture()
        for a in s['actors']:
            for side in SIDES:
                for p in a['sides'][side]['samples']:p['z_m']=.0115
        d=inspect(s)
        self.assertEqual(d['status'],'PASS_STRUCTURAL_ONLY')
        self.assertFalse(d['native_shoe_material_support_verified'])

    def test_24hz_positive_samples_cannot_prove_subframe_collision(self):
        d=inspect(fixture())
        self.assertFalse(d['subframe_collision_verified'])

    def test_invalid_synthetic_policy_rejected(self):
        with self.assertRaisesRegex(ValueError,'INVALID_SYNTHETIC_EDGE_SCREEN'):
            inspect(fixture(),max_edge_mps=float('nan'))

    def test_visual_nonboolean_not_accepted(self):
        s=fixture();s['independent_visual_review_passed']='true'
        d=inspect(s)
        self.assertIn('INDEPENDENT_VISUAL_REVIEW_NOT_PASSED',d['upstream_fail_reasons'])

if __name__=='__main__':unittest.main()
