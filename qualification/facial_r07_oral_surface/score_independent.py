"""Independent stdlib numerical witness for real native lip surfaces.
Reads typed native receipts, not source Blender meshes/producer code.
"""
import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

ACTORS={"lumen":266,"morrow":482}
REQUIRED=("jaw_x_rad","pout_weight","lip_center_vertical_separation_m",
          "lip_vertical_bbox_clearance_proxy_m","upper_lip_world_center_z_m",
          "lower_lip_world_center_z_m")
SAMPLED=(1,12,25,42,48)

def corr(a,b):
 if len(a)!=len(b) or len(a)<3:raise ValueError("TEMPORAL_LENGTH")
 aa=statistics.mean(a);bb=statistics.mean(b)
 d=math.sqrt(sum((x-aa)**2 for x in a)*sum((y-bb)**2 for y in b))
 if d<1e-8:raise ValueError("DEGENERATE_NATIVE_TRACE")
 return sum((x-aa)*(y-bb) for x,y in zip(a,b))/d

def validate(record,actor):
 if record.get("schema")!="scp.r07.native_world_oral_surface_readback.v0":raise ValueError("WRONG_NATIVE_SCHEMA")
 if record.get("rights")!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC":raise ValueError("SOURCE_RIGHTS")
 if record.get("actor")!=actor or record.get("original_head_vertices")!=ACTORS[actor]:raise ValueError("SOURCE_MORPHOLOGY")
 if record.get("frames")!=48 or record.get("fps_num")!=24 or record.get("audio_hz")!=48000:raise ValueError("SOURCE_CLOCK")
 if record.get("source_run")!=48316313753:raise ValueError("WRONG_PUBLIC_SOURCE_RUN")
 if record.get("source_evidence_kind")!="ACTUAL_FRESH_BLENDER_EVALUATED_WORLD_SURFACES":raise ValueError("NOT_ACTUAL_NATIVE_GEOMETRY")
 if record.get("status")!="NATIVE_ORAL_PROXY_OBSERVED_ANATOMY_UNVERIFIED":raise ValueError("FALSE_PHYSICAL_PASS")
 if record.get("source_script_sha256")!=hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest():
  raise ValueError("SOURCE_SCRIPT_SHA")
 if not set(record.get("unverified",[]))>={"REAL_TISSUE_AND_TMJ_MORPHOLOGY","ANATOMICAL_SEAL_OR_PHYSICAL_ORAL_APERTURE"}:
  raise ValueError("UNSUPPORTED_SCIENTIFIC_ACCEPTANCE")
 rows=record.get("rows",[])
 if len(rows)!=48:raise ValueError("MISSING_SOURCE_FRAMES")
 for i,r in enumerate(rows):
  if r.get("frame")!=i+1 or r.get("source_sample")!=i*2000:raise ValueError("SOURCE_CLOCK_SEQUENCE")
  if not all(name in r and isinstance(r[name],(int,float)) and math.isfinite(r[name]) for name in REQUIRED):
   raise ValueError("NONFINITE_OR_MISSING_MESH_MEASUREMENT")
  if abs(r["upper_lip_world_center_z_m"]-r["lower_lip_world_center_z_m"]-r["lip_center_vertical_separation_m"])>1e-8:
   raise ValueError("GEOMETRY_INTERNAL_INCONSISTENCY")
  if not(-.2<r["pout_weight"]<1.2) or not(-math.pi<r["jaw_x_rad"]<math.pi):
   raise ValueError("IMPOSSIBLE_RIG_CONTROL")
  if r["frame"] in SAMPLED:
   if not isinstance(r.get("upper_lower_surface_triangle_intersection_pairs"),int) or r["upper_lower_surface_triangle_intersection_pairs"]<0:
    raise ValueError("MISSING_COLLISION_PROBE")
   if r.get("sampled_surface_distance_is_not_signed") is not True:
    raise ValueError("MISREPRESENTED_SURFACE_DISTANCE")
   if r.get("closest_world_vertex_pair_m",-1)<0:raise ValueError("INVALID_VERTEX_GAP")
 return rows

