#!/usr/bin/env python3
"""Original Blender 5.3.1 dispersion multiview/multiple-control challenge.
4 source-original 64x64 Cycles outputs per camera: backdrop, dispersion
disabled, identical disabled replay, dispersion enabled. Distinguishes
shader contrast from renderer repeat noise. Not real visor metrology.
"""
import argparse
import bpy
import hashlib
import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path

def need(ok,message):
    if not ok: raise RuntimeError(message)

def module_source():
    repo=Path(__file__).resolve().parents[2]
    p=repo/"research/blender-r9-forward-5-3-1-20261210/native_challenger.py"
    source=hashlib.sha256(p.read_bytes()).hexdigest()
    spec=importlib.util.spec_from_file_location("r9_forward_original",str(p))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod,source

def image_pixels(path):
    img=bpy.data.images.load(str(path),check_existing=False)
    try:
        rgba=[float(x) for x in img.pixels[:]]
        expected=64*64*4
        need(len(rgba)==expected,"native RGB frame dimensions changed")
        pixels=[rgba[4*i+c] for i in range(64*64) for c in range(3)]
    finally:
        bpy.data.images.remove(img)
    need(all(math.isfinite(x) and 0<=x<=1 for x in pixels),"nonfinite renderer pixels")
    return pixels

def rms(a,b):
    need(len(a)==len(b) and bool(a),"cannot compare images")
    return math.sqrt(sum((x-y)*(x-y) for x,y in zip(a,b))/len(a))

def run(view,original):
    scene=original.init()
    need(bpy.app.version[:3]==(5,3,1),"Blender5.3.1 pin mismatch")
    scene.camera.location.x=view
    bpy.ops.mesh.primitive_plane_add(size=3,location=(0,0,0))
    background=bpy.context.object
    background.name="OriginalR10BackgroundChecker"
    background.data.materials.append(original.source_background())
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,
                                        radius=.58,location=(0,0,.73))
    optic=bpy.context.object
    optic.name="OriginalR10RefractiveSolid"
    optic["source_class"]="original_synthetic"
    optic["mechanically_present"]=True
    optic.modifiers.new("OriginalSourceCollider","COLLISION")
    captures={}
    with tempfile.TemporaryDirectory(prefix="scp-r10-original-view-") as tmp:
        folder=Path(tmp)
        for label,disp in (("background",None),("no_dispersion",0),
                           ("no_dispersion_replay",0),("strong_dispersion",1)):
            optic.hide_render=disp is None
            optic.data.materials.clear()
            if disp is not None:
                mat,_=original.material("OriginalR10_"+label,(1,1,1),float(disp))
                optic.data.materials.append(mat)
            image=folder/(label+".png")
            scene.render.filepath=str(image)
            bpy.ops.render.render(write_still=True)
            need(image.exists() and image.stat().st_size>100,"Cycles output missing")
            need(len(optic.data.vertices)>100 and
                 any(m.type=="COLLISION" for m in optic.modifiers) and
                 optic["mechanically_present"],"optics disabled mechanical source")
            pix=image_pixels(image)
            captures[label]={"pixels":pix,
                "sha256":hashlib.sha256(image.read_bytes()).hexdigest(),
                "bytes":image.stat().st_size,
                "central_rgb":[sum(pix[(64*y+x)*3+c] for y in range(28,36)
                                  for x in range(28,36))/64 for c in range(3)]}
    bg=captures["background"]["pixels"]
    off=captures["no_dispersion"]["pixels"]
    off_repeat=captures["no_dispersion_replay"]["pixels"]
    strong=captures["strong_dispersion"]["pixels"]
    baseline=rms(off,off_repeat)
    dispersed=rms(off,strong)
    visible=rms(bg,off)
    change_count=sum(abs(a-b)>.01 for a,b in zip(off,strong))
    need(visible>.02,"refractive control does not influence backdrop")
    need(dispersed>max(.004,baseline*2),
         "dispersion not distinguishable from identical-state render noise")
    need(change_count>50,"insufficient multiview visible dispersion evidence")
    receipts={name:{"sha256":val["sha256"],
                    "bytes":val["bytes"],
                    "central_rgb":val["central_rgb"]}
              for name,val in captures.items()}
    return {"view_x_m":view,"blender":bpy.app.version_string,
            "original_fixture":"solid sphere against procedural checkerboard",
            "repeat_same_dispersion_rms_noise":baseline,
            "dispersion_0_to_1_full_frame_rgb_rms":dispersed,
            "no_dispersion_vs_background_rms":visible,
            "rgb_channels_changed_gt_0_01":change_count,
            "sha_and_center_rgb":receipts,
            "mechanics_retained_when_optically_transmissive":True,
            "material_physical_calibration":False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--view",type=float,choices=[-.35,0,.35],required=True)
    need("--" in sys.argv,"Blender script argument boundary missing")
    view=parser.parse_args(sys.argv[sys.argv.index("--")+1:]).view
    mod,source_hash=module_source()
    result=run(view,mod)
    result["r9_original_forward_sha256"]=source_hash
    result["source_original"]=True
    result["admission"]="multiview_synthetic_cycles_only_not_a_visor"
    print("R10_FORWARD_MULTIVIEW_RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    print("R10_FORWARD_MULTIVIEW_RECEIPT_END")

if __name__=="__main__":main()
