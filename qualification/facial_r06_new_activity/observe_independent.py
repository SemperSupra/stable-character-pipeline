"""Independent original video/GLB/clock observer for two distinct synthetic head sources.
No access to producer Blender code, no anatomy/perceptual PASS.
"""
import hashlib,json,struct,subprocess,sys
from pathlib import Path
assert len(sys.argv)==3
root=Path(sys.argv[1]);out=Path(sys.argv[2])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
data={}
for actor in ("lumen","morrow"):
 d=root/actor
 m=json.loads((d/"r06_native_manifest.json").read_text())
 n=json.loads((d/"r06_native_readback.json").read_text())
 assert m["schema"]=="scp.r06.original_pout_yawn_wake_native.v0"
 assert n["schema"]=="scp.r06.native_new_activity_readback.v0"
 assert m["rights"]==n["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
 assert m["actor"]==n["actor"]==actor
 assert m["script_source_sha256"]==hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest()
 assert m["activity"]=="pout_drowsy_yawn_wake"
 assert m["fps_num"]==24 and m["audio_hz"]==48000 and m["frames"]==48
 assert len(m["source_pose_trace"])==48
 assert [x["source_sample"] for x in m["source_pose_trace"]]==[i*2000 for i in range(48)]
 assert n["verdict"]=="NATIVE_MECHANICAL_PROXY_ONLY" and n["observed_source_native_bone_mesh"] is True
 assert n["mesh_vertices"]==m["head_mesh_vertices"]
 movie=d/("r06_%s_animation.mp4"%actor)
 assert movie.is_file()
 p=json.loads(subprocess.check_output([
  "ffprobe","-v","error","-select_streams","v:0","-count_frames",
  "-show_entries","stream=codec_name,nb_read_frames,r_frame_rate,width,height",
  "-of","json",str(movie)],timeout=35))["streams"][0]
 assert p["codec_name"]=="h264" and p["r_frame_rate"]=="24/1"
 assert int(p["nb_read_frames"])==48 and p["width"]==p["height"]==256
 frame_pixels=subprocess.check_output([
  "ffmpeg","-v","error","-nostdin","-i",str(movie),"-map","0:v:0",
  "-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
 stride=256*256*3
 assert len(frame_pixels)==stride*48
 unique=len({hashlib.sha256(frame_pixels[i*stride:(i+1)*stride]).hexdigest() for i in range(48)})
 assert unique>=15,("TOO_FEW_ACTUAL_MOVING_FRAMES",actor,unique)
 views=sorted(d.glob("view_R06_*_*.png"))
 assert len(views)==8
 assert len({sha(x) for x in views})>=6
 glb=(d/("r06_%s_animated.glb"%actor)).read_bytes()
 magic,vers,size=struct.unpack_from("<4sII",glb,0)
 assert magic==b"glTF" and vers==2 and size==len(glb)
 length,kind=struct.unpack_from("<II",glb,12)
 assert kind==0x4e4f534a
 doc=json.loads(glb[20:20+length])
 assert len(doc.get("skins",[]))>=1 and len(doc.get("animations",[]))>=1
 assert len(doc.get("meshes",[]))>=10
 assert any("R06_UpperLip" in x.get("name","") for x in doc["nodes"])
 assert (d/("r06_%s_native.blend"%actor)).stat().st_size>10000
 data[actor]={
  "video_sha256":sha(movie),"glb_sha256":sha(d/("r06_%s_animated.glb"%actor)),
  "blend_sha256":sha(d/("r06_%s_native.blend"%actor)),
  "head_vertices":m["head_mesh_vertices"],"moving_video_unique_frames":unique,
  "camera_views":len(views),"glb_skins":len(doc["skins"]),
  "glb_animations":len(doc["animations"]),
  "trace":m["source_pose_trace"]
 }
assert data["lumen"]["head_vertices"]!=data["morrow"]["head_vertices"],"NOT_DISTINCT_SOURCE_TOPOLOGY"
for a,b in zip(data["lumen"]["trace"],data["morrow"]["trace"]):
 assert a["source_sample"]==b["source_sample"]
 for k in ("pout_weight","jaw_x_rad","drowsy_proxy","yawn_proxy","wake_proxy"):
  assert abs(a[k]-b[k])<1e-12,("RECIPE_RETUNED_ACROSS_MORPHOLOGY",k)
for actor in data: del data[actor]["trace"]
result={
 "schema":"scp.r06.original_new_activity_multivariant_media.v0",
 "status":"NATIVE_TWO_DISTINCT_FICTIONAL_HEADS_PASS_NARROW",
 "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
 "source_story":"POUT_DROWSY_YAWN_WAKE_NOT_STRAW_CUP",
 "audited":data,
 "scientific_limitations":["NO_PHYSICAL_SLEEP_OR_YAWN","NO_REAL_ANATOMY_OR_TONGUE_LARYNX",
 "NO_HELD_OUT_HUMAN_SOURCE","NO_AUDIO_LIP_SYNC","NO_TRAINED_INVERSE_MODEL","NO_REAL_IDENTITY"]
}
out.write_text(json.dumps(result,indent=2)+"\n")
print("R06_INDEPENDENT_MULTIVARIANT_NATIVE_VIDEO_PASS",data["lumen"]["moving_video_unique_frames"],data["morrow"]["moving_video_unique_frames"],data["lumen"]["head_vertices"],data["morrow"]["head_vertices"])
