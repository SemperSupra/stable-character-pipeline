#!/usr/bin/env python3
"""Synthetic schema/negative checks independent of native Blender/ffmpeg."""
import importlib.util
from pathlib import Path
p=Path(__file__).with_name("oracle.py")
spec=importlib.util.spec_from_file_location("r23b",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
rows=[{"state":s,"camera":c,"frame":f,"sample_index":(f-1)*2000,
       "png_rel":f"{s}/{c}/frame_{f:03d}.png","png_sha256":"a"*64}
      for s in m.KINDS for c in m.CAMERAS for f in m.FRAMES]
r={"schema":"vocal_r23_native_ood_rendered_pixels.v0",
   "classification":"PUBLIC_ORIGINAL_FICTIONAL_MECHANICAL_PROXY_ONLY",
   "source_fixture_sha256":m.SOURCE,"actor":"fictional_actor_a",
   "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
   "original_blend_sha256":"b"*64,"derived_blend_sha256":"c"*64,
   "original_r21_camera_sha256":"d"*64,
   "fps_num":24,"fps_den":1,"sample_rate_hz":48000,"width":256,"height":256,
   "states":list(m.KINDS),"camera_profiles":list(m.CAMERAS),
   "sample_frames":list(m.FRAMES),
   "pixels":"NATIVE_RENDERED_PNG_PENDING_INDEPENDENT_DECODE",
   "camera_ood":"HOLD_UNQUALIFIED_ALTERED_CAMERA_PHOTOMETRY",
   "anatomy":"UNVERIFIED","contact":"UNKNOWN","pressure_flow":"UNMEASURED",
   "images":rows}
assert m.policy(r)["images_admitted"]==48
assert m.mutations(r)==12
a=bytes([0,5,10])*256*256
b=bytes([0,5,11])*256*256
assert m.compare(a,b)["changed_rgb_pixels"]==256*256
assert m.compare(a,a)["changed_rgb_pixels"]==0
print("PASS_R23_B_SYNTHETIC_12_NEGATIVE_CONTROLS_PIXEL_CRITIC")
