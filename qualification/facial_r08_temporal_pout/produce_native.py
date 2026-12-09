"""R08 original fictional two-morph full-time jaw+pout DOE.
Requires read-only pinned R07 BVH helper. Does not overwrite source Blender/media.
All geometry reflects actual fresh Blender evaluated world surfaces, not physiology.
"""
import argparse,hashlib,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
from readback_native import surface,overlap_and_min_vertex_gap

ACTOR_VERTS={"lumen":266,"morrow":482}
GRID=(0.0,0.025,0.050,0.075)
SOURCE_RUN=48316313753
SAMPLES=48
ACTOR_SOURCE_SHA={
 "lumen":{"blend":"193b5da782c2586667d32c36a31ebab10b7ebabeded986c690bbcf53a876a498",
          "manifest":"a7b8404760b939ba0a0e343bcfb3b9b055ed011309f893a84a2a92bec4df3d49"},
 "morrow":{"blend":"e278fc14ff4f42cde7eb194c62e8808e91a837e26311e6fabd77ddb89267ca8b",
           "manifest":"2aeb1f62a5b36e347aee9aa5251a4437441139de65d339f57135a7991354d4fc"}
}
SCRIPT_SHA=hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest()
RIGHTS="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
def sha(blob):return hashlib.sha256(blob).hexdigest()
def measure(a,b,deps):
 ua=surface(a,deps);lb=surface(b,deps)
 count,near=overlap_and_min_vertex_gap(ua,lb)
 zclear=min(v.z for v in ua[0])-max(v.z for v in lb[0])
 if not all(math.isfinite(x) for x in (count,near,zclear)):raise ValueError("NONFINITE_NATIVE_WORLD_SURFACE")
 return int(count),float(near),float(zclear)

