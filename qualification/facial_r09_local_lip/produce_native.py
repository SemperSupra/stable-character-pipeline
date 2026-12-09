"""R09 source-original localized lower-lip shape-key DOE, NOT a jaw rotation.
Actual bpy evaluated original fictional head meshes / BVH. Source blend never overwritten.
All numerical improvement is SOURCE-SYNTHETIC only; no human anatomy accepted.
"""
import argparse,hashlib,json,math
from pathlib import Path
import bpy
from readback_native import surface,overlap_and_min_vertex_gap

ACTOR_VERTS={"lumen":266,"morrow":482}
SOURCE_SHA={
 "lumen":{"blend":"193b5da782c2586667d32c36a31ebab10b7ebabeded986c690bbcf53a876a498",
          "manifest":"a7b8404760b939ba0a0e343bcfb3b9b055ed011309f893a84a2a92bec4df3d49"},
 "morrow":{"blend":"e278fc14ff4f42cde7eb194c62e8808e91a837e26311e6fabd77ddb89267ca8b",
           "manifest":"2aeb1f62a5b36e347aee9aa5251a4437441139de65d339f57135a7991354d4fc"}
}
SCRIPT_SHA=hashlib.sha256(b"r06-native-pout-drowsy-yawn-wake-source-v1\n").hexdigest()
RIGHTS="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
GRID=(0.0,0.012,0.024,0.036)
DERIVED_LEVEL=.024
def sha(data):return hashlib.sha256(data).hexdigest()

