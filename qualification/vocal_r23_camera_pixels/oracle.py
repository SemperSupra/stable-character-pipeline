#!/usr/bin/env python3
"""Independent real PNG->RGB observer; source and camera OOD stay scientific HOLD."""
if not __debug__:
    raise RuntimeError("optimized Python disables R23-B native pixel evidence checks")
import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qualification.vocal_r21_camera_ood import oracle as parent

CAMERAS=parent.PROFILES
FRAMES=(1,18,26,48)
KINDS=("original","derived")
HEX=re.compile(r"^[0-9a-f]{64}$")
SOURCE=parent.SHA

def need(ok,reason):
    if not ok:
        raise AssertionError(reason)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def policy(r):
    need(r["schema"]=="vocal_r23_native_ood_rendered_pixels.v0" and
         r["classification"]=="PUBLIC_ORIGINAL_FICTIONAL_MECHANICAL_PROXY_ONLY","SCHEMA")
    need(r["source_fixture_sha256"]==SOURCE and
         r["actor"]=="fictional_actor_a" and
         r["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC","RIGHTS_SOURCE")
    need(r["camera_ood"]=="HOLD_UNQUALIFIED_ALTERED_CAMERA_PHOTOMETRY" and
         r["anatomy"]=="UNVERIFIED" and r["contact"]=="UNKNOWN" and
         r["pressure_flow"]=="UNMEASURED","PHYSICAL_FALSE_PROMOTION")
    need(type(r["fps_num"]) is int and type(r["fps_den"]) is int and
         type(r["sample_rate_hz"]) is int and
         (r["fps_num"],r["fps_den"],r["sample_rate_hz"])==(24,1,48000),"TIMEBASE")
    need(type(r["width"]) is int and type(r["height"]) is int and
         (r["width"],r["height"])==(256,256),"IMAGE_BOUNDS")
    need(tuple(r["states"])==KINDS and tuple(r["camera_profiles"])==CAMERAS
         and tuple(r["sample_frames"])==FRAMES,"SET")
    need(r["pixels"]=="NATIVE_RENDERED_PNG_PENDING_INDEPENDENT_DECODE","PIXEL_STATE")
    need(all(type(r[k]) is str and HEX.fullmatch(r[k]) for k in
             ("original_blend_sha256","derived_blend_sha256","original_r21_camera_sha256")),"HASH_FORMAT")
    need(len(r["images"])==len(KINDS)*len(CAMERAS)*len(FRAMES),"IMAGE_COUNT")
    ix=0
    for kind in KINDS:
        for cam in CAMERAS:
            for frame in FRAMES:
                e=r["images"][ix]; ix+=1
                need(e["state"]==kind and e["camera"]==cam and
                     type(e["frame"]) is int and e["frame"]==frame and
                     type(e["sample_index"]) is int and e["sample_index"]==(frame-1)*2000,"FRAME_SAMPLE_OWNER")
                need(e["png_rel"]==f"{kind}/{cam}/frame_{frame:03d}.png"
                     and type(e["png_sha256"]) is str and HEX.fullmatch(e["png_sha256"]),"PATH_SHA")
    return {"schema":"vocal_r23_independent_native_png_pixel_readback.v0",
            "source_fixture_sha256":SOURCE,
            "images_admitted":len(r["images"]),
            "camera_ood":"HOLD_UNQUALIFIED_ALTERED_CAMERA_PHOTOMETRY",
            "scientific_anatomy":"UNVERIFIED",
            "source_classification":"PUBLIC_FICTIONAL_NO_VOICE"}

def mutations(r):
    changes=[
        ("forged_source",lambda x:x.__setitem__("source_fixture_sha256","0"*64)),
        ("forged_rights",lambda x:x.__setitem__("rights","PRIVATE_FINAL_CHARACTER_VOICE")),
        ("false_ood",lambda x:x.__setitem__("camera_ood","CALIBRATED")),
        ("false_anatomy",lambda x:x.__setitem__("anatomy","VERIFIED")),
        ("false_contact",lambda x:x.__setitem__("contact","VALIDATED")),
        ("fake_clock",lambda x:x.__setitem__("sample_rate_hz",48001)),
        ("bool_clock",lambda x:x.__setitem__("fps_den",True)),
        ("missing_image",lambda x:x["images"].pop()),
        ("wrong_camera",lambda x:x["images"][12].__setitem__("camera","R03_FrontCam")),
        ("wrong_sample",lambda x:x["images"][2].__setitem__("sample_index",2001)),
        ("path_escape",lambda x:x["images"][0].__setitem__("png_rel","../private.png")),
        ("fake_hash",lambda x:x["images"][0].__setitem__("png_sha256","not-a-sha")),
    ]
    for name,effect in changes:
        x=copy.deepcopy(r);effect(x)
        try:policy(x)
        except (AssertionError, KeyError, ValueError):continue
        raise AssertionError("MUTANT_FALSE_PASS_"+name)
    return len(changes)

def decode(path):
    result=subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(path),
                           "-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],
                          capture_output=True,timeout=40,check=True)
    raw=result.stdout
    need(len(raw)==256*256*3,"DECODED_PNG_PIXEL_SIZE")
    return raw

