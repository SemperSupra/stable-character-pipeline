"""Hostile source-only test doubles; not actual Blender geometry evidence."""
import copy
import math
import unittest
from score_jaw_doe import review_record,pareto,DOSES

def test_double(actor="lumen"):
 return {
  "schema":"scp.r07.one_factor_original_pout_native_interventions.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor":actor,"source_actor_head_vertices":{"lumen":266,"morrow":482}[actor],
  "source_original_run":48316313753,"frozen_pose_sample":22000,
  "controlled_variable":"JAW_X_ROTATION_AT_POUT_FRAME12_ONLY",
  "doses_rad":list(DOSES),"original_collision_pairs":58,
  "interventions":[{
   "source_frame":12,"source_sample":22000,"jaw_angle_increment_rad":d,
   "evaluated_native_jaw_x_rad":.03+d,
   "unchanged_pout_shape_key":1.0,
   "upper_lower_triangle_intersection_pairs":[58,42,10,0,0][i],
   "lip_vertical_bbox_clearance_proxy_m":[-.016,-.004,.012,.025,.037][i],
   "nearest_vertex_pair_m":.001+i*.01,
   "trial_status":"RESEARCH_ONLY_NO_PRODUCTION_ACCEPTANCE"
  } for i,d in enumerate(DOSES)],
  "source_scene_was_never_saved":True,
  "physical_anatomy_or_contact_acceptance":"HOLD",
  "candidate_disposition":"PROPOSED_ONLY_NOT_AUTOMATICALLY_APPLIED"
 }

class AdversarialCausalSourceTests(unittest.TestCase):
 def test_original_red_unchanged_in_test_double(self):
  self.assertEqual(review_record(test_double(),"lumen")[0]["intersections"],58)
 def test_automatic_promotion_is_denied(self):
  x=test_double();x["candidate_disposition"]="ACCEPTED"
  with self.assertRaisesRegex(ValueError,"SILENT_TREATMENT_PROMOTION"):review_record(x,"lumen")
 def test_false_anatomy_claim_denied(self):
  x=test_double();x["physical_anatomy_or_contact_acceptance"]="PASS"
  with self.assertRaisesRegex(ValueError,"UNSUPPORTED_PHYSICAL_ACCEPTANCE"):review_record(x,"lumen")
 def test_original_collision_red_erasure_denied(self):
  x=test_double();x["interventions"][0]["upper_lower_triangle_intersection_pairs"]=0
  with self.assertRaisesRegex(ValueError,"ORIGINAL_GEOMETRY_HARD_RED_ERASED"):review_record(x,"lumen")
 def test_missing_source_negative_gap_denied(self):
  x=test_double();x["interventions"][0]["lip_vertical_bbox_clearance_proxy_m"]=.001
  with self.assertRaisesRegex(ValueError,"ORIGINAL_NEGATIVE_CLEARANCE_NOT_RECORDED"):review_record(x,"lumen")
 def test_morphology_actor_source_binding(self):
  with self.assertRaisesRegex(ValueError,"ACTOR_GEOMETRY_DRIFT"):review_record(test_double("lumen"),"morrow")
 def test_jaw_and_lip_control_separation(self):
  x=test_double();x["interventions"][2]["unchanged_pout_shape_key"]=0.5
  with self.assertRaisesRegex(ValueError,"POUT_CHANGED_DURING_DOE"):review_record(x,"lumen")
 def test_nan_or_reordered_dose_denied(self):
  x=test_double();x["interventions"][2]["lip_vertical_bbox_clearance_proxy_m"]=math.nan
  with self.assertRaisesRegex(ValueError,"NONFINITE_CONTACT_WITNESS"):review_record(x,"lumen")
  x=test_double();x["doses_rad"][1]=0.1
  with self.assertRaisesRegex(ValueError,"DOSE_REGISTRY_DRIFT"):review_record(x,"lumen")
 def test_no_blend_write_or_ambient_source_change(self):
  x=test_double();x["source_scene_was_never_saved"]=False
  with self.assertRaisesRegex(ValueError,"SOURCE_IMMUTABILITY_UNPROVEN"):review_record(x,"lumen")
 def test_multiobjective_pareto_compares_all_dimensions(self):
  rows=review_record(test_double(),"lumen")
  ranks=pareto(rows)
  self.assertEqual(len(ranks),5)
  self.assertTrue(all(0<=idx<5 for r in ranks for idx in r["dominated_by_dose_indices"]))

if __name__=="__main__":unittest.main()
