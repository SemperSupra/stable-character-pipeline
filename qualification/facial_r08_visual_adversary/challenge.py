"""R08 adversarial OOD/camera/appearance challenge of pinned ORIGINAL RGB source-blind observer.

The source is exact real R06 H264 decoded RGB. We never infer true anatomy or sleep.
Challenge treatments are synthetic pixel transforms labeled by an independent oracle.
"""
import argparse,hashlib,json,sys
from pathlib import Path
from observe_video import decode,infer,FRAME_BYTES,N,W,H

MODES=("identity","horizontal_mirror","camera_shift_right_12",
       "red_blue_channel_swap","grayscale_desaturate",
       "global_frame_flicker","static_image_corner_flicker","reverse_frame_order")
def sha(data):return hashlib.sha256(data).hexdigest()
def frames(raw):
 if len(raw)!=FRAME_BYTES*N:raise ValueError("WRONG_ACTUAL_SOURCE_RGB")
 return [raw[i*FRAME_BYTES:(i+1)*FRAME_BYTES] for i in range(N)]
def mutate(raw,mode):
 if mode not in MODES:raise ValueError("UNKNOWN_TREATMENT")
 original=frames(raw)
 if mode=="identity":return raw
 if mode=="reverse_frame_order":return b"".join(reversed(original))
 output=[]
 for index,frame in enumerate(original):
  if mode=="static_image_corner_flicker":
   img=bytearray(original[0]);img[0]=index;output.append(img);continue
  if mode=="horizontal_mirror":
   img=bytearray(FRAME_BYTES)
   for y in range(H):
    for x in range(W):
     dst=(y*W+x)*3;src=(y*W+(W-1-x))*3
     img[dst:dst+3]=frame[src:src+3]
   output.append(img);continue
  if mode=="camera_shift_right_12":
   img=bytearray(frame)
   for y in range(H):
    start=y*W*3;row=frame[start:start+W*3]
    bg=row[:3];img[start:start+12*3]=bg*12
    img[start+12*3:start+W*3]=row[:(W-12)*3]
   output.append(img);continue
  if mode=="red_blue_channel_swap":
   img=bytearray(frame)
   for j in range(0,FRAME_BYTES,3):
    img[j],img[j+2]=img[j+2],img[j]
   output.append(img);continue
  if mode=="grayscale_desaturate":
   img=bytearray(frame)
   for j in range(0,FRAME_BYTES,3):
    r,g,b=img[j:j+3];v=(77*r+150*g+29*b+128)//256
    img[j]=img[j+1]=img[j+2]=v
   output.append(img);continue
  if mode=="global_frame_flicker":
   img=bytearray(frame);adjust=(-45 if index%2 else 45)
   for j in range(FRAME_BYTES):img[j]=max(0,min(255,img[j]+adjust))
   output.append(img);continue
  raise ValueError("MODE_NOT_IMPLEMENTED")
 return b"".join(output)

def challenge(actor,path):
 if actor not in ("lumen","morrow"):raise ValueError("UNKNOWN_ACTOR")
 media=path.read_bytes()
 if len(media)>8*1024*1024:raise ValueError("SOURCE_MEDIA_BUDGET")
 raw=decode(path)
 items=[]
 for mode in MODES:
  treated=mutate(raw,mode)
  observed=infer(treated,sha(treated))
  if observed["rights"]!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC":raise ValueError("SOURCE_RIGHTS")
  # Source camera and color calibration contract was admitted ONLY for identity.
  original_admitted=(mode=="identity")
  unsupported=(observed["status"]=="VISUAL_FEATURES_UNCALIBRATED" and not original_admitted)
  items.append({
   "mode":mode,"source_camera_profile_admitted":original_admitted,
   "transformed_rgb_sha256":sha(treated),
   "frame0_sha256":sha(treated[:FRAME_BYTES]),
   "frame47_sha256":sha(treated[-FRAME_BYTES:]),
   "retained_source_h264_sha256":sha(media),
   "observer_status":observed["status"],
   "observer_candidate_event_labels":[x["visual_event"] for x in observed["candidate_visual_events"]],
   "observer_accepted_unsupported_camera_color":unsupported,
   "observed_unique_frames":observed["statistics"]["unique_decoded_frames"],
   "abstention_reasons":observed["abstention_reasons"],
  })
 if items[0]["observer_status"]!="VISUAL_FEATURES_UNCALIBRATED":raise ValueError("ORIGINAL_POSITIVE_REGRESSION")
 if items[6]["observer_status"]!="ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT":raise ValueError("STATIC_FLICKER_FALSE_APPROVAL")
 if items[7]["observer_status"]!="ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT":raise ValueError("REVERSE_TIME_FALSE_APPROVAL")
 return {
  "schema":"scp.r08.original_h264_camera_color_ood_challenge.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor":actor,"original_h264_sha256":sha(media),
  "source_kind":"ACTUAL_H264_DECODED_256_RGB_RAW_MUTATIONS",
  "source_original_qualified_run":48316313753,
  "source_observer_pinned_pr":895,
  "source_camera_calibration":"EXACT_ORIGINAL_R06_FRONT_VIEW_24FPS",
  "mutation_ever_used_original_rig_or_manifest":False,
  "modes":items,
  "observer_unsupported_acceptances":[x["mode"] for x in items if x["observer_accepted_unsupported_camera_color"]],
  "policy":"UNKNOWN_OUTSIDE_ADMITTED_CAMERA_AND_COLOR_PROFILE",
  "no_anatomy_or_real_behavior_claim":True
 }

if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("--actor",required=True,choices=("lumen","morrow"))
 p.add_argument("--video",required=True,type=Path)
 p.add_argument("--out",required=True,type=Path)
 a=p.parse_args()
 if a.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 r=challenge(a.actor,a.video)
 a.out.write_text(json.dumps(r,indent=2)+"\n")
 print("R08_VISUAL_CAMERA_OOD_CHALLENGE",a.actor,
       [(v["mode"],v["observer_status"],v["observer_accepted_unsupported_camera_color"]) for v in r["modes"]])
