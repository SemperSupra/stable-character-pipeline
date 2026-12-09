"""Independent actual H264 RGB, glTF, metadata and source-clock observer.
Not a biological, contact or appearance-realism acceptor.
"""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

out=Path(sys.argv[1])
source=Path(sys.argv[2])
m=json.loads((out/"source_native_manifest.json").read_text())
raw=source.read_bytes()
assert m["schema"]=="scp.r03.original_native_facial_proxy.v1"
assert m["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert m["source_kind"]=="SCRIPT_ANNOTATION_NOT_MEDIA"
assert m["source_video_audio_media_present"] is False
assert m["source_fixture_sha256"]==hashlib.sha256(raw).hexdigest()
assert m["frames"]==48 and m["fps_num"]==24 and m["audio_hz"]==48000
assert m["anatomical_validity"] if "anatomical_validity" in m else True
trace=m["trace"]
assert len(trace)==48 and [x["frame"] for x in trace]==list(range(1,49))
assert [x["sample"] for x in trace]==[(i-1)*2000 for i in range(1,49)]
assert all(x["inferred_activity"] is True for x in trace)
for a,b in zip(trace,trace[1:]):
 assert 0<=a["sample"]<b["sample"]<96000
assert trace[0]["purse"]==0 and max(x["purse"] for x in trace)>.8
assert max(x["blink"] for x in trace)>.7
assert min(x["cup_x"] for x in trace)<trace[0]["cup_x"]-.4
g=(out/"synthetic_face_r03.glb").read_bytes()
magic,version,size=struct.unpack_from("<4sII",g,0)
assert magic==b"glTF" and version==2 and size==len(g)
chunk_len,chunk_type=struct.unpack_from("<II",g,12)
assert chunk_type==0x4E4F534A and 20+chunk_len<=len(g)
doc=json.loads(g[20:20+chunk_len])
assert len(doc.get("meshes",[]))>=15
assert len(doc.get("skins",[]))>=1
assert len(doc.get("animations",[]))>=1
movie=out/"face_proxy_48f.mp4"
assert movie.is_file()
probe=json.loads(subprocess.check_output([
 "ffprobe","-v","error","-select_streams","v:0","-count_frames",
 "-show_entries","stream=codec_name,nb_read_frames,width,height,r_frame_rate",
 "-of","json",str(movie)],timeout=40))
stream=probe["streams"][0]
assert stream["codec_name"]=="h264" and stream["r_frame_rate"]=="24/1"
assert stream["width"]==256 and stream["height"]==256
assert int(stream["nb_read_frames"])==48
pixels=subprocess.check_output([
 "ffmpeg","-nostdin","-v","error","-i",str(movie),
 "-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
frame_bytes=256*256*3
assert len(pixels)==48*frame_bytes
hashes=[hashlib.sha256(pixels[i*frame_bytes:(i+1)*frame_bytes]).hexdigest() for i in range(48)]
unique=len(set(hashes))
assert unique>=12,("STATIC_OR_REPEATED_VIDEO",unique)
visuals=sorted(out.glob("view_R03_*_*.png"))
assert len(visuals)==8,len(visuals)
assert len({hashlib.sha256(p.read_bytes()).hexdigest() for p in visuals})>=6
assert (out/"synthetic_face_r03.blend").stat().st_size>3000
native=json.loads((out/"native_readback.json").read_text())
assert native["status"]=="MECHANICAL_PROXY_ONLY"
assert native["anatomical_validity"]=="UNVERIFIED"
assert native["rig_bone_count"]==1
assert native["open_cup_rim_top_vertex_count"]==48
assert native["open_cup_handle_present"] is True
assert 0<=native["straw_lip_nearest_proxy_vertex_m"]<.06
assert m["mesh_objects"]>=24
result={
 "schema":"scp.r03.independent_multiview_media_observer.v1",
 "status":"NATIVE_SOURCE_ONLY_MECHANICAL_PASS",
 "original_fixture_sha256":m["source_fixture_sha256"],
 "video_frames_decoded":48,"video_frame_sha256_unique":unique,
 "video_sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),
 "glb_sha256":hashlib.sha256(g).hexdigest(),
 "blend_sha256":hashlib.sha256((out/"synthetic_face_r03.blend").read_bytes()).hexdigest(),
 "multi_view_images":len(visuals),
 "rig_skin_count":len(doc["skins"]),"glb_animation_count":len(doc["animations"]),
 "source_audio":"NO_PCM_AUDIO_SYNTHESIZED",
 "contact_or_anatomy":"NOT_VALIDATED",
 "physical_sip_swallow":"NOT_IMPLEMENTED"
}
(out/"independent_multiview_observer.json").write_text(json.dumps(result,indent=2)+"\n")
print("R03_INDEPENDENT_NATIVE_RGB_GLTF_PASS",unique,len(visuals),len(doc["animations"]))