def audit(record,actor):
 rows=validate(record,actor)
 rest,pout,yawn,wake,late=(rows[f-1] for f in SAMPLED)
 base=rest["lip_vertical_bbox_clearance_proxy_m"]
 gap_yawn=yawn["lip_vertical_bbox_clearance_proxy_m"]
 change=gap_yawn-base
 # Only an authored source-relative mechanical fidelity threshold, NOT a
 # published normative human jaw or sleep physiology reference.
 if change<.035:raise ValueError("YAWN_PROXY_MOUTH_APERTURE_NOT_CHANGED")
 if not pout["pout_weight"]>.80 or not yawn["pout_weight"]<.02:
  raise ValueError("POUT_SHAPE_KEY_WRONG_PHASE")
 if not yawn["jaw_x_rad"]>rest["jaw_x_rad"]+.22:raise ValueError("JAW_ACTUATOR_DID_NOT_OPEN")
 if abs(wake["lip_vertical_bbox_clearance_proxy_m"]-base)>.025:
  raise ValueError("WAKE_MOUTH_PROXY_NOT_RECOVERED")
 temporal_correlation=corr([x["jaw_x_rad"] for x in rows],[x["lip_vertical_bbox_clearance_proxy_m"] for x in rows])
 if temporal_correlation<.85:raise ValueError("JAW_ANGLE_NOT_GEOMETRIC_APERTURE")
 collisions={str(f):rows[f-1]["upper_lower_surface_triangle_intersection_pairs"] for f in SAMPLED}
 any_intersection=any(n>0 for n in collisions.values())
 return {
  "actor":actor,"head_vertices":record["original_head_vertices"],
  "baseline_vertical_bbox_gap_m":round(base,9),
  "yawn_proxy_vertical_bbox_gap_m":round(gap_yawn,9),
  "increase_in_source_native_gap_m":round(change,9),
  "pout_weight_at_frame12":round(pout["pout_weight"],6),
  "native_jaw_angle_at_frame25_rad":round(yawn["jaw_x_rad"],6),
  "jaw_vs_lip_gap_pearson":round(temporal_correlation,6),
  "sampled_lip_surface_triangle_intersections":collisions,
  "sampled_mesh_intersection_diagnostic":("SAMPLED_SURFACES_CROSS" if any_intersection else "NO_SAMPLED_SURFACE_CROSSING"),
  "true_human_mouth_aperture":"UNKNOWN",
  "biological_yawn_or_sleep":"UNKNOWN"
 }

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--root",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 a=parser.parse_args()
 if a.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 docs={actor:json.loads((a.root/(actor+"_native_oral.json")).read_text()) for actor in ACTORS}
 scored={actor:audit(docs[actor],actor) for actor in ACTORS}
 # Cross-morph control recipe is frozen; numeric geometry may differ.
 for key in ("jaw_x_rad","pout_weight"):
  a0=[row[key] for row in docs["lumen"]["rows"]]
  a1=[row[key] for row in docs["morrow"]["rows"]]
  if max(abs(x-y) for x,y in zip(a0,a1))>1e-9:raise ValueError("MORPHOLOGY_SPECIFIC_CONTROL_RETUNING")
 sampled_intersection_red=any(v["sampled_mesh_intersection_diagnostic"]=="SAMPLED_SURFACES_CROSS" for v in scored.values())
 result={
  "schema":"scp.r07.independent_native_oral_surface_critic.v0",
  "status":"NATIVE_READBACK_VERIFIED_WITH_SAMPLED_GEOMETRY_HARD_RED" if sampled_intersection_red else "NATIVE_READBACK_VERIFIED_ANATOMY_HOLD",
  "sampled_geometry_verdict":"HARD_RED_LIP_SURFACE_TRIANGLE_INTERSECTIONS" if sampled_intersection_red else "UNKNOWN_INTERFRAME_AND_PHYSICAL_VALIDITY",
  "source_public_run":48316313753,
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor_source_readback_sha256":{actor:hashlib.sha256((a.root/(actor+"_native_oral.json")).read_bytes()).hexdigest() for actor in ACTORS},
  "actors":scored,
  "acceptance_constraints":["ONLY_EVALUATED_NATIVE_WORLD_GEOMETRY","FINITE_ALL_48_FRAMES",
     "FACTORIAL_TWO_MORPH_SAME_CONTROLS","EXPLICIT_ABSTAIN_ON_BIOLOGY"],
  "held":["NOT_TRUE_HUMAN_MOUTH_APERTURE","NOT_REAL_TONGUE_LARYNX_AIRWAY",
     "NOT_REAL_YAWN_OR_SLEEP_PHYSIOLOGY","NO_CONTINUOUS_COLLISION_CERTIFICATE",
     "NOT_TRAINED_INVERSE_OR_PERCEPTUAL_MODEL","NO_REAL_IDENTITY"]
 }
 a.out.write_text(json.dumps(result,indent=2)+"\n")
 print("R07_INDEPENDENT_NATIVE_ORAL_APERTURE_PROXY_PASS",[(k,v["increase_in_source_native_gap_m"]) for k,v in scored.items()])
if __name__=="__main__":main()
