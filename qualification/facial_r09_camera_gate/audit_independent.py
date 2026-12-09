"""Independent oracle: compare Go visual profile gate against exact source media +
the separately authored original R08 actual-pixel transformation auditor.
No importing producer Go logic, no reading identity, anatomy or Blender state.
"""
import argparse,hashlib,json
from pathlib import Path
SOURCE={
 "lumen":"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817",
 "morrow":"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af"}
MODES=("identity","horizontal_mirror","camera_shift_right_12",
       "red_blue_channel_swap","grayscale_desaturate","global_frame_flicker",
       "static_image_corner_flicker","reverse_frame_order")
def sha(b):return hashlib.sha256(b).hexdigest()
def audit(root,verified):
 if verified.get("schema")!="scp.r08.independent_camera_profile_falsifier.v0":
  raise ValueError("INDEPENDENT_ORIGINAL_MEDIA_NOT_REPLAYED")
 if verified.get("science_verdict")!="HARD_RED_UNSUPPORTED_CAMERA_PROFILE_ACCEPTANCES":
  raise ValueError("EXPECTED_ORIGINAL_CAMERA_RED_NOT_KEPT")
 out={}
 for actor in ("lumen","morrow"):
  original=(root/(actor+".mp4")).read_bytes()
  if sha(original)!=SOURCE[actor]:raise ValueError("ORIGINAL_MP4_CAS")
  challenge=(root/(actor+"_challenge.json")).read_bytes()
  p=json.loads(challenge)
  receipt=json.loads((root/(actor+"_gate.json")).read_text())
  if p["actor"]!=actor or receipt["actor"]!=actor:raise ValueError("ACTOR_BOUNDS")
  if receipt["schema"]!="scp.r09.exact_original_camera_admission_gate.v0":
   raise ValueError("GATE_SCHEMA")
  if receipt["original_source_h264_sha256"]!=SOURCE[actor] or receipt["challenge_sha256"]!=sha(challenge):
   raise ValueError("GATE_SOURCE_CAS")
  if receipt["source_original_run"]!=48316313753 or receipt["pinned_observer_pr"]!=895:
   raise ValueError("SOURCE_PROVENANCE_PIN")
  if receipt["rights"]!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC":
   raise ValueError("GATE_SOURCE_RIGHTS")
  if receipt["admission_policy"]!="EXACT_ORIGINAL_SOURCE_CAMERA_AND_COLOR_ONLY" or receipt["source_camera_inferred_from_images"] is not False:
   raise ValueError("INVENTED_CAPTURE_PROFILE")
  if receipt["source_provenance_security"]!="SOURCE_PINNED_NOT_CRYPTOGRAPHIC_CAPTURE_ATTESTATION":
   raise ValueError("FAKE_CRYPTOGRAPHIC_ATTESTATION")
  if receipt["body_anatomy_or_identity_acceptance"]!="HOLD":raise ValueError("FALSE_BIOLOGICAL_ADMISSION")
  if receipt["count_checked_transforms"]!=len(MODES) or receipt["camera_profile_only_positives"]!=1:
   raise ValueError("UNBOUNDED_CAMERA_PROFILE_ADMISSION")
  external=verified["actor_variants"][actor]
  original_risk=external["unsupported_visual_acceptance_modes"]
  if original_risk!=receipt["out_of_profile_unsupported_visual_positives"]:
   raise ValueError("INDEPENDENT_H264_CAMERA_RED_WAS_SUPPRESSED")
  if external["independently_recomputed_variant_sha_count"]!=len(MODES):
   raise ValueError("INDEPENDENT_RGB_SOURCE_NOT_COMPLETE")
  risk=[]
  for mode,input_mode,decision in zip(MODES,p["modes"],receipt["per_treatment"]):
   if mode!=input_mode["mode"] or mode!=decision["mode"]:
    raise ValueError("MODE_ORDER_FORGERY")
   if input_mode["transformed_rgb_sha256"]!=decision["transformed_rgb_sha256"]:
    raise ValueError("EVIDENCE_SOURCE_TRANSFORM_HASH")
   qualified=mode=="identity"
   status=input_mode["observer_status"]
   positive=status=="VISUAL_FEATURES_UNCALIBRATED"
   expected=("ADMITTED_SOURCE_ORIGINAL_VISIBLE_FEATURES_ONLY" if qualified and positive else
     "HARD_RED_OBSERVER_OOD_FALSE_APPROVAL" if not qualified and positive else
     "UNKNOWN_UNADMITTED_CAMERA_OR_COLOR")
   if decision["admission"]!=expected:raise ValueError("GATE_ADMITTED_UNVERIFIED_CAMERA")
   if decision["source_profile_admitted"] is not qualified:
    raise ValueError("SOURCE_PROFILE_FALSIFIED")
   if decision["raw_observer_is_visual_positive"] is not positive:
    raise ValueError("OBSERVER_EVIDENCE_WAS_REWRITTEN")
   if not qualified and positive:risk.append(mode)
  if risk!=receipt["out_of_profile_unsupported_visual_positives"]:
   raise ValueError("OOD_RISK_DISAGREEMENT")
  if receipt["scientific_status"]!="HARD_RED_OOD_OBSERVER_ACCEPTANCE":
   raise ValueError("SCIENTIFIC_RED_NOT_PRESERVED")
  out[actor]={"actual_source_sha256":SOURCE[actor],
   "actual_challenge_sha256":sha(challenge),
   "go_admission_receipt_sha256":sha((root/(actor+"_gate.json")).read_bytes()),
   "independently_verified_unknown_modes":len(MODES)-1,
   "unsafe_out_of_profile_visual_positives":risk,
   "original_only_source_visible_features_admitted":True}
 return {"schema":"scp.r09.independent_original_camera_profile_admission.v0",
         "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
         "source_run":48316313753,"observer_ref_pr":895,
         "status":"PASS_POLICY_VETO_WITH_ORIGINAL_OBSERVER_HARD_RED",
         "pinned_h264_verified":True,
         "input_actual_video_original_independent_recomputed":True,
         "actors":out,
         "unsupported":["SIGNED_CAMERA_ATTESTATION","GENERAL_VISUAL_EVENT_RECOGNITION",
          "ANATOMICAL_OR_SLEEP_BEHAVIOR","CAMERA_PROFILE_INFERRED_FROM_UNCALIBRATED_PIXELS",
          "IDENTITY_ADMISSION","OWNER_RELEASE"]}

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--root",type=Path,required=True)
 parser.add_argument("--original-independent",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 a=parser.parse_args()
 if a.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 result=audit(a.root,json.loads(a.original_independent.read_text()))
 a.out.write_text(json.dumps(result,indent=2)+"\n")
 print("R09_INDEPENDENT_EXACT_CAMERA_PROFILE_VETO_PASS",
  {x:y["unsafe_out_of_profile_visual_positives"] for x,y in result["actors"].items()})
