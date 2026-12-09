"""Independent stdlib+FFmpeg auditor for ACTUAL R09 localized lip shape-key
four-dose x 48-frame native Blender evidence, pinned original source, and
source-blind H264 observations. Does not import producer Blender/BVH code.
"""
import argparse,hashlib,json,math,statistics,struct,subprocess
from pathlib import Path
RIGHTS="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
GRID=(0.0,0.012,0.024,0.036)
ACTORS={"lumen":266,"morrow":482}
SOURCE_SHA={
 "lumen":{"blend":"193b5da782c2586667d32c36a31ebab10b7ebabeded986c690bbcf53a876a498",
          "manifest":"a7b8404760b939ba0a0e343bcfb3b9b055ed011309f893a84a2a92bec4df3d49",
          "video":"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817"},
 "morrow":{"blend":"e278fc14ff4f42cde7eb194c62e8808e91a837e26311e6fabd77ddb89267ca8b",
           "manifest":"2aeb1f62a5b36e347aee9aa5251a4437441139de65d339f57135a7991354d4fc",
           "video":"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af"}
}
SCRIPT_SHA=hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def valid_video(path):
 probe=json.loads(subprocess.check_output([
 "ffprobe","-v","error","-select_streams","v:0","-count_frames",
 "-show_entries","stream=codec_name,nb_read_frames,r_frame_rate,width,height",
 "-of","json",str(path)],timeout=35))["streams"][0]
 if probe["codec_name"]!="h264" or probe["r_frame_rate"]!="24/1" or int(probe["nb_read_frames"])!=48 or probe["width"]!=256 or probe["height"]!=256:
  raise ValueError("ACTUAL_H264_CAMERA_CLOCK")
 rgb=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(path),
  "-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
 stride=256*256*3
 if len(rgb)!=48*stride:raise ValueError("NOT_48_ACTUAL_H264_FRAMES")
 frames=[rgb[i*stride:(i+1)*stride] for i in range(48)]
 distinct=len({hashlib.sha256(f).digest() for f in frames})
 if distinct<12:raise ValueError("FROZEN_DERIVED_VIDEO")
 return frames,distinct
