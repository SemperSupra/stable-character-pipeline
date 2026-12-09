"""Independent stdlib hostile controls. Test doubles are NOT Blender/source evidence."""
import copy
import hashlib
import math
import unittest
from score_independent import audit,validate

def fabricated(actor="lumen"):
 rows=[]
 for frame in range(1,49):
  y=max(0.0,1.0-abs(frame-25)/10.0)
  jaw=.065+.31*y
  lip_gap=.02+.15*y
  row={
   "frame":frame,"source_sample":(frame-1)*2000,"jaw_x_rad":jaw,
   "pout_weight":1.0 if frame==12 else 0.0,
   "upper_lip_world_center_z_m":1.5+lip_gap,
   "lower_lip_world_center_z_m":1.5,
   "lip_center_vertical_separation_m":lip_gap,
   "lip_vertical_bbox_clearance_proxy_m":lip_gap}
  if frame in (1,12,25,42,48):
   row.update({
    "upper_lower_surface_triangle_intersection_pairs":0,
    "closest_world_vertex_pair_m":.01,
    "sampled_surface_distance_is_not_signed":True,
    "source_geom_vertices":[194,194],"source_geom_triangles":[384,384]})
  rows.append(row)
 return {
  "schema":"scp.r07.native_world_oral_surface_readback.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor":actor,"frames":48,"fps_num":24,"audio_hz":48000,"source_run":48316313753,
  "source_script_sha256":hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest(),
  "original_head_vertices":{"lumen":266,"morrow":482}[actor],
  "status":"NATIVE_ORAL_PROXY_OBSERVED_ANATOMY_UNVERIFIED",
  "source_evidence_kind":"ACTUAL_FRESH_BLENDER_EVALUATED_WORLD_SURFACES",
  "unverified":["REAL_TISSUE_AND_TMJ_MORPHOLOGY","ANATOMICAL_SEAL_OR_PHYSICAL_ORAL_APERTURE"],
  "rows":rows
 }

class AdversarialGeometryUnitTests(unittest.TestCase):
 def test_deterministic_test_double_math_is_only_a_shape_control(self):
  self.assertGreater(audit(fabricated(),"lumen")["increase_in_source_native_gap_m"],.12)
 def test_unauthorized_biological_acceptance_rejected(self):
  p=fabricated();p["status"]="ANATOMICALLY_VALID"
  with self.assertRaisesRegex(ValueError,"FALSE_PHYSICAL_PASS"):validate(p,"lumen")
 def test_missing_source_or_wrong_48k_clock_denied(self):
  p=fabricated();p["audio_hz"]=44100
  with self.assertRaisesRegex(ValueError,"SOURCE_CLOCK"):validate(p,"lumen")
 def test_missing_frame_or_out_of_order_denied(self):
  p=fabricated();p["rows"][24]["frame"]=26
  with self.assertRaisesRegex(ValueError,"SOURCE_CLOCK_SEQUENCE"):validate(p,"lumen")
 def test_nonfinite_geometry_denied(self):
  p=fabricated();p["rows"][2]["lip_vertical_bbox_clearance_proxy_m"]=math.nan
  with self.assertRaisesRegex(ValueError,"NONFINITE"):validate(p,"lumen")
 def test_no_jaw_motion_produces_a_hard_mechanical_red(self):
  p=fabricated()
  for r in p["rows"]:
   r["jaw_x_rad"]=.065
   r["upper_lip_world_center_z_m"]=1.52
   r["lip_center_vertical_separation_m"]=.02
   r["lip_vertical_bbox_clearance_proxy_m"]=.02
  with self.assertRaisesRegex(ValueError,"YAWN_PROXY_MOUTH_APERTURE_NOT_CHANGED"):audit(p,"lumen")
 def test_wrong_actor_shape_denied(self):
  with self.assertRaisesRegex(ValueError,"SOURCE_MORPHOLOGY"):validate(fabricated("lumen"),"morrow")
 def test_missing_actual_surface_collision_probe_denied(self):
  p=fabricated();del p["rows"][24]["upper_lower_surface_triangle_intersection_pairs"]
  with self.assertRaisesRegex(ValueError,"MISSING_COLLISION_PROBE"):validate(p,"lumen")

if __name__=="__main__":unittest.main()
