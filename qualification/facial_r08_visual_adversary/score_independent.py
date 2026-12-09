"""Independent original H264-to-mutated-RGB witness and camera profile falsifier.
No import of challenge.py or source-blind producer. No real anatomy/identity claim.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
N=48;W=H=256;FRAME_BYTES=W*H*3
MODES=("identity","horizontal_mirror","camera_shift_right_12",
       "red_blue_channel_swap","grayscale_desaturate",
       "global_frame_flicker","static_image_corner_flicker","reverse_frame_order")
SOURCE_SHA={
 "lumen":"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817",
 "morrow":"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af"}
def hash_bytes(v):return hashlib.sha256(v).hexdigest()

def original_rgb(path):
 raw=path.read_bytes()
 if len(raw)>8*1024*1024:raise ValueError("SOURCE_BUDGET")
 pixels=subprocess.check_output(
  ["ffmpeg","-v","error","-nostdin","-i",str(path),"-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],
  timeout=120)
 if len(pixels)!=N*FRAME_BYTES:raise ValueError("SOURCE_RGB_COUNT")
 return raw,[pixels[i*FRAME_BYTES:(i+1)*FRAME_BYTES] for i in range(N)]

def reference_transform(original,kind):
 if kind not in MODES:raise ValueError("BAD_SOURCE_TREATMENT")
 if kind=="reverse_frame_order":return b"".join(original[N-1-i] for i in range(N))
 if kind=="identity":return b"".join(original)
 frames=[]
 for k,frame in enumerate(original):
  if kind=="static_image_corner_flicker":
   pix=bytearray(original[0]);pix[0]=k;frames.append(pix);continue
  if kind=="horizontal_mirror":
   rows=[]
   for y in range(H):
    row=frame[y*W*3:(y+1)*W*3]
    rows.append(b"".join(row[j:j+3] for j in range((W-1)*3,-1,-3)))
   frames.append(b"".join(rows));continue
  if kind=="camera_shift_right_12":
   rows=[]
   for y in range(H):
    row=frame[y*W*3:(y+1)*W*3]
    rows.append(row[:3]*12+row[:(W-12)*3])
   frames.append(b"".join(rows));continue
  if kind=="red_blue_channel_swap":
   data=bytearray(frame)
   data[0::3]=frame[2::3]
   data[2::3]=frame[0::3]
   frames.append(data);continue
  if kind=="grayscale_desaturate":
   data=bytearray(frame)
   for j in range(0,len(frame),3):
    r,g,b=frame[j],frame[j+1],frame[j+2]
    lum=(77*r+150*g+29*b+128)//256
    data[j:j+3]=bytes((lum,lum,lum))
   frames.append(data);continue
  if kind=="global_frame_flicker":
   v=(45 if k%2==0 else -45)
   frames.append(bytes(min(255,max(0,int(ch)+v)) for ch in frame));continue
  raise ValueError("NOT_IMPLEMENTED")
 return b"".join(frames)

def verify_actor(actor,path,doc):
 original,frames=original_rgb(path)
 if hash_bytes(original)!=SOURCE_SHA[actor]:raise ValueError("ORIGINAL_MP4_CAS")
 if doc["schema"]!="scp.r08.original_h264_camera_color_ood_challenge.v0" or doc["actor"]!=actor:
  raise ValueError("CHALLENGE_SCHEMA_ACTOR")
 if doc["rights"]!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC" or doc["source_observer_pinned_pr"]!=895:
  raise ValueError("SOURCE_RIGHTS_OR_CALIBRATION")
 if doc["original_h264_sha256"]!=SOURCE_SHA[actor] or doc["source_original_qualified_run"]!=48316313753:
  raise ValueError("SOURCE_IDENTITY_OR_CLOCK")
 if doc["mutation_ever_used_original_rig_or_manifest"] is not False:raise ValueError("LEAKED_SOURCE")
 if len(doc["modes"])!=len(MODES):raise ValueError("MISSING_TREATMENT")
 unsafe=[]
 for kind,reported in zip(MODES,doc["modes"]):
  if reported["mode"]!=kind or reported["retained_source_h264_sha256"]!=SOURCE_SHA[actor]:
   raise ValueError("TREATMENT_OR_MEDIA_DRIFT")
  ref=reference_transform(frames,kind)
  if reported["transformed_rgb_sha256"]!=hash_bytes(ref) or reported["frame0_sha256"]!=hash_bytes(ref[:FRAME_BYTES]) or reported["frame47_sha256"]!=hash_bytes(ref[-FRAME_BYTES:]):
   raise ValueError("INDEPENDENT_RGB_INTERVENTION_MISMATCH")
  admitted=kind=="identity"
  if reported["source_camera_profile_admitted"] is not admitted:raise ValueError("CALIBRATION_CLAIM_DRIFT")
  status=reported["observer_status"]
  if status not in ("VISUAL_FEATURES_UNCALIBRATED","ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT"):
   raise ValueError("UNKNOWN_OBSERVER_RESULT")
  risk=(status=="VISUAL_FEATURES_UNCALIBRATED" and not admitted)
  if risk!=reported["observer_accepted_unsupported_camera_color"]:
   raise ValueError("CAMERA_RISK_NOT_ACKNOWLEDGED")
  if kind in ("static_image_corner_flicker","reverse_frame_order") and status!="ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT":
   raise ValueError("PREEXISTING_NEGATIVE_REGRESSION")
  if admitted and status!="VISUAL_FEATURES_UNCALIBRATED":
   raise ValueError("ORIGINAL_IN_DOMAIN_POSITIVE_CHANGED")
  if risk:unsafe.append(kind)
 if unsafe!=doc["observer_unsupported_acceptances"]:raise ValueError("RISK_LIST_TAMPER")
 return {"actor":actor,"original_h264_sha256":SOURCE_SHA[actor],
   "independently_recomputed_variant_sha_count":len(MODES),
   "source_camera_ood_modes_requiring_manual_admission":len(MODES)-1,
   "unsupported_visual_acceptance_modes":unsafe,
   "risk_count":len(unsafe)}

if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("--root",type=Path,required=True)
 p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 if a.out.exists():raise ValueError("NO_OVERWRITE")
 results={}
 for actor in ("lumen","morrow"):
  path=a.root/(actor+".mp4")
  receipt=a.root/(actor+"_challenge.json")
  doc=json.loads(receipt.read_text())
  results[actor]=verify_actor(actor,path,doc)
 anyrisk=any(v["risk_count"] for v in results.values())
 out={
  "schema":"scp.r08.independent_camera_profile_falsifier.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "source_original_run":48316313753,"observer_pinned_pr":895,
  "science_verdict":"HARD_RED_UNSUPPORTED_CAMERA_PROFILE_ACCEPTANCES" if anyrisk else "UNKNOWN_OUTSIDE_TESTED_COLOR_CAMERA_FAMILY",
  "actual_original_h264_redecoded_independently":True,
  "camera_profile_unknown_not_promoted":True,
  "actor_variants":results,
  "unverified":["TRUE_FACE_LANDMARK_TRACKING","CAMERA_CALIBRATION_FROM_IMAGES",
    "GENUINE_UNSEEN_HOLDOUT","ANATOMICAL_OR_SLEEP_SEMANTICS","REAL_IDENTITY_OR_PERSONAL_MEDIA",
    "PRODUCTION_VISUAL_QA_ACCEPTANCE"]
 }
 a.out.write_text(json.dumps(out,indent=2)+"\n")
 print("R08_INDEPENDENT_CAMERA_OOD_FALSIFIER",out["science_verdict"],
       {k:v["unsupported_visual_acceptance_modes"] for k,v in results.items()})
