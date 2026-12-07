"""R04 independent image/video evidence from actual original synthetic Blender H264 pixels.
Fixed-color/camera mechanical demonstration, NOT generic computer vision or activity truth.
No source-native manifest, rig state, audio, or animator trace is read by this observer.
"""
import argparse, hashlib, json, statistics, subprocess
from pathlib import Path
from fractions import Fraction
W=H=256
FRAMES=48
FRAME_BYTES=W*H*3

def extract_video(video):
 probe=json.loads(subprocess.check_output([
  "ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_frames",
  "-show_entries","stream=codec_name,r_frame_rate,nb_read_frames,width,height,time_base,start_pts,duration_ts:frame=best_effort_timestamp",
  "-of","json",str(video)],timeout=40))
 if len(probe.get("streams",[]))!=1:raise ValueError("SOURCE_VIDEO_STREAM")
 s=probe["streams"][0]
 if s["codec_name"]!="h264" or s["r_frame_rate"]!="24/1" or s["width"]!=W or s["height"]!=H or int(s["nb_read_frames"])!=FRAMES:
  raise ValueError("SOURCE_CAMERA_CLOCK_UNSUPPORTED")
 try:
  time_base=Fraction(s["time_base"])
  pts=[f["best_effort_timestamp"] for f in probe["frames"]]
  valid=(time_base>0 and type(s["start_pts"]) is int and s["start_pts"]==0
         and type(s["duration_ts"]) is int and s["duration_ts"]*time_base==Fraction(FRAMES,24)
         and len(pts)==FRAMES and all(type(p) is int and p*time_base==Fraction(i,24) for i,p in enumerate(pts)))
 except (KeyError,TypeError,ValueError,ZeroDivisionError):
  valid=False
 if not valid:raise ValueError("SOURCE_PRESENTATION_CLOCK_UNSUPPORTED")
 rgb=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(video),
                              "-map","0:v:0","-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
 if len(rgb)!=FRAMES*FRAME_BYTES:raise ValueError("DECODE_FRAME_LENGTH")
 return rgb

def measure_frames(rgb):
 if len(rgb)!=FRAMES*FRAME_BYTES:raise ValueError("FRAME_DIMENSION_OR_COUNT")
 result=[]
 for frame in range(FRAMES):
  img=memoryview(rgb)[frame*FRAME_BYTES:(frame+1)*FRAME_BYTES]
  cup_pixels=cup_xsum=iris_pixels=lip_pixels=0
  for y in range(87,216):
   for x in range(65,235):
    off=(y*W+x)*3
    r,g,b=img[off],img[off+1],img[off+2]
    # Fixed synthetic material/chroma ROIs, not generic human feature recognition.
    if y>145 and x>120 and b>1.27*r and b>1.08*g and g>1.24*r and b>58:
     cup_pixels+=1;cup_xsum+=x
    if 87<y<127 and 65<x<174 and b>1.18*r and b>1.04*g and g>1.16*r:
     iris_pixels+=1
    if 135<y<180 and 75<x<172 and r>1.38*g and r>1.08*b and r>62:
     lip_pixels+=1
  result.append({
    "frame":frame+1,"sample_48khz":frame*2000,
    "cup_color_centroid_x_px":round(cup_xsum/cup_pixels,4) if cup_pixels else None,
    "cup_color_pixel_count":cup_pixels,
    "eye_blue_pixel_count":iris_pixels,
    "lip_red_pixel_count":lip_pixels})
 return result

def infer(rgb,source_sha):
 m=measure_frames(rgb)
 distinct=len(set(hashlib.sha256(rgb[i*FRAME_BYTES:(i+1)*FRAME_BYTES]).digest() for i in range(FRAMES)))
 # R04 is a *fixed original synthetic straw-sip camera/color profile* only.
 # Unique frame hashes can be manufactured by background flicker: demand
 # independent visible temporal signal in prop, lips, AND eyelid/iris channels.
 # These predeclared pixel thresholds are not generic real-human anatomy bounds.
 source_visible=distinct>=12 and all(a["cup_color_pixel_count"]>400 and a["cup_color_centroid_x_px"] is not None for a in m)
 if source_visible:
  cup_motion=max(a["cup_color_centroid_x_px"] for a in m)-min(a["cup_color_centroid_x_px"] for a in m)
  lip_change=max(a["lip_red_pixel_count"] for a in m)-min(a["lip_red_pixel_count"] for a in m)
  eye_change=max(a["eye_blue_pixel_count"] for a in m)-min(a["eye_blue_pixel_count"] for a in m)
  visible_motion=(cup_motion>=15 and lip_change>=50 and eye_change>=25)
 else:
  visible_motion=False
 sufficient=source_visible and visible_motion
 if not sufficient:
  return {"schema":"scp.r04.original_video_image_observation.v0","status":"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE",
          "source_video_sha256":source_sha,"frame_count":FRAMES,"distinct_frames":distinct,
          "observations":[],"claims":["NO_UNVERIFIED_ACTIVITY_OR_PHYSIOLOGY"]}
 cup0=statistics.median(x["cup_color_centroid_x_px"] for x in m[:3])
 eye0=statistics.median(x["eye_blue_pixel_count"] for x in m[:3])
 lips0=statistics.median(x["lip_red_pixel_count"] for x in m[:3])
 for row in m:
  row["observation_flags"]=[]
  if row["cup_color_centroid_x_px"]<cup0-20:
   row["observation_flags"].append("CHROMA_PROP_MOVED_TOWARD_IMAGE_CENTER")
  if row["lip_red_pixel_count"]<lips0*.8:
   row["observation_flags"].append("RED_LIP_REGION_APPEARS_NARROWER")
  if row["eye_blue_pixel_count"]<eye0*.4:
   row["observation_flags"].append("IRIS_REGION_OCCLUSION_CANDIDATE")
 return {
  "schema":"scp.r04.original_video_image_observation.v0",
  "status":"IMAGE_VIDEO_DERIVED_UNCALIBRATED",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "source_video_sha256":source_sha,
  "source_input_kind":"ACTUAL_H264_RGB_FRAMES_NOT_SOURCE_SCRIPT",
  "source_camera":"FIXED_FRONT_256X256_RESEARCH_ONLY",
  "frame_count":FRAMES,"fps_num":24,"fps_den":1,"audio_clock_hz":48000,
  "baseline": {"cup_x_px":cup0,"iris_blue_pixels":eye0,"lip_red_pixels":lips0},
  "distinct_frames":distinct,"observations":m,
  "claims":["NO_DIRECT_SWALLOW_OBSERVATION","NO_3D_CONTACT_TRUTH","NO_GENERIC_OOD_ACTIVITY_RECOGNITION",
            "NO_EMOTION_OR_ANATOMICAL_ACCEPTANCE","NO_HIDDEN_ANIMATOR_STATE_USED"]
 }

def main():
 p=argparse.ArgumentParser();p.add_argument("--video",type=Path,required=True)
 p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 if a.video.resolve()==a.out.resolve():raise SystemExit("OVERWRITE_SOURCE_REFUSED")
 if a.out.exists():raise SystemExit("OUTPUT_ALREADY_EXISTS")
 media=a.video.read_bytes()
 if len(media)>8*1024*1024:raise SystemExit("MEDIA_BUDGET")
 r=infer(extract_video(a.video),hashlib.sha256(media).hexdigest())
 a.out.write_text(json.dumps(r,indent=2)+"\n")
 print("R04_PIXELS_ONLY_INVERSE",r["status"],r["frame_count"],r["distinct_frames"])
if __name__=="__main__":main()
