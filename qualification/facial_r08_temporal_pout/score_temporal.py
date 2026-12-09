"""Independent stdlib+FFmpeg full-timeline native geometry and actual video critic.
No bpy/model imports. Does not select, accept or edit any facial correction.
"""
import argparse,hashlib,json,math,statistics,struct,subprocess
from pathlib import Path
ACTORS={"lumen":266,"morrow":482}
GRID=(0.0,0.025,0.050,0.075)
SOURCE_RUN=48316313753
ORIG_SOURCE={
 "lumen":{"blend":"193b5da782c2586667d32c36a31ebab10b7ebabeded986c690bbcf53a876a498",
          "manifest":"a7b8404760b939ba0a0e343bcfb3b9b055ed011309f893a84a2a92bec4df3d49",
          "h264":"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817"},
 "morrow":{"blend":"e278fc14ff4f42cde7eb194c62e8808e91a837e26311e6fabd77ddb89267ca8b",
           "manifest":"2aeb1f62a5b36e347aee9aa5251a4437441139de65d339f57135a7991354d4fc",
           "h264":"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af"}
}
SHA_SCRIPT=hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest()
RIGHTS="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
def sha(blob):return hashlib.sha256(blob).hexdigest()
def decode(path):
 p=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-count_frames",
   "-show_entries","stream=codec_name,nb_read_frames,r_frame_rate,width,height",
   "-of","json",str(path)],timeout=30))["streams"][0]
 if p["codec_name"]!="h264" or p["r_frame_rate"]!="24/1" or int(p["nb_read_frames"])!=48 or p["width"]!=p["height"]!=256:
  # above chained comparison needs both equal to 256 separately; verify below
  if p["codec_name"]!="h264" or p["r_frame_rate"]!="24/1" or int(p["nb_read_frames"])!=48 or p["width"]!=256 or p["height"]!=256:
   raise ValueError("ACTUAL_H264_SOURCE_CLOCK")
 if p["width"]!=256 or p["height"]!=256:raise ValueError("ACTUAL_H264_CAMERA")
 pixels=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(path),
   "-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
 if len(pixels)!=48*256*256*3:raise ValueError("H264_FULL_FRAME_DECODE")
 stride=256*256*3
 frames=[pixels[i*stride:(i+1)*stride] for i in range(48)]
 distinct=len(set(sha(f) for f in frames))
 if distinct<15:raise ValueError("STATIC_VIDEO_OR_INSUFFICIENT_MOTION")
 return frames,distinct