def audit_actor(actor,root):
 original=root/"original"/actor
 derived=root/"native"/actor
 observed=root/"visual"/actor
 pathmap={
 "source_blend":original/("r06_"+actor+"_native.blend"),
 "source_manifest":original/"r06_native_manifest.json",
 "source_video":original/("r06_"+actor+"_animation.mp4"),
 "native_receipt":derived/"r09_local_lip_native_receipt.json",
 "derived_blend":derived/("r09_"+actor+"_derived_lowerlip_024.blend"),
 "derived_glb":derived/("r09_"+actor+"_derived_lowerlip_024.glb"),
 "derived_video":derived/("r09_"+actor+"_derived_lowerlip_024.mp4"),
 "visual":observed/("r09_"+actor+"_derived_video_only.json")
 }
 for name,p in pathmap.items():
  if not p.is_file():raise ValueError("MISSING_SOURCE_OR_DERIVED_"+name)
 for name,expected in SOURCE_SHA[actor].items():
  fname={"blend":"source_blend","manifest":"source_manifest","video":"source_video"}[name]
  if sha(pathmap[fname])!=expected:raise ValueError("ORIGINAL_PUBLIC_CAS_DRIFT_"+name)
 orig=json.loads(pathmap["source_manifest"].read_text())
 rec=json.loads(pathmap["native_receipt"].read_text())
 visual=json.loads(pathmap["visual"].read_text())
 if orig["actor"]!=actor or orig["head_mesh_vertices"]!=ACTORS[actor] or orig["script_source_sha256"]!=SCRIPT_SHA or orig["rights"]!=RIGHTS:
  raise ValueError("ORIGINAL_NATIVE_SOURCE_MISMATCH")
 if rec["schema"]!="scp.r09.localized_lower_lip_native_full48_doe.v0" or rec["rights"]!=RIGHTS or rec["actor"]!=actor:
  raise ValueError("LOCAL_LIP_RECEIPT_SCHEMA_RIGHTS")
 if rec["source_run"]!=48316313753 or rec["original_head_mesh_vertices"]!=ACTORS[actor] or rec["original_source_script_sha256"]!=SCRIPT_SHA:
  raise ValueError("LOCAL_LIP_EXACT_SOURCE")
 if rec["original_blend_sha256"]!=SOURCE_SHA[actor]["blend"] or rec["original_manifest_sha256"]!=SOURCE_SHA[actor]["manifest"]:
  raise ValueError("LOCAL_LIP_SOURCE_CAS")
 if rec["frames"]!=48 or rec["fps"]!=24 or rec["audio_hz"]!=48000:
  raise ValueError("ORIGINAL_48K_CLOCK")
 if rec["target_mesh"]!="R06_LowerLip_ONLY_NOT_JAW_OR_TONGUE" or rec["dose_function"]!="LOWER_LIP_SHAPE_KEY_VALUE_IS_SOURCE_POUT_WEIGHT_TIMES_METRES":
  raise ValueError("NOT_LOCALIZED_LIP_ONLY")
 if rec["source_blend_never_mutated"] is not True or rec["no_original_keyframe_saved"] is not True:
  raise ValueError("SOURCE_IMMUTABILITY_UNPROVEN")
 if rec["candidate_disposition"]!="NOT_SELECTED_NOT_RELEASED" or rec["status"]!="ACTUAL_NATIVE_LOCAL_LIP_DOE_SOURCE_ORIGINAL_HARD_RED_RETAINED":
  raise ValueError("FALSE_TREATMENT_PROMOTION")
 if rec["dose_grid_peak_m"]!=list(GRID) or rec["derived_visual_dose_peak_m"]!=.024:
  raise ValueError("TREATMENT_DESIGN_CHANGED")
 if sha(pathmap["derived_blend"])!=rec["derived_blend_sha256"] or sha(pathmap["derived_glb"])!=rec["derived_glb_sha256"]:
  raise ValueError("DERIVED_NATIVE_CAS")
 glb=pathmap["derived_glb"].read_bytes()
 magic,vers,size=struct.unpack_from("<4sII",glb,0)
 if magic!=b"glTF" or vers!=2 or size!=len(glb):raise ValueError("MISSING_ACTUAL_GLTF")
 length,kind=struct.unpack_from("<II",glb,12)
 if kind!=0x4e4f534a:raise ValueError("MISSING_GLTF_JSON")
 gltf=json.loads(glb[20:20+length])
 if not gltf.get("skins") or not gltf.get("animations"):raise ValueError("DERIVED_SKIN_OR_ANIMATION_MISSING")
 if visual["schema"]!="scp.r07.source_blind_image_events.v0" or visual["rights"]!=RIGHTS:
  raise ValueError("SOURCE_BLIND_VISUAL_UNQUALIFIED")
 if visual["video_sha256"]!=sha(pathmap["derived_video"]):raise ValueError("VISUAL_INPUT_SUBSTITUTION")
 frames_orig,unique_orig=valid_video(pathmap["source_video"])
 frames_derived,unique_der=valid_video(pathmap["derived_video"])
 # Counts are direct evidence; changed fixed-color mask may ABSTAIN without failing
 # source custody. That is a scientific HOLD, not an accepted visual success.
 if visual["status"] not in ("VISUAL_FEATURES_UNCALIBRATED","ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT"):
  raise ValueError("INVALID_VISUAL_STATUS")
 originals=orig["source_pose_trace"]
 frozen=rec["frozen_source_controls"]
 rows=rec["evaluated_world_surface_rows"]
 if len(originals)!=48 or len(frozen)!=48 or len(rows)!=48*len(GRID):
  raise ValueError("SOURCE_FRAME_GRID_CARDINALITY")
 bydose={d:[] for d in GRID}
 for f in range(1,49):
  src=originals[f-1]
  control=frozen[f-1]
  if src["frame"]!=f or control["frame"]!=f or src["source_sample"]!=control["source_sample"]!=(f-1)*2000:
   raise ValueError("CLOCK_FRAME_MISBIND")
  # Blender shape-key values use float32; source JSON control curves were authored as doubles.
  # Independently measured max original roundoff = 1.986821496e-8; keep 1e-7 bound.
  if abs(src["jaw_x_rad"]-control["jaw_x_rad"])>1e-7 or abs(src["pout_weight"]-control["pout_weight"])>1e-7:
   raise ValueError("SOURCE_JAW_OR_POUT_RETUNED")
  for i,dose in enumerate(GRID):
   row=rows[(f-1)*len(GRID)+i]
   if row["frame"]!=f or row["sample_48khz"]!=(f-1)*2000 or abs(row["lower_lip_separation_peak_m"]-dose)>1e-12:
    raise ValueError("TREATMENT_OR_CLOCK_DRIFT")
   if abs(row["original_jaw_x_rad"]-src["jaw_x_rad"])>1e-7 or abs(row["unchanged_upper_pout"]-src["pout_weight"])>1e-7:
    raise ValueError("JAWS_OR_UPPER_LIP_MOVED")
   if abs(row["lower_lip_shape_key_value"]-dose*src["pout_weight"])>1e-7:
    raise ValueError("LOCAL_LIP_KEY_NOT_SOURCE_WEIGHTED")
   if not all(math.isfinite(float(row[k])) for k in ("lip_projected_vertical_bbox_clearance_m","closest_world_vertex_pair_m")):
    raise ValueError("NONFINITE_NATIVE_MESH")
   if not isinstance(row["native_lip_surface_triangle_intersections"],int) or isinstance(row["native_lip_surface_triangle_intersections"],bool) or row["native_lip_surface_triangle_intersections"]<0:
    raise ValueError("BAD_NATIVE_INTERSECTION_COUNT")
   if row["closest_world_vertex_pair_m"]<0:raise ValueError("BAD_VERTEX_DISTANCE")
   bydose[dose].append(row)
 originalrows=bydose[0.]
 if originalrows[11]["native_lip_surface_triangle_intersections"]!=58 or sum(x["native_lip_surface_triangle_intersections"] for x in originalrows)!=722:
  raise ValueError("ORIGINAL_58_AND_722_GEOMETRY_RED_NOT_REPRODUCED")
 scores={}
 for dose,rows0 in bydose.items():
  n=[r["native_lip_surface_triangle_intersections"] for r in rows0]
  gaps=[r["lip_projected_vertical_bbox_clearance_m"] for r in rows0]
  control=[r["lower_lip_shape_key_value"] for r in rows0]
  speed=max(abs(control[k]-control[k-1])*24 for k in range(1,48))
  scores[str(dose)]={
   "peak_local_lower_lip_dose_m":dose,
   "actual_native_lip_bvh_pair_total_over_48_frames":sum(n),
   "frames_with_source_lip_intersection":sum(x>0 for x in n),
   "frames_with_negative_projected_bbox_gap":sum(x<0 for x in gaps),
   "minimum_projected_bbox_gap_m":round(min(gaps),8),
   "max_sampled_local_lip_key_speed_m_per_s":round(speed,6),
   "source_frame12_bvh_intersections":n[11],
   "source_frame12_bbox_gap_m":round(gaps[11],8)
  }
 stride=len(frames_orig[0])
 diffs=[sum(abs(a-b) for a,b in zip(u,v))/stride for u,v in zip(frames_orig,frames_derived)]
 source_pout=[x["pout_weight"] for x in originals]
 inrange=[i for i,v in enumerate(source_pout) if v>.05]
 outrange=[i for i,v in enumerate(source_pout) if v==0]
 if not inrange:raise ValueError("MISSING_ORIGINAL_POUT_EVENT")
 return {"actor":actor,"native_source_head_vertices":ACTORS[actor],
  "source_original_h264_sha256":SOURCE_SHA[actor]["video"],
  "candidate_h264_sha256":sha(pathmap["derived_video"]),
  "candidate_blend_sha256":rec["derived_blend_sha256"],
  "candidate_glb_sha256":rec["derived_glb_sha256"],
  "original_source_receipt_sha256":sha(pathmap["native_receipt"]),
  "source_blind_video_receipt_sha256":sha(pathmap["visual"]),
  "original_video_distinct_decoded_frames":unique_orig,"candidate_video_distinct_decoded_frames":unique_der,
  "candidate_blind_visual_status":visual["status"],
  "candidate_blind_visual_event_count":len(visual["candidate_visual_events"]),
  "max_in_source_pout_RGB_MAE":round(max(diffs[i] for i in inrange),6),
  "max_outside_source_pout_RGB_MAE":round(max(diffs[i] for i in outrange),6) if outrange else None,
  "evaluated_dose_results":scores,
  "source_original_BVH_HARD_RED_preserved":True,
  "selected_dose":"NONE_ALL_RESEARCH"
 }
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--root",type=Path,required=True)
 p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 if a.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 out={actor:audit_actor(actor,a.root) for actor in ACTORS}
 for dose in GRID:
  if out["lumen"]["evaluated_dose_results"][str(dose)]["peak_local_lower_lip_dose_m"]!=out["morrow"]["evaluated_dose_results"][str(dose)]["peak_local_lower_lip_dose_m"]:
   raise ValueError("CROSS_ACTOR_DOSE_DRIFT")
 r={"schema":"scp.r09.independent_local_lip_native_visual_doe.v0","rights":RIGHTS,
    "status":"SOURCE_ORIGINAL_NATIVE_LIP_GEOMETRY_EVIDENCE_NOT_ACCEPTANCE",
    "source_run":48316313753,"actors":out,
    "original_58_722_source_HARD_RED_retained":True,"producer_controls_not_autoadopted":True,
    "unverified":["CONTINUOUS_TIME_LIP_OR_ORAL_SEAL","REAL_ANATOMICAL_TONGUE_TEETH_SKIN",
      "SPEECH_ACOUSTIC_OR_LARYNX","GENERAL_UNSEEN_HUMAN_HOLDOUT",
      "PERCEPTUAL_POUT_QUALITY_OUTSIDE_FIXED_CAMERA_COLOR","OWNER_RELEASE"]}
 a.out.write_text(json.dumps(r,indent=2)+"\n")
 print("R09_INDEPENDENT_FULL48_LOCAL_LIP_NATIVE",
  {actor:{d:v["actual_native_lip_bvh_pair_total_over_48_frames"] for d,v in data["evaluated_dose_results"].items()} for actor,data in out.items()})
if __name__=="__main__":main()
