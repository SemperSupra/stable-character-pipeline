"""R07 one-factor native Blender jaw-angle perturbation at the original 48k pout pose.

Counterfactual only, never save or mutate source .blend or the authored control curve.
Measures actual evaluated world lip surfaces, BVH crossings, and geometric tradeoffs.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import bpy
from readback_native import ACTORS, SOURCE, surface, overlap_and_min_vertex_gap, sha

DELTAS=(0.0,0.025,0.050,0.075,0.100)
FRAME=12
SAMPLE=(FRAME-1)*2000

def run(actor,scene_path,manifest_path,baseline_path):
 if actor not in ACTORS:raise ValueError("ACTOR_UNSUPPORTED")
 manifest=json.loads(manifest_path.read_text())
 baseline=json.loads(baseline_path.read_text())
 scene_sha=sha(scene_path.read_bytes())
 if manifest["actor"]!=actor or baseline["actor"]!=actor:
  raise ValueError("ORIGINAL_ACTOR_BINDING")
 if manifest["rights"]!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC" or baseline["rights"]!=manifest["rights"]:
  raise ValueError("RIGHTS_NOT_ADMITTED")
 if manifest["script_source_sha256"]!=sha(SOURCE) or baseline["source_script_sha256"]!=sha(SOURCE):
  raise ValueError("SOURCE_PROVENANCE")
 if baseline["original_blend_sha256"]!=scene_sha:
  raise ValueError("FROZEN_BLENDER_SOURCE_CHANGED")
 if baseline["source_manifest_sha256"]!=sha(manifest_path.read_bytes()):
  raise ValueError("FROZEN_SOURCE_MANIFEST_CHANGED")
 old=baseline["rows"][FRAME-1]
 if old["frame"]!=FRAME or old["source_sample"]!=SAMPLE or old["upper_lower_surface_triangle_intersection_pairs"]<1:
  raise ValueError("HISTORICAL_ORIGINAL_RED_NOT_PRESENT")
 bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)
 scene=bpy.context.scene
 scene.frame_set(FRAME)
 rig=bpy.data.objects["R06_HeadArmature"]
 upper=bpy.data.objects["R06_UpperLip"]
 lower=bpy.data.objects["R06_LowerLip"]
 original_angle=rig.pose.bones["jaw"].rotation_euler.x
 original_pout=upper.data.shape_keys.key_blocks["Pout"].value
 if abs(original_angle-old["jaw_x_rad"])>1e-7 or abs(original_pout-1.0)>1e-6:
  raise ValueError("ORIGINAL_POSE_NOT_REPLAYED")
 rows=[]
 for delta in DELTAS:
  # Source scene is loaded fresh on each job. This is only an in-memory
  # single-control intervention; no keyframe write, .blend save or morph edit.
  rig.pose.bones["jaw"].rotation_euler.x=original_angle+delta
  bpy.context.view_layer.update()
  deps=bpy.context.evaluated_depsgraph_get()
  upper_mesh=surface(upper,deps)
  lower_mesh=surface(lower,deps)
  count,nearest=overlap_and_min_vertex_gap(upper_mesh,lower_mesh)
  gap=min(v.z for v in upper_mesh[0])-max(v.z for v in lower_mesh[0])
  jaw_actual=rig.pose.bones["jaw"].rotation_euler.x
  pout_actual=upper.data.shape_keys.key_blocks["Pout"].value
  if not all(math.isfinite(x) for x in (count,nearest,gap,jaw_actual,pout_actual)):
   raise ValueError("NONFINITE_NATIVE_INTERVENTION")
  if abs(jaw_actual-(original_angle+delta))>1e-7 or abs(pout_actual-original_pout)>1e-7:
   raise ValueError("DOSE_CHANGED_OTHER_CONTROL")
  rows.append({
    "source_frame":FRAME,"source_sample":SAMPLE,
    "jaw_angle_increment_rad":delta,"evaluated_native_jaw_x_rad":jaw_actual,
    "unchanged_pout_shape_key":pout_actual,
    "upper_lower_triangle_intersection_pairs":count,
    "lip_vertical_bbox_clearance_proxy_m":gap,
    "nearest_vertex_pair_m":nearest,
    "trial_status":"RESEARCH_ONLY_NO_PRODUCTION_ACCEPTANCE"})
 if rows[0]["upper_lower_triangle_intersection_pairs"]!=old["upper_lower_surface_triangle_intersection_pairs"]:
  raise ValueError("SOURCE_RED_INTERSECTION_NOT_REPRODUCED")
 if abs(rows[0]["lip_vertical_bbox_clearance_proxy_m"]-old["lip_vertical_bbox_clearance_proxy_m"])>1e-6:
  raise ValueError("SOURCE_RED_GAP_NOT_REPRODUCED")
 if abs(rows[0]["nearest_vertex_pair_m"]-old["closest_world_vertex_pair_m"])>1e-6:
  raise ValueError("SOURCE_RED_VERTEX_NOT_REPRODUCED")
 return {
  "schema":"scp.r07.one_factor_original_pout_native_interventions.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor":actor,"source_actor_head_vertices":manifest["head_mesh_vertices"],
  "source_original_run":48316313753,"source_original_blend_sha256":scene_sha,
  "original_native_readback_sha256":sha(baseline_path.read_bytes()),
  "source_script_sha256":sha(SOURCE),
  "frozen_pose_sample":SAMPLE,
  "controlled_variable":"JAW_X_ROTATION_AT_POUT_FRAME12_ONLY",
  "doses_rad":list(DELTAS),"original_collision_pairs":rows[0]["upper_lower_triangle_intersection_pairs"],
  "interventions":rows,
  "source_scene_was_never_saved":True,
  "physical_anatomy_or_contact_acceptance":"HOLD",
  "candidate_disposition":"PROPOSED_ONLY_NOT_AUTOMATICALLY_APPLIED"
 }

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--actor",required=True,choices=sorted(ACTORS))
 parser.add_argument("--blend",type=Path,required=True)
 parser.add_argument("--manifest",type=Path,required=True)
 parser.add_argument("--baseline",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 args=parser.parse_args()
 if args.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 r=run(args.actor,args.blend,args.manifest,args.baseline)
 args.out.write_text(json.dumps(r,indent=2)+"\n")
 print("R07_POUT_JAW_ONE_FACTOR_NATIVE_DOE",args.actor,
       [(v["jaw_angle_increment_rad"],v["upper_lower_triangle_intersection_pairs"])
        for v in r["interventions"]])
