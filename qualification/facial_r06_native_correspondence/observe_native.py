#!/usr/bin/env python3
"""Read-only, ambiguity-aware comparison of original R06 native PNGs to H264.

Only pinned ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC output from GitHub Actions
48316313753 is admitted. No human/voice assets or physical/anatomy acceptance.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PIN = {
 "lumen": {
  "video": "6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817",
  "inventory": "f5abda5853c9d0a837f87a5c95091ab18e943bb80709ff872963e21b2c5f5fd6",
  "zip": "6716552f63c65ba49b2d23e7eeabe5369f5eb27fdba003ad521e8cceb255d7fd"},
 "morrow": {
  "video": "af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af",
  "inventory": "bcc0c200060dbcd143f3e48b8e3c6025c5b2906277e0d8ff4ca6dd910cc50985",
  "zip": "3974bd3d07cc0198a90c75ab995adc7618b90f893ea0ae2727bcee12b33acf87"},
}
N, SIDE = 48, 64

def need(ok, why):
 if not ok: raise ValueError(why)
def digest(b): return hashlib.sha256(b).hexdigest()
def run(cmd):
 return subprocess.run(cmd, check=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=70).stdout
def read_json(p): return json.loads(p.read_bytes())
def admit(root, actor):
 d=root/actor
 need(d.is_dir() and not d.is_symlink(), "ACTOR_ROOT_INVALID")
 inv=hashlib.sha256();count=0
 for p in sorted(d.rglob("*")):
  need(not p.is_symlink(), "SYMLINK_IN_SOURCE_ARTIFACT")
  if not p.is_file(): continue
  rel=p.relative_to(d).as_posix()
  data=p.read_bytes()
  inv.update(f"{rel}\t{len(data)}\t{digest(data)}\n".encode())
  count+=1
 need(count==61 and inv.hexdigest()==PIN[actor]["inventory"],"PINNED_ARCHIVE_FILESET_OR_BYTES_MISMATCH")
 m=read_json(d/"r06_native_manifest.json");n=read_json(d/"r06_native_readback.json")
 need(m["rights"]==n["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
      and m["actor"]==n["actor"]==actor and m["audio_hz"]==48000
      and m["fps_num"]==24 and m["fps_den"]==1 and m["frames"]==N
      and n["verdict"]=="NATIVE_MECHANICAL_PROXY_ONLY"
      and n["observed_source_native_bone_mesh"] is True,
      "SOURCE_RIGHTS_OR_CLOCK_BINDING")
 need([x["source_sample"] for x in m["source_pose_trace"]]==[i*2000 for i in range(N)],
      "SOURCE_CLOCK_TRACE")
 movie=d/f"r06_{actor}_animation.mp4"
 need(digest(movie.read_bytes())==PIN[actor]["video"],"VIDEO_BYTES_NOT_PINNED")
 stream=json.loads(run(["ffprobe","-v","error","-select_streams","v:0","-count_frames",
                        "-show_entries","stream=codec_name,nb_read_frames,r_frame_rate,width,height",
                        "-of","json",str(movie)]))["streams"]
 need(len(stream)==1,"STREAM_COUNT")
 s=stream[0]
 need((s["codec_name"],s["r_frame_rate"],int(s["nb_read_frames"]),s["width"],s["height"])
      ==("h264","24/1",N,256,256),"VIDEO_CODEC_CLOCK_DIMENSIONS")
 return d,movie

def raw_frames(path,video,kind):
 if video: args=["ffmpeg","-nostdin","-v","error","-i",str(path),"-map","0:v:0"]
 else: args=["ffmpeg","-nostdin","-v","error","-framerate","24","-start_number","1",
             "-i",str(path/"frame_%03d.png"),"-frames:v","48"]
 if kind=="rgb": filt=["-vf","format=rgb24","-pix_fmt","rgb24"];framebytes=256*256*3
 else: filt=["-vf","scale=64:64:flags=area,format=gray","-pix_fmt","gray"];framebytes=SIDE*SIDE
 raw=run(args+filt+["-f","rawvideo","pipe:1"])
 need(len(raw)==framebytes*N,"INVALID_RAW_FRAME_LENGTH")
 return [raw[i*framebytes:(i+1)*framebytes] for i in range(N)]

def observe(d,actor,movie):
 entries=sorted((d/"frames").glob("frame_*.png"))
 need([x.name for x in entries]==[f"frame_{i:03}.png" for i in range(1,N+1)],
      "SOURCE_FRAMES_MISSING")
 bytes_unique=len({digest(x.read_bytes()) for x in entries})
 rgb=raw_frames(d/"frames",False,"rgb")
 pixel_ids=[digest(x) for x in rgb]
 classes=collections.Counter(pixel_ids)
 adjacent=sum(pixel_ids[i]==pixel_ids[i-1] for i in range(1,N))
 singletons=sum(v==1 for v in classes.values())
 need(bytes_unique==48 and len(classes)==21 and adjacent==23 and singletons==14,
      "SOURCE_PIXEL_EQUIVALENCE_UNVERIFIED")
 source=raw_frames(d/"frames",False,"gray")
 film=raw_frames(movie,True,"gray")
 def sad(a,b): return sum(abs(x-y) for x,y in zip(a,b))
 dmat=[[sad(src,dst) for dst in film] for src in source]
 original=sum(dmat[i][i] for i in range(N))
 reversed_frames=sum(dmat[i][N-1-i] for i in range(N))
 a,b=11,35
 swapped=original-dmat[a][a]-dmat[b][b]+dmat[a][b]+dmat[b][a]
 equal=next(i for i in range(N-1) if pixel_ids[i]==pixel_ids[i+1])
 pixel_swap=original-dmat[equal][equal]-dmat[equal+1][equal+1]+dmat[equal][equal+1]+dmat[equal+1][equal]
 need(reversed_frames>original and swapped>original and pixel_swap==original,
      "TEMPORAL_CONTRAST_OR_UNIDENTIFIABILITY_CONTROL_RED")
 return {
  "actor":actor,"original_video_sha256":PIN[actor]["video"],
  "pinned_archive_zip_sha256":PIN[actor]["zip"],
  "pinned_canonical_file_inventory_sha256":PIN[actor]["inventory"],
  "inventory_entries":61,"unique_png_file_bytes":bytes_unique,
  "unique_decoded_source_rgb_frames":len(classes),
  "singleton_rgb_classes":singletons,"ambiguous_frame_slots":N-singletons,
  "adjacent_identical_decoded_rgb_pairs":adjacent,
  "distinct_decoded_h264_gray_frames":len({digest(x) for x in film}),
  "aligned_total_sad":original,"reversed_total_sad":reversed_frames,
  "swapped_12_36_total_sad":swapped,"pixel_identical_source_swap_total_sad":pixel_swap,
  "reversed_increase":reversed_frames-original,"swap_increase":swapped-original,
  "exact_48_frame_identity_proven":False
 }

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--root",type=Path,required=True)
 ap.add_argument("--out",type=Path)
 opts=ap.parse_args()
 data=[observe(d,a,m) for a in ("lumen","morrow") for d,m in [admit(opts.root,a)]]
 receipt={"schema":"scp.r06.original_native_temporal_correspondence.v0",
          "source_run":48316313753,"status":"PASS_NARROW_ACTUAL_SOURCE_WITH_PIXEL_AMBIGUITY",
          "actor_receipts":data,
          "limitations":["NO_FULL_FRAME_IDENTITY_WITH_DUPLICATE_RGB_INPUT",
                         "NO_PHYSICAL_ANATOMY_OR_IDENTITY_ACCEPTANCE",
                         "VIDEO_COMPRESSION_CAN_MAKE_IDENTICAL_INPUT_FRAMES_DIFFER",
                         "NO_CODEC_INDEPENDENT_BYTE_MATCH_OR_MVP_PROMOTION"]}
 if opts.out: opts.out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
 print("R06_ACTUAL_NATIVE_TEMPORAL_CORRESPONDENCE_PASS",json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
 try: main()
 except (KeyError,ValueError,OSError,subprocess.SubprocessError) as err:
  print("R06_ACTUAL_NATIVE_TEMPORAL_CORRESPONDENCE_HARD_RED:",err,file=sys.stderr)
  sys.exit(2)