def build(actor,blend,manifest_path,out):
 if actor not in ACTOR_VERTS:raise ValueError("UNSUPPORTED_ACTOR")
 if out.exists() and any(out.iterdir()):raise ValueError("OUTPUT_DIR_NOT_FRESH")
 out.mkdir(parents=True,exist_ok=True)
 orig_blend=blend.read_bytes();mb=manifest_path.read_bytes()
 if sha(orig_blend)!=ACTOR_SOURCE_SHA[actor]["blend"] or sha(mb)!=ACTOR_SOURCE_SHA[actor]["manifest"]:
  raise ValueError("ORIGINAL_SOURCE_CAS_MISMATCH")
 manifest=json.loads(mb)
 if manifest["actor"]!=actor or manifest["rights"]!=RIGHTS or manifest["source_category"]!="ORIGINAL_FICTIONAL_NOT_REAL_MEDIA":
  raise ValueError("SOURCE_ADMISSION")
 if manifest["script_source_sha256"]!=SCRIPT_SHA or manifest["frames"]!=48 or manifest["fps_num"]!=24 or manifest["audio_hz"]!=48000:
  raise ValueError("SOURCE_CLOCK")
 if len(manifest["source_pose_trace"])!=48 or manifest["head_mesh_vertices"]!=ACTOR_VERTS[actor]:
  raise ValueError("SOURCE_TOPOLOGY")
 bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
 scene=bpy.context.scene
 if scene.frame_start!=1 or scene.frame_end!=48 or scene.render.fps!=24:raise ValueError("NATIVE_FRAME_CLOCK")
 head=bpy.data.objects["R06_Head"];rig=bpy.data.objects["R06_HeadArmature"]
 upper=bpy.data.objects["R06_UpperLip"];lower=bpy.data.objects["R06_LowerLip"]
 if len(head.data.vertices)!=ACTOR_VERTS[actor] or len(rig.data.bones)!=1:raise ValueError("NATIVE_MORPH")
 jaw=rig.pose.bones["jaw"]
 if jaw.rotation_mode!="XYZ" or not upper.data.shape_keys or "Pout" not in upper.data.shape_keys.key_blocks:
  raise ValueError("SOURCE_FACE_CONTROLS")
 if not any(mod.type=="ARMATURE" and mod.object==rig for mod in lower.modifiers):
  raise ValueError("ACTUAL_JAW_SKIN_REQUIRED")
 rows=[];controls=[]
 for frame in range(1,SAMPLES+1):
  sample=(frame-1)*2000
  scene.frame_set(frame)
  src=manifest["source_pose_trace"][frame-1]
  source_angle=float(jaw.rotation_euler.x)
  pout=float(upper.data.shape_keys.key_blocks["Pout"].value)
  if src["frame"]!=frame or src["source_sample"]!=sample or abs(source_angle-src["jaw_x_rad"])>1e-6 or abs(pout-src["pout_weight"])>1e-6:
   raise ValueError("SOURCE_POSE_MISMATCH")
  controls.append({"frame":frame,"source_sample":sample,"jaw_x_rad":source_angle,"pout_weight":pout})
  for dose in GRID:
   jaw.rotation_euler.x=source_angle+dose*pout
   bpy.context.view_layer.update()
   count,nearest,gap=measure(upper,lower,bpy.context.evaluated_depsgraph_get())
   if abs(upper.data.shape_keys.key_blocks["Pout"].value-pout)>1e-7:raise ValueError("DOSE_CHANGED_POUT")
   rows.append({"frame":frame,"source_sample":sample,"dose_peak_rad":dose,
    "actual_jaw_x_rad":float(jaw.rotation_euler.x),"pout_weight":pout,
    "upper_lower_lip_triangle_intersections":count,
    "vertical_bbox_gap_proxy_m":gap,"nearest_world_vertex_pair_m":nearest})
  jaw.rotation_euler.x=source_angle
  bpy.context.view_layer.update()
 first=[r for r in rows if r["frame"]==12]
 if [r["dose_peak_rad"] for r in first]!=list(GRID) or first[0]["upper_lower_lip_triangle_intersections"]!=58 or first[0]["vertical_bbox_gap_proxy_m"]>=0:
  raise ValueError("FROZEN_SOURCE_FIRST_RED_DRIFT")
 if first[2]["upper_lower_lip_triangle_intersections"]!=0 or first[2]["vertical_bbox_gap_proxy_m"]<=0:
  raise ValueError("SOURCE_FRAME12_ONE_FACTOR_PROOF_NOT_REPLAYED")
 # Render only the PREDECLARED +0.050 rad candidate for source-only human
 # and pixel A/B study. No change to source .blend, no auto promotion.
 for item in controls:
  f=item["frame"];scene.frame_set(f)
  jaw.rotation_euler.x=item["jaw_x_rad"]+0.050*item["pout_weight"]
  jaw.keyframe_insert(data_path="rotation_euler",frame=f)
 scene.frame_set(1)
 derived=out/("r08_%s_derived_jaw_050.blend"%actor)
 bpy.ops.wm.save_as_mainfile(filepath=str(derived))
 glb=out/("r08_%s_derived_jaw_050.glb"%actor)
 bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",export_animations=True)
 frames=out/"frames";frames.mkdir()
 front=bpy.data.objects["R06_FrontCam"];oblique=bpy.data.objects["R06_ObliqueCam"]
 scene.camera=front
 scene.render.image_settings.file_format="PNG"
 for frame in range(1,49):
  scene.frame_set(frame);scene.camera=front
  scene.render.filepath=str(frames/("frame_%03d.png"%frame))
  bpy.ops.render.render(write_still=True)
 for frame in (1,12,25,42):
  for camera in (front,oblique):
   scene.frame_set(frame);scene.camera=camera
   scene.render.filepath=str(out/("view_%s_%02d.png"%(camera.name,frame)))
   bpy.ops.render.render(write_still=True)
 if sha(blend.read_bytes())!=ACTOR_SOURCE_SHA[actor]["blend"] or sha(manifest_path.read_bytes())!=ACTOR_SOURCE_SHA[actor]["manifest"]:
  raise ValueError("ORIGINAL_SOURCE_CHANGED")
 packed={
  "schema":"scp.r08.original_full_48_frame_jaw_window_native_doe.v0",
  "rights":RIGHTS,"actor":actor,"source_run":SOURCE_RUN,
  "source_original_blend_sha256":ACTOR_SOURCE_SHA[actor]["blend"],
  "source_original_manifest_sha256":ACTOR_SOURCE_SHA[actor]["manifest"],
  "script_source_sha256":SCRIPT_SHA,
  "head_mesh_vertices":ACTOR_VERTS[actor],
  "fps_num":24,"audio_hz":48000,"frames":48,
  "source_original_activity":"pout_drowsy_yawn_wake",
  "controlled_variable":"JAW_X_INCREMENT_TIMES_UNALTERED_POUT_WEIGHT_AT_EACH_SOURCE_FRAME",
  "dose_grid_peak_rad":list(GRID),
  "frozen_original_control_trace":controls,
  "actual_native_evaluated_bvh_rows":rows,
  "derived_visual_candidate_peak_rad":0.050,
  "source_blend_never_mutated":True,"no_original_keyframe_saved":True,
  "derived_blend_sha256":sha(derived.read_bytes()),
  "derived_glb_sha256":sha(glb.read_bytes()),
  "source_geometry_first_red_intersection_pairs":58,
  "status":"SOURCE_ORIGINAL_NATIVE_DOE_NO_CORRECTION_ADOPTED",
  "unverified":["CONTINUOUS_TIME_LIP_CONTACT","REAL_HUMAN_MOUTH_AND_TMJ",
   "PHONEME_OR_AUDIO_SYNC","FACE_PERCEPTUAL_QUALITY","GENUINE_UNSEEN_MORPHOLOGY","RELEASE"]
 }
 (out/"r08_temporal_doe_source_receipt.json").write_text(json.dumps(packed,indent=2)+"\n")
 print("R08_NATIVE_48_FRAME_POUT_DOE",actor,[(round(d,3),sum(x["upper_lower_lip_triangle_intersections"] for x in rows if x["dose_peak_rad"]==d),
   sum(x["upper_lower_lip_triangle_intersections"]>0 for x in rows if x["dose_peak_rad"]==d)) for d in GRID])
 return packed

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--actor",required=True,choices=sorted(ACTOR_VERTS))
 parser.add_argument("--blend",type=Path,required=True)
 parser.add_argument("--manifest",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 args=parser.parse_args()
 build(args.actor,args.blend,args.manifest,args.out)
