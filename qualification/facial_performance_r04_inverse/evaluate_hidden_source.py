"""Independent source-trace evaluator (separate job) of previously source-blinded RGB observations.
The source inputs are a deliberately authored synthetic training/development example:
NO held-out character/camera/real-world inference claim.
"""
import argparse,hashlib,json,math,statistics
from pathlib import Path

def pearson(a,b):
 if len(a)!=len(b) or len(a)<3:raise ValueError("LENGTH")
 ma=statistics.mean(a);mb=statistics.mean(b)
 numerator=sum((x-ma)*(y-mb) for x,y in zip(a,b))
 denom=math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
 if denom<=1e-12:raise ValueError("NON_IDENTIFIABLE")
 return numerator/denom

p=argparse.ArgumentParser()
p.add_argument("--observations",type=Path,required=True)
p.add_argument("--source-manifest",type=Path,required=True)
p.add_argument("--source-video",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
a=p.parse_args()
if a.out.exists():raise SystemExit("OVERWRITE_REFUSED")
obs=json.loads(a.observations.read_text())
truth=json.loads(a.source_manifest.read_text())
actualvideo=a.source_video.read_bytes()
assert obs["schema"]=="scp.r04.original_video_image_observation.v0"
assert obs["status"]=="IMAGE_VIDEO_DERIVED_UNCALIBRATED"
assert obs["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert obs["source_input_kind"]=="ACTUAL_H264_RGB_FRAMES_NOT_SOURCE_SCRIPT"
assert obs["source_video_sha256"]==hashlib.sha256(actualvideo).hexdigest()
assert truth["schema"]=="scp.r03.original_native_facial_proxy.v1"
assert truth["rights"]==obs["rights"] and truth["source_kind"]=="SCRIPT_ANNOTATION_NOT_MEDIA"
assert truth["source_video_audio_media_present"] is False
assert obs["frame_count"]==truth["frames"]==48
assert obs["fps_num"]==truth["fps_num"]==24 and obs["audio_clock_hz"]==truth["audio_hz"]==48000
source=truth["trace"]
estimate=obs["observations"]
assert len(source)==len(estimate)==48
for i,(s,o) in enumerate(zip(source,estimate)):
 assert s["frame"]==o["frame"]==i+1
 assert s["sample"]==o["sample_48khz"]==i*2000
 assert o["cup_color_centroid_x_px"] is not None
 assert o["cup_color_pixel_count"]>400
 assert set(o["observation_flags"])<={
    "CHROMA_PROP_MOVED_TOWARD_IMAGE_CENTER",
    "RED_LIP_REGION_APPEARS_NARROWER",
    "IRIS_REGION_OCCLUSION_CANDIDATE"}
assert obs["distinct_frames"]>=12
cup=pearson([x["cup_color_centroid_x_px"] for x in estimate],[x["cup_x"] for x in source])
lip=pearson([x["lip_red_pixel_count"] for x in estimate],[x["purse"] for x in source])
eye=pearson([x["eye_blue_pixel_count"] for x in estimate],[x["blink"] for x in source])
assert cup>.95,("CUP_IMAGE_MOTION_POOR_ALIGNMENT",cup)
assert lip<-.85,("LIP_IMAGE_MOTION_POOR_ALIGNMENT",lip)
assert eye<-.70,("EYE_OCCLUSION_POOR_ALIGNMENT",eye)
assert sum("CHROMA_PROP_MOVED_TOWARD_IMAGE_CENTER" in o["observation_flags"] for o in estimate)>=8
assert sum("RED_LIP_REGION_APPEARS_NARROWER" in o["observation_flags"] for o in estimate)>=5
assert sum("IRIS_REGION_OCCLUSION_CANDIDATE" in o["observation_flags"] for o in estimate)>=1
result={
 "schema":"scp.r04.separate_ground_truth_video_observer.v0",
 "status":"PASS_NARROW_SOURCE_ORIGINAL_DEVELOPMENT_VIDEO",
 "source_video_sha256":obs["source_video_sha256"],
 "observation_sha256":hashlib.sha256(a.observations.read_bytes()).hexdigest(),
 "truth_manifest_sha256":hashlib.sha256(a.source_manifest.read_bytes()).hexdigest(),
 "camera":obs["source_camera"],
 "frame_count":48,"audio_hz":48000,
 "cup_pixel_vs_hidden_cup_x_pearson":round(cup,6),
 "lip_red_pixels_vs_hidden_purse_pearson":round(lip,6),
 "iris_blue_pixels_vs_hidden_blink_pearson":round(eye,6),
 "independent_hidden_truth_used_only_for_scoring":True,
 "development_fixture_not_heldout":True,
 "supported_claims":["ACTUAL_H264_RGB_DECODE","COLOR_REGION_TEMPORAL_OBSERVATION","INDIRECT_CONTROLS_CORRELATION"],
 "unsupported_claims":["GENERAL_VIDEO_ACTIVITY_UNDERSTANDING","ANATOMICAL_OR_CONTACT_TRUTH","SWALLOW_PERCEPTION",
   "TRAINED_MODEL","SUBJECT_IDENTITY","CROSS_CAMERA_GENERALIZATION","SPEECH_AUDIO_LEARNING"]
}
a.out.write_text(json.dumps(result,indent=2)+"\n")
print("R04_INDEPENDENT_HIDDEN_SOURCE_VIDEO_EVAL_PASS",round(cup,4),round(lip,4),round(eye,4))
