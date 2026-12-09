"""Independent stdlib reasoning critic for R07 one-factor native jaw-angle DOE.
Does not read or modify Blender, actor meshes, author controls or other projects.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

ACTORS={"lumen":266,"morrow":482}
DOSES=(0.0,0.025,0.050,0.075,0.100)
SAMPLE=22000

def review_record(rec,actor):
 if rec.get("schema")!="scp.r07.one_factor_original_pout_native_interventions.v0":
  raise ValueError("SCHEMA_DRIFT")
 if rec.get("rights")!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC":
  raise ValueError("UNAPPROVED_SOURCE")
 if rec.get("actor")!=actor or rec.get("source_actor_head_vertices")!=ACTORS[actor]:
  raise ValueError("ACTOR_GEOMETRY_DRIFT")
 if rec.get("source_original_run")!=48316313753 or rec.get("frozen_pose_sample")!=SAMPLE:
  raise ValueError("WRONG_SOURCE_TIMELINE")
 if rec.get("controlled_variable")!="JAW_X_ROTATION_AT_POUT_FRAME12_ONLY":
  raise ValueError("EXPERIMENT_SCOPE_DRIFT")
 if rec.get("source_scene_was_never_saved") is not True:
  raise ValueError("SOURCE_IMMUTABILITY_UNPROVEN")
 if rec.get("physical_anatomy_or_contact_acceptance")!="HOLD":
  raise ValueError("UNSUPPORTED_PHYSICAL_ACCEPTANCE")
 if rec.get("candidate_disposition")!="PROPOSED_ONLY_NOT_AUTOMATICALLY_APPLIED":
  raise ValueError("SILENT_TREATMENT_PROMOTION")
 if rec.get("doses_rad")!=list(DOSES):
  raise ValueError("DOSE_REGISTRY_DRIFT")
 rows=rec.get("interventions",[])
 if len(rows)!=len(DOSES):raise ValueError("DOSE_CARDINALITY")
 base_angle=rows[0].get("evaluated_native_jaw_x_rad")
 if not isinstance(base_angle,(int,float)) or not math.isfinite(base_angle):raise ValueError("BASE_POSE_NONFINITE")
 vals=[]
 for i,(delta,row) in enumerate(zip(DOSES,rows)):
  if row.get("source_frame")!=12 or row.get("source_sample")!=SAMPLE:raise ValueError("SOURCE_POSE_MISMATCH")
  if abs(row.get("jaw_angle_increment_rad",-100)-delta)>1e-10:raise ValueError("DOSE_NOT_MATCHED")
  if not math.isfinite(row.get("evaluated_native_jaw_x_rad",float("nan"))):raise ValueError("POSE_NONFINITE")
  if abs(row["evaluated_native_jaw_x_rad"]-base_angle-delta)>1e-6:raise ValueError("INTERVENTION_CROSS_TALKS")
  if abs(row.get("unchanged_pout_shape_key",-100)-1.0)>1e-6:raise ValueError("POUT_CHANGED_DURING_DOE")
  intersections=row.get("upper_lower_triangle_intersection_pairs")
  if not isinstance(intersections,int) or intersections<0:raise ValueError("INVALID_TRIANGLE_WITNESS")
  gap=row.get("lip_vertical_bbox_clearance_proxy_m")
  nearest=row.get("nearest_vertex_pair_m")
  if not isinstance(gap,(int,float)) or not isinstance(nearest,(int,float)) or not math.isfinite(gap) or not math.isfinite(nearest) or nearest<0:
   raise ValueError("NONFINITE_CONTACT_WITNESS")
  if row.get("trial_status")!="RESEARCH_ONLY_NO_PRODUCTION_ACCEPTANCE":raise ValueError("FALSE_TRIAL_ACCEPTANCE")
  vals.append({"dose_rad":delta,"intersections":intersections,"bbox_gap_m":gap,
               "nearest_vertex_pair_m":nearest,"negative_bbox_gap_penalty_m":max(0,-gap)})
 if vals[0]["intersections"]!=rec["original_collision_pairs"] or vals[0]["intersections"]==0:
  raise ValueError("ORIGINAL_GEOMETRY_HARD_RED_ERASED")
 if vals[0]["bbox_gap_m"]>=0:
  raise ValueError("ORIGINAL_NEGATIVE_CLEARANCE_NOT_RECORDED")
 # Zero source mutation; improvements on native geometry remain counterfactual
 # hypotheses and cannot become anatomical/physical validity or action authority.
 return vals

def pareto(rows):
 result=[]
 for i,a in enumerate(rows):
  va=(a["intersections"],a["dose_rad"],a["negative_bbox_gap_penalty_m"])
  dominates=[]
  for j,b in enumerate(rows):
   if j==i:continue
   vb=(b["intersections"],b["dose_rad"],b["negative_bbox_gap_penalty_m"])
   if all(y<=x for x,y in zip(va,vb)) and any(y<x for x,y in zip(va,vb)):
    dominates.append(j)
  result.append({"dose_rad":a["dose_rad"],"dominated_by_dose_indices":dominates})
 return result

def audit(root):
 raw={}
 docs={}
 for actor in ACTORS:
  p=root/(actor+"_jaw_doe.json")
  data=p.read_bytes()
  raw[actor]=hashlib.sha256(data).hexdigest()
  docs[actor]=json.loads(data)
 vals={actor:review_record(docs[actor],actor) for actor in ACTORS}
 original={actor:x[0]["intersections"] for actor,x in vals.items()}
 replays={}
 for actor,rows in vals.items():
  best_intersections=min(x["intersections"] for x in rows)
  any_remaining=any(x["intersections"]>0 for x in rows)
  counts=[x["intersections"] for x in rows]
  replays[actor]={
   "source_head_vertices":ACTORS[actor],
   "original_sampled_collision_pairs":original[actor],
   "dose_to_triangle_intersection_count":[{"dose_rad":x["dose_rad"],"pairs":x["intersections"],"gap_m":round(x["bbox_gap_m"],9)} for x in rows],
   "best_sampled_intersection_pairs_not_promoted":best_intersections,
   "first_sampled_zero_crossing_and_nonnegative_bbox_dose_rad":next((x["dose_rad"] for x in rows if x["intersections"]==0 and x["bbox_gap_m"]>=0),None),
   "treatments_showing_strict_intersection_reduction":sum(x["intersections"]<original[actor] for x in rows[1:]),
   "source_only_pareto_screen":pareto(rows),
   "source_physical_status":"HARD_RED_ORIGINAL_POUT_SURFACES_INTERSECT"
  }
 # This experiment changes one actuator, not scene morphology. Compare observed
 # response, report differences rather than silently treating equal as correct.
 cross=[abs(a["intersections"]-b["intersections"]) for a,b in zip(vals["lumen"],vals["morrow"])]
 return {
  "schema":"scp.r07.independent_jaw_dose_reasoning_critic.v0",
  "status":"SOURCE_ORIGINAL_GEOMETRY_HARD_RED_PRESERVED_COUNTERFACTUALS_UNPROMOTED",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "source_run":48316313753,
  "input_receipt_sha256":raw,
  "factor":"JAW_X_AT_SOURCE_FRAME12",
  "dose_grid_rad":list(DOSES),
  "frozen_source_actor_controls":True,
  "actor_variants":replays,
  "max_cross_morph_triangle_pair_difference":max(cross),
  "repaired_source_automatically":False,
  "no_fabricated_contact_acceptance":True,
  "unverified":["TRUE_POUT_BIOMECHANICS","SPEECH_OR_SWALLOWING","CONTINUOUS_TIME_LIP_CONTACT",
                "ANATOMICAL_SKIN_TMJ_TONGUE_LARYNX","EFFECT_ON_FULL_48_FRAME_VIDEO","OWNER_TREATMENT_SELECTION"]
 }

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--root",required=True,type=Path)
 parser.add_argument("--out",required=True,type=Path)
 args=parser.parse_args()
 if args.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 r=audit(args.root)
 args.out.write_text(json.dumps(r,indent=2)+"\n")
 print("R07_POUT_DOE_INDEPENDENT_RED_PRESERVED",
       [(k,v["original_sampled_collision_pairs"],v["best_sampled_intersection_pairs_not_promoted"]) for k,v in r["actor_variants"].items()])