def audit_actor(actor,root):
 orig=root/"original"/actor
 native=root/"native"/actor
 vis=root/"observations"/actor
 source_scene=orig/("r06_"+actor+"_native.blend")
 source_manifest=orig/"r06_native_manifest.json"
 baseline_video=orig/("r06_"+actor+"_animation.mp4")
 derived_video=native/("r08_"+actor+"_derived_jaw_050.mp4")
 native_receipt=native/"r08_temporal_doe_source_receipt.json"
 derived_scene=native/("r08_"+actor+"_derived_jaw_050.blend")
 derived_glb=native/("r08_"+actor+"_derived_jaw_050.glb")
 observed=vis/("r08_"+actor+"_candidate_observation.json")
 for name,path in (("SOURCE_BLEND",source_scene),("SOURCE_MANIFEST",source_manifest),("SOURCE_VIDEO",baseline_video),
                   ("NATIVE_RECEIPT",native_receipt),("DERIVED_VIDEO",derived_video),("DERIVED_BLEND",derived_scene),
                   ("DERIVED_GLB",derived_glb),("VISUAL_OBSERVER",observed)):
  if not path.is_file():raise ValueError("MISSING_"+name)
 if sha(source_scene.read_bytes())!=ORIG_SOURCE[actor]["blend"] or sha(source_manifest.read_bytes())!=ORIG_SOURCE[actor]["manifest"] or sha(baseline_video.read_bytes())!=ORIG_SOURCE[actor]["h264"]:
  raise ValueError("FROZEN_SOURCE_CAS_DRIFT")
 source=json.loads(source_manifest.read_text())
 r=json.loads(native_receipt.read_text())
 v=json.loads(observed.read_text())
 if source["actor"]!=actor or source["head_mesh_vertices"]!=ACTORS[actor] or source["script_source_sha256"]!=SHA_SCRIPT:
  raise ValueError("ACTOR_OR_SOURCE_DRIFT")
 if r["schema"]!="scp.r08.original_full_48_frame_jaw_window_native_doe.v0" or r["actor"]!=actor or r["rights"]!=RIGHTS:
  raise ValueError("NATIVE_RIGHTS_OR_SCHEMA")
 if r["source_original_blend_sha256"]!=ORIG_SOURCE[actor]["blend"] or r["source_original_manifest_sha256"]!=ORIG_SOURCE[actor]["manifest"] or r["script_source_sha256"]!=SHA_SCRIPT:
  raise ValueError("NATIVE_SOURCE_CAS_DRIFT")
 if r["head_mesh_vertices"]!=ACTORS[actor] or r["source_run"]!=SOURCE_RUN or r["audio_hz"]!=48000 or r["fps_num"]!=24 or r["frames"]!=48:
  raise ValueError("NATIVE_CLOCK_OR_MORPH")
 if r["source_blend_never_mutated"] is not True or r["no_original_keyframe_saved"] is not True or r["derived_visual_candidate_peak_rad"]!=.05:
  raise ValueError("SOURCE_OR_CANDIDATE_PROMOTION")
 if r["status"]!="SOURCE_ORIGINAL_NATIVE_DOE_NO_CORRECTION_ADOPTED":raise ValueError("FALSE_NATIVE_ACCEPTANCE")
 if r["dose_grid_peak_rad"]!=list(GRID):raise ValueError("SOURCE_TREATMENT_GRID_DRIFT")
 if sha(derived_scene.read_bytes())!=r["derived_blend_sha256"] or sha(derived_glb.read_bytes())!=r["derived_glb_sha256"]:
  raise ValueError("DERIVED_NATIVE_CAS")
 glb=derived_glb.read_bytes()
 magic,vers,size=struct.unpack_from("<4sII",glb,0)
 if magic!=b"glTF" or vers!=2 or size!=len(glb):raise ValueError("INVALID_ACTUAL_GLTF")
 length,kind=struct.unpack_from("<II",glb,12)
 if kind!=0x4e4f534a:raise ValueError("GLTF_JSON_CHUNK")
 doc=json.loads(glb[20:20+length])
 if not doc.get("skins") or not doc.get("animations"):raise ValueError("NO_EXPORT_ANIMATION_SKIN")
 original,original_unique=decode(baseline_video)
 candidate,candidate_unique=decode(derived_video)
 if v["schema"]!="scp.r07.source_blind_image_events.v0" or v["video_sha256"]!=sha(derived_video.read_bytes()) or v["rights"]!=RIGHTS:
  raise ValueError("VISUAL_SOURCE_OR_ANIMATION")
 trace=source["source_pose_trace"]
 ctrl=r["frozen_original_control_trace"]
 rows=r["actual_native_evaluated_bvh_rows"]
 if len(trace)!=len(ctrl)!=48:
  raise ValueError("MISSING_ORIGINAL_CONTROLS")
 if len(trace)!=48 or len(ctrl)!=48 or len(rows)!=48*len(GRID):
  raise ValueError("DOSE_COUNT_OR_CONTROL_COVERAGE")
 bydose={d:[] for d in GRID}
 for f in range(1,49):
  src=trace[f-1];control=ctrl[f-1]
  if src["frame"]!=f or control["frame"]!=f or control["source_sample"]!=src["source_sample"]!=(f-1)*2000:
   raise ValueError("UNALIGNED_48K_SOURCE")
  if abs(control["jaw_x_rad"]-src["jaw_x_rad"])>1e-6 or abs(control["pout_weight"]-src["pout_weight"])>1e-6:
   raise ValueError("SOURCE_POSE_CHANGED")
  for i,dose in enumerate(GRID):
   row=rows[(f-1)*len(GRID)+i]
   if row["frame"]!=f or row["source_sample"]!=(f-1)*2000 or abs(row["dose_peak_rad"]-dose)>1e-12:
    raise ValueError("SOURCE_SAMPLE_OR_DOSE")
   if abs(row["actual_jaw_x_rad"]-(src["jaw_x_rad"]+dose*src["pout_weight"]))>1e-6:
    raise ValueError("UNMATCHED_JAW_CAUSAL_TREATMENT")
   if abs(row["pout_weight"]-src["pout_weight"])>1e-6:raise ValueError("INADVERTENT_LIP_MORPH_CHANGE")
   if not all(math.isfinite(float(row[k])) for k in ("vertical_bbox_gap_proxy_m","nearest_world_vertex_pair_m")):
    raise ValueError("NONFINITE_NATIVE_SURFACES")
   if row["nearest_world_vertex_pair_m"]<0 or row["upper_lower_lip_triangle_intersections"]<0:
    raise ValueError("INVALID_SURFACE_WITNESS")
   bydose[dose].append(row)
 if bydose[0.0][11]["upper_lower_lip_triangle_intersections"]!=58 or bydose[.05][11]["upper_lower_lip_triangle_intersections"]!=0 or bydose[.05][11]["vertical_bbox_gap_proxy_m"]<=0:
  raise ValueError("FROZEN_58_TRIANGLE_RED_NOT_REPLAYED")
 scores={}
 for dose,records in bydose.items():
  values=[x["upper_lower_lip_triangle_intersections"] for x in records]
  gaps=[x["vertical_bbox_gap_proxy_m"] for x in records]
  angles=[x["actual_jaw_x_rad"] for x in records]
  max_velocity=max(abs(angles[i]-angles[i-1])*24 for i in range(1,48))
  scores[str(dose)]={
   "dose_peak_rad":dose,
   "total_triangle_intersection_pairs_over_48_frames":sum(values),
   "number_of_frames_with_triangle_intersection":sum(x>0 for x in values),
   "first_frames_with_intersection":[i+1 for i,c in enumerate(values) if c>0][:14],
   "minimum_projected_vertical_lip_bbox_gap_m":round(min(gaps),8),
   "frames_with_negative_bbox_gap":sum(x<0 for x in gaps),
   "max_sampled_jaw_angular_velocity_rad_s":round(max_velocity,6),
   "source_frame12_intersection_pairs":values[11],
   "source_frame12_projected_gap_m":round(gaps[11],8)
  }
 # Transparent actual decoded video differential; visual acceptability not inferred.
 stride=len(original[0]);mae=[]
 for a,b in zip(original,candidate):
  mae.append(sum(abs(x-y) for x,y in zip(a,b))/stride)
 inwindow=[i for i,t in enumerate(trace) if t["pout_weight"]>.05]
 outwindow=[i for i,t in enumerate(trace) if t["pout_weight"]==0]
 if len(inwindow)<8:raise ValueError("SOURCE_POUT_WINDOW_MISSING")
 max_in=max(mae[i] for i in inwindow)
 max_out=max((mae[i] for i in outwindow),default=0.)
 return {
  "actor":actor,"head_mesh_vertices":ACTORS[actor],
  "source_original_h264_sha256":ORIG_SOURCE[actor]["h264"],
  "candidate_h264_sha256":sha(derived_video.read_bytes()),
  "candidate_native_blend_sha256":r["derived_blend_sha256"],
  "candidate_glb_sha256":r["derived_glb_sha256"],
  "native_receipt_sha256":sha(native_receipt.read_bytes()),
  "visual_receipt_sha256":sha(observed.read_bytes()),
  "source_video_unique_frames":original_unique,
  "candidate_video_unique_frames":candidate_unique,
  "observed_video_status":v["status"],
  "observed_candidate_event_count":len(v["candidate_visual_events"]),
  "candidate_vs_original_mean_rgb_abs_error_peak_in_pout":round(max_in,6),
  "candidate_vs_original_mean_rgb_abs_error_peak_outside_pout":round(max_out,6),
  "dose_objectives":scores,
  "original_geometry_source_HARD_RED":True,
  "selected_intervention":"NONE_NO_OWNER_ACCEPTANCE"
 }

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--root",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 a=parser.parse_args()
 if a.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 data={actor:audit_actor(actor,a.root) for actor in ACTORS}
 for dose in GRID:
  a0=data["lumen"]["dose_objectives"][str(dose)]
  a1=data["morrow"]["dose_objectives"][str(dose)]
  # Note two actors are different head mesh topologies; precise equal lip
  # objective values are not required/claimed. Source controls frozen.
  if a0["dose_peak_rad"]!=a1["dose_peak_rad"]:raise ValueError("MORPHOLOGY_DOSE_MISMATCH")
 result={
  "schema":"scp.r08.independent_full_timeline_native_visual_doe.v0",
  "rights":RIGHTS,"source_public_run":SOURCE_RUN,
  "status":"SOURCE_ORIGINAL_FULL_TIMELINE_MEASURED_CANDIDATE_NOT_ACCEPTED",
  "actors":data,"source_original_collision_HARD_RED_retained":True,
  "readback_verified_glb_h264_and_source_original":True,
  "scientific_limitations":["NO_TRUE_ANATOMY_OR_TMJRIG","NO_CONTINUOUS_TIME_NO_COLLISION_PROOF",
    "NO_REVIEWED_REAL_FACE_POUT_QUALITY","NO_TONGUE_LARYNX_TEETH_AND_SLEEP",
    "NO_INDEPENDENT_UNSEEN_HUMAN_MORPHOLOGY","NO_AUTOMATED_CORRECTION_ADOPTION"]
 }
 a.out.write_text(json.dumps(result,indent=2)+"\n")
 print("R08_INDEPENDENT_NATIVE_48_FRAME_COLLISION_DOE",
  {k:{d:val["total_triangle_intersection_pairs_over_48_frames"] for d,val in a["dose_objectives"].items()} for k,a in data.items()})
if __name__=="__main__":main()