def compare(a,b):
    need(len(a)==len(b)==256*256*3,"RGB_LENGTH")
    changed=0; absdiff=0; maximum=0
    for i in range(0,len(a),3):
        d0=abs(a[i]-b[i]);d1=abs(a[i+1]-b[i+1]);d2=abs(a[i+2]-b[i+2])
        changed+=int(d0!=0 or d1!=0 or d2!=0)
        absdiff+=d0+d1+d2
        maximum=max(maximum,d0,d1,d2)
    return {"changed_rgb_pixels":changed,"absolute_channel_delta_total":absdiff,
            "maximum_channel_delta":maximum}

def main():
    if len(sys.argv)!=6:
        raise SystemExit("usage: oracle.py <render-dir> <r02.fixture> <original.blend> <derived.blend> <r21-profiles.json>")
    folder,fixture,original,derived,profiles=map(Path,sys.argv[1:])
    r=json.loads((folder/"receipt.json").read_text())
    summary=policy(r)
    need(sha(fixture)==SOURCE and sha(original)==r["original_blend_sha256"]
         and sha(derived)==r["derived_blend_sha256"]
         and sha(profiles)==r["original_r21_camera_sha256"],"SOURCE_BYTES")
    o=json.loads(profiles.read_text())
    need(o["schema"]=="vocal_r21_original_camera_profile_readback.v0"
         and o["source_fixture_sha256"]==SOURCE
         and o["original_blend_sha256"]==sha(original)
         and tuple(o["camera_profiles"])==CAMERAS,"ORIGINAL_CAMERA_SOURCE")
    raw={}
    for e in r["images"]:
        path=folder/e["png_rel"]
        need(path.is_file() and 64<path.stat().st_size<8*1024*1024,"PNG_BOUNDARY")
        need(sha(path)==e["png_sha256"],"PNG_SHA")
        raw[(e["state"],e["camera"],e["frame"])]=decode(path)
    views=[]
    for cam in CAMERAS:
        rows=[]
        for frame in FRAMES:
            src=raw[("original",cam,frame)]
            dst=raw[("derived",cam,frame)]
            delta=compare(src,dst)
            delta.update({"frame":frame,"source_sample_index":(frame-1)*2000,
                          "source_rgb_sha256":hashlib.sha256(src).hexdigest(),
                          "derived_rgb_sha256":hashlib.sha256(dst).hexdigest()})
            if cam not in CAMERAS[:2]:
                delta["original_vs_front_rgb_pixels"]=compare(src,raw[("original",CAMERAS[0],frame)])["changed_rgb_pixels"]
            rows.append(delta)
        views.append({"camera":cam,
                      "kind":"ORIGINAL_FIXED" if cam in CAMERAS[:2] else "OOD_EXPERIMENTAL_HELD",
                      "samples":rows,
                      "camera_admission":"MEASURED_PIXELS_NOT_ANATOMY" if cam in CAMERAS[:2] else "HOLD_UNQUALIFIED_ALTERED_CAMERA_PHOTOMETRY"})
    summary["per_view"]=views
    summary["mutants_rejected"]=mutations(r)
    print("PASS_R23_B_ACTUAL_FICTIONAL_NATIVE_RGB_SIX_CAMERA_OOD_HELD",json.dumps(summary,sort_keys=True))

if __name__=="__main__":
    main()