def analyze(actor,blend,manifest_path,out):
 if actor not in ACTOR_VERTS:raise ValueError("ACTOR_INVALID")
 if out.exists() and any(out.iterdir()):raise ValueError("OUTPUT_DIR_MUST_BE_EMPTY")
 out.mkdir(parents=True,exist_ok=True)
 orig_blend=blend.read_bytes();mb=manifest_path.read_bytes()
 if sha(orig_blend)!=SOURCE_SHA[actor]["blend"] or sha(mb)!=SOURCE_SHA[actor]["manifest"]:
  raise ValueError("ORIGINAL_PUBLIC_FICTIONAL_SHA_DRIFT")
 source=json.loads(mb)
 if source["schema"]!="scp.r06.original_pout_yawn_wake_native.v0" or source["actor"]!=actor or source["rights"]!=RIGHTS:
  raise ValueError("RIGHTS_ACTOR_OR_SCHEMA")
 if source["script_source_sha256"]!=SCRIPT_SHA or source["frames"]!=48 or source["fps_num"]!=24 or source["audio_hz"]!=48000:
  raise ValueError("SOURCE_TIMELINE_OR_SCRIPT")
 if source["head_mesh_vertices"]!=ACTOR_VERTS[actor] or len(source["source_pose_trace"])!=48:
  raise ValueError("SOURCE_GEOMETRY_OR_TRACE")
 bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
 scene=bpy.context.scene
 if scene.frame_start!=1 or scene.frame_end!=48 or scene.render.fps!=24:raise ValueError("NATIVE_FRAME_CLOCK")
 head=bpy.data.objects["R06_Head"];upper=bpy.data.objects["R06_UpperLip"]
 lower=bpy.data.objects["R06_LowerLip"];rig=bpy.data.objects["R06_HeadArmature"]
 if len(head.data.vertices)!=ACTOR_VERTS[actor] or len(rig.data.bones)!=1:raise ValueError("NATIVE_SOURCE_MESH")
 jaw=rig.pose.bones["jaw"];jaw.rotation_mode="XYZ"
 pout_key=upper.data.shape_keys.key_blocks["Pout"]
 if not any(mod.type=="ARMATURE" and mod.object==rig for mod in lower.modifiers):
  raise ValueError("ACTUAL_JAW_MODIFIER_REQUIRED")
 if lower.data.shape_keys is not None:raise ValueError("SOURCE_HAS_UNEXPECTED_LOCAL_LIP_MORPH")
 # The new correction moves ONLY original lower-lip mesh vertices, not jaw
 # bone, lower jaw, teeth/tongue, upper lip, lids, or original source rest.
 lower.shape_key_add(name="Basis")
 split=lower.shape_key_add(name="R09_LocalLowerLipPart")
 if len(split.data)!=len(lower.data.vertices):raise ValueError("SOURCE_SHAPE_KEY_TOPOLOGY")
 for v in split.data:
  v.co.z-=1.0  # one metre unit basis; actual evaluated value in [0,.036] metres
 split.slider_min=0.0;split.slider_max=.08
 rows=[];controls=[]
 for frame in range(1,49):
  scene.frame_set(frame)
  src=source["source_pose_trace"][frame-1]
  sample=(frame-1)*2000
  original_jaw=float(jaw.rotation_euler.x)
  original_pout=float(pout_key.value)
  if src["frame"]!=frame or src["source_sample"]!=sample or abs(original_jaw-src["jaw_x_rad"])>1e-6 or abs(original_pout-src["pout_weight"])>1e-6:
   raise ValueError("ORIGINAL_CONTROLS_NOT_EXACT")
  controls.append({"frame":frame,"source_sample":sample,"jaw_x_rad":original_jaw,"pout_weight":original_pout})
  for dose in GRID:
   split.value=dose*original_pout
   bpy.context.view_layer.update()
   deps=bpy.context.evaluated_depsgraph_get()
   a=surface(upper,deps);b=surface(lower,deps)
   intersections,near=overlap_and_min_vertex_gap(a,b)
   zclear=min(v.z for v in a[0])-max(v.z for v in b[0])
   if not all(math.isfinite(x) for x in (near,zclear)) or intersections<0:
    raise ValueError("NONFINITE_NATIVE_RESULT")
   if abs(jaw.rotation_euler.x-original_jaw)>1e-8 or abs(pout_key.value-original_pout)>1e-8:
    raise ValueError("CONTROL_WAS_NOT_LOCALIZED")
   rows.append({
    "frame":frame,"sample_48khz":sample,
    "lower_lip_separation_peak_m":dose,"lower_lip_shape_key_value":float(split.value),
    "original_jaw_x_rad":original_jaw,"unchanged_upper_pout":original_pout,
    "native_lip_surface_triangle_intersections":int(intersections),
    "lip_projected_vertical_bbox_clearance_m":float(zclear),
    "closest_world_vertex_pair_m":float(near),
    "interpretation":"EVALUATED_NATIVE_SURFACE_NOT_HUMAN_ANATOMY",
   })
  split.value=0.0
  bpy.context.view_layer.update()
 original=[r for r in rows if r["lower_lip_separation_peak_m"]==0]
 first=original[11]
 if first["native_lip_surface_triangle_intersections"]!=58 or first["lip_projected_vertical_bbox_clearance_m"]>=0:
  raise ValueError("ORIGINAL_58_CROSSINGS_POUT_HARD_RED_MISSING")
 if sum(r["native_lip_surface_triangle_intersections"] for r in original)!=722:
  raise ValueError("ORIGINAL_FULL_TIMELINE_722_CROSSINGS_DRIFT")
 # Derived .blend, glTF, actual H264 are experiments, never overwriting source.
 for c in controls:
  f=c["frame"]
  scene.frame_set(f)
  split.value=DERIVED_LEVEL*c["pout_weight"]
  split.keyframe_insert(data_path="value",frame=f)
 scene.frame_set(1)
 derived=out/("r09_%s_derived_lowerlip_024.blend"%actor)
 bpy.ops.wm.save_as_mainfile(filepath=str(derived))
 glb=out/("r09_%s_derived_lowerlip_024.glb"%actor)
 bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",export_animations=True)
 scene.camera=bpy.data.objects["R06_FrontCam"]
 scene.render.image_settings.file_format="PNG"
 frames=out/"frames";frames.mkdir()
 for frame in range(1,49):
  scene.frame_set(frame);scene.camera=bpy.data.objects["R06_FrontCam"]
  scene.render.filepath=str(frames/("frame_%03d.png"%frame))
  bpy.ops.render.render(write_still=True)
 for frame in (1,12,25,42):
  for name in ("R06_FrontCam","R06_ObliqueCam"):
   scene.frame_set(frame);scene.camera=bpy.data.objects[name]
   scene.render.filepath=str(out/("view_%s_%02d.png"%(name,frame)))
   bpy.ops.render.render(write_still=True)
 if sha(blend.read_bytes())!=SOURCE_SHA[actor]["blend"] or sha(manifest_path.read_bytes())!=SOURCE_SHA[actor]["manifest"]:
  raise ValueError("PROTECTED_SOURCE_CHANGED")
 receipt={
  "schema":"scp.r09.localized_lower_lip_native_full48_doe.v0",
  "rights":RIGHTS,"actor":actor,"source_run":48316313753,
  "original_blend_sha256":SOURCE_SHA[actor]["blend"],"original_manifest_sha256":SOURCE_SHA[actor]["manifest"],
  "original_source_script_sha256":SCRIPT_SHA,
  "original_head_mesh_vertices":ACTOR_VERTS[actor],
  "fps":24,"audio_hz":48000,"frames":48,
  "target_mesh":"R06_LowerLip_ONLY_NOT_JAW_OR_TONGUE",
  "dose_grid_peak_m":list(GRID),"derived_visual_dose_peak_m":DERIVED_LEVEL,
  "dose_function":"LOWER_LIP_SHAPE_KEY_VALUE_IS_SOURCE_POUT_WEIGHT_TIMES_METRES",
  "frozen_source_controls":controls,
  "evaluated_world_surface_rows":rows,
  "original_first_pout_triangle_intersections":58,
  "original_full48_triangle_intersection_sum":722,
  "derived_blend_sha256":sha(derived.read_bytes()),
  "derived_glb_sha256":sha(glb.read_bytes()),
  "source_blend_never_mutated":True,"no_original_keyframe_saved":True,
  "status":"ACTUAL_NATIVE_LOCAL_LIP_DOE_SOURCE_ORIGINAL_HARD_RED_RETAINED",
  "candidate_disposition":"NOT_SELECTED_NOT_RELEASED",
  "unverified":["TRUE_LIP_CONTACT_OR_SEAL","SPEECH_PHONEMES_AND_AUDIO",
   "TMJ_MUSCLE_TISSUE_AND_TEETH","FULL_HEAD_REALISM",
   "SOURCE_INDEPENDENT_ANATOMICAL_MORPHOLOGY","CONTINUOUS_TIME_LIP_COLLISION"]
 }
 (out/"r09_local_lip_native_receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
 print("R09_LOCAL_ONLY_48F_NATIVE_DOE",actor,[(d,sum(r["native_lip_surface_triangle_intersections"] for r in rows if r["lower_lip_separation_peak_m"]==d),sum(r["lip_projected_vertical_bbox_clearance_m"]<0 for r in rows if r["lower_lip_separation_peak_m"]==d)) for d in GRID])
 return receipt

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--actor",required=True,choices=("lumen","morrow"))
 parser.add_argument("--blend",type=Path,required=True)
 parser.add_argument("--manifest",type=Path,required=True)
 parser.add_argument("--out",type=Path,required=True)
 a=parser.parse_args()
 analyze(a.actor,a.blend,a.manifest,a.out)
