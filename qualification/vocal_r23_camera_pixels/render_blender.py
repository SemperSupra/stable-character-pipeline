"""R23-B: render ACTUAL PNG pixels under six source-identical Blender camera profiles.

Only public self-authored fictional geometry; no private people, voices, or
anatomical validation. Reuse original R21 camera profiles without modifying them.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qualification.vocal_r21_camera_ood.observe_blender import profiles, PROFILES, need, SOURCE_SHA

FRAMES=(1,18,26,48)
KINDS=("original","derived")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def close(a,b):
    return abs(a-b)<1e-5

def profile_matches(camera,meta):
    now=camera.matrix_world.inverted()
    rows=meta["inverse_world_rows"]
    return (len(rows)==4 and
            max(abs(float(now[i][j])-rows[i][j]) for i in range(4) for j in range(4))<1e-5 and
            close(float(camera.data.ortho_scale),meta["ortho_scale"]))

def collect(source,kind,fixture,profiled,out):
    need(source.is_file() and source.stat().st_size<32*1024*1024,"BLEND_SIZE")
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene=bpy.context.scene
    need((scene.frame_start,scene.frame_end,scene.render.fps,
          scene.render.resolution_x,scene.render.resolution_y)==(1,48,24,256,256),"FRAME_CLOCK")
    cams=profiles(scene)
    need(set(cams)==set(PROFILES),"CAMERA_ID")
    need(("VolumeComp_R19" in bpy.data.objects["R03_UpperLip"].data.shape_keys.key_blocks)==(kind=="derived"),
         "SOURCE_STATE_CLASS")
    for camname in PROFILES:
        need(profile_matches(cams[camname],profiled["camera_profiles"][camname]),
             "SOURCE_CAMERA_MODEL_DRIFT_"+camname)
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    result=[]
    for camname in PROFILES:
        scene.camera=cams[camname]
        for frame in FRAMES:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            folder=out/kind/camname
            folder.mkdir(parents=True,exist_ok=True)
            file=folder/f"frame_{frame:03d}.png"
            need(not file.exists(),"OUTPUT_ALREADY_EXISTS")
            scene.render.filepath=str(file)
            bpy.ops.render.render(write_still=True)
            need(file.is_file() and file.stat().st_size>64,"RENDER_MISSING")
            rel=f"{kind}/{camname}/frame_{frame:03d}.png"
            result.append({"state":kind,"camera":camname,"frame":frame,
                           "sample_index":(frame-1)*2000,
                           "png_rel":rel,"png_sha256":sha(file)})
    return result

def main():
    p=argparse.ArgumentParser()
    for key in ("original","derived","fixture","profiled","out"):
        p.add_argument("--"+key,required=True,type=Path)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    need(bpy.app.version[:3]==(4,5,0),"SOURCE_BPY_DRIFT")
    need(sha(a.fixture)==SOURCE_SHA,"R02_FIXTURE_SHA")
    fixture=json.loads(a.fixture.read_text())
    need(fixture["actor"]=="fictional_actor_a" and
         fixture["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC","SOURCE_RIGHTS")
    profiled=json.loads(a.profiled.read_text())
    need(profiled["schema"]=="vocal_r21_original_camera_profile_readback.v0" and
         profiled["source_fixture_sha256"]==SOURCE_SHA,"R21_CAMERA_SOURCE")
    need(profiled["original_blend_sha256"]==sha(a.original) and
         profiled["derived_raw_sha256"] and
         profiled["camera_calibration"]=="FIXED_ORIGINAL_VIEWS_ONLY","CAMERA_ADMISSION")
    need(a.out.exists() and not list(a.out.iterdir()),"OUTPUT_NOT_EMPTY")
    rows=[]
    for kind,src in (("original",a.original),("derived",a.derived)):
        rows.extend(collect(src,kind,fixture,profiled,a.out))
    receipt={"schema":"vocal_r23_native_ood_rendered_pixels.v0",
             "classification":"PUBLIC_ORIGINAL_FICTIONAL_MECHANICAL_PROXY_ONLY",
             "source_fixture_sha256":SOURCE_SHA,
             "actor":"fictional_actor_a",
             "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
             "original_blend_sha256":sha(a.original),"derived_blend_sha256":sha(a.derived),
             "original_r21_camera_sha256":sha(a.profiled),
             "fps_num":24,"fps_den":1,"sample_rate_hz":48000,"width":256,"height":256,
             "states":list(KINDS),"camera_profiles":list(PROFILES),"sample_frames":list(FRAMES),
             "pixels":"NATIVE_RENDERED_PNG_PENDING_INDEPENDENT_DECODE",
             "camera_ood":"HOLD_UNQUALIFIED_ALTERED_CAMERA_PHOTOMETRY",
             "anatomy":"UNVERIFIED","contact":"UNKNOWN","pressure_flow":"UNMEASURED",
             "images":rows}
    (a.out/"receipt.json").write_text(json.dumps(receipt,separators=(",",":"),allow_nan=False)+"\n")
    print("R23_B_NATIVE_SOURCE_IDENTICAL_SIX_CAMERA_REAL_PNG",len(rows),sha(a.out/"receipt.json"))

if __name__=="__main__":
    main()
