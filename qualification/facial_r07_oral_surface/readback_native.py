"""Independent cold-Blender native oral-surface witness for original fictional R06 heads.

Measures evaluated world-space jaw/lip 3D geometry, not authored animation controls alone.
No physiological correctness, human anatomy, speech, airtight seal or real yawning is claimed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ACTORS={"lumen":266,"morrow":482}
SOURCE=b"r06-native-pout-drowsy-yawn-wake-source-v1\n"

def sha(blob):
 return hashlib.sha256(blob).hexdigest()

def surface(obj, deps):
 evaluated=obj.evaluated_get(deps)
 mesh=evaluated.to_mesh()
 if mesh is None:raise ValueError("NO_EVALUATED_MESH")
 verts=[evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
 triangles=[tuple(int(i) for i in t.vertices) for t in mesh.loop_triangles]
 evaluated.to_mesh_clear()
 if len(verts)<16 or len(triangles)<20:raise ValueError("DEGENERATE_MESH")
 if not all(math.isfinite(coord) for v in verts for coord in v):raise ValueError("NONFINITE_MESH")
 center=sum((v for v in verts),Vector((0.0,0.0,0.0)))/len(verts)
 return verts,triangles,center

def overlap_and_min_vertex_gap(a,b):
 av,at,_=a;bv,bt,_=b
 ba=BVHTree.FromPolygons(av,at,all_triangles=True,epsilon=1e-8)
 bb=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=1e-8)
 crossing=len(ba.overlap(bb))
 # Sampled vertex-to-vertex is a lower-information *upper bound* on minimum
 # surface distance: it is NOT signed separation, airway patency or a seal.
 closest=min((va-vb).length for va in av for vb in bv)
 return crossing,closest

def readback(actor,blend,manifest_path):
 if actor not in ACTORS:raise ValueError("ACTOR_UNSUPPORTED")
 manifest_bytes=manifest_path.read_bytes()
 manifest=json.loads(manifest_bytes)
 if manifest["schema"]!="scp.r06.original_pout_yawn_wake_native.v0" or manifest["actor"]!=actor:
  raise ValueError("SOURCE_ID_OR_SCHEMA_MISMATCH")
 if manifest["rights"]!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC":raise ValueError("SOURCE_RIGHTS_HOLD")
 if manifest["script_source_sha256"]!=sha(SOURCE):raise ValueError("SOURCE_SCRIPT_SHA_MISMATCH")
 if manifest["head_mesh_vertices"]!=ACTORS[actor]:raise ValueError("SOURCE_MORPHOLOGY_COUNT")
 if manifest["frames"]!=48 or manifest["fps_num"]!=24 or manifest["audio_hz"]!=48000:
  raise ValueError("SOURCE_CLOCK_HOLD")
 if len(manifest["source_pose_trace"])!=48:raise ValueError("SOURCE_POSE_COVERAGE")
 if not blend.is_file():raise ValueError("SOURCE_BLENDER_MISSING")
 blend_sha=sha(blend.read_bytes())
 bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
 scene=bpy.context.scene
 if scene.frame_start!=1 or scene.frame_end!=48 or scene.render.fps!=24:raise ValueError("NATIVE_FRAME_CLOCK_HOLD")
 rig=bpy.data.objects["R06_HeadArmature"]
 upper=bpy.data.objects["R06_UpperLip"]
 lower=bpy.data.objects["R06_LowerLip"]
 head=bpy.data.objects["R06_Head"]
 if len(head.data.vertices)!=ACTORS[actor]:raise ValueError("NATIVE_HEAD_GEOMETRY_MISMATCH")
 if len(rig.data.bones)!=1 or "jaw" not in rig.pose.bones:raise ValueError("JAW_RIG_INVALID")
 if upper.data.shape_keys is None or upper.data.shape_keys.key_blocks.get("Pout") is None:
  raise ValueError("MISSING_ACTUAL_LIP_POUT_MORPH")
 if not any(mod.type=="ARMATURE" and mod.object==rig for mod in lower.modifiers):
  raise ValueError("LOWER_LIP_NOT_ACTUALLY_SKINNED")
 rows=[]
 selected=(1,12,25,42,48)
 for frame in range(1,49):
  scene.frame_set(frame)
  deps=bpy.context.evaluated_depsgraph_get()
  upper_mesh=surface(upper,deps)
  lower_mesh=surface(lower,deps)
  u=upper_mesh[2];l=lower_mesh[2]
  center_gap_z=u.z-l.z
  # The vertical projected boundary gap is not a true signed surface distance.
  vertical_proxy_gap=min(v.z for v in upper_mesh[0])-max(v.z for v in lower_mesh[0])
  jaw_x=rig.pose.bones["jaw"].rotation_euler.x
  pout=upper.data.shape_keys.key_blocks["Pout"].value
  if not all(math.isfinite(v) for v in (jaw_x,pout,center_gap_z,vertical_proxy_gap)):
   raise ValueError("NONFINITE_NATIVE_POSE")
  entry={"frame":frame,"source_sample":(frame-1)*2000,"jaw_x_rad":jaw_x,
   "pout_weight":pout,
   "upper_lip_world_center_z_m":u.z,
   "lower_lip_world_center_z_m":l.z,
   "lip_center_vertical_separation_m":center_gap_z,
   "lip_vertical_bbox_clearance_proxy_m":vertical_proxy_gap}
  if frame in selected:
   crossings,nearest=overlap_and_min_vertex_gap(upper_mesh,lower_mesh)
   entry.update({"upper_lower_surface_triangle_intersection_pairs":crossings,
                 "closest_world_vertex_pair_m":nearest,
                 "sampled_surface_distance_is_not_signed":True,
                 "source_geom_vertices":[len(upper_mesh[0]),len(lower_mesh[0])],
                 "source_geom_triangles":[len(upper_mesh[1]),len(lower_mesh[1])]})
  rows.append(entry)
 if len(rows)!=48:raise ValueError("MISSING_FRAMES")
 return {
  "schema":"scp.r07.native_world_oral_surface_readback.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "actor":actor,"activity":"pout_drowsy_yawn_wake",
  "source_run":48316313753,
  "source_manifest_sha256":sha(manifest_bytes),
  "original_blend_sha256":blend_sha,
  "source_script_sha256":manifest["script_source_sha256"],
  "original_head_vertices":len(head.data.vertices),
  "audio_hz":48000,"fps_num":24,"frames":48,
  "source_evidence_kind":"ACTUAL_FRESH_BLENDER_EVALUATED_WORLD_SURFACES",
  "rows":rows,
  "status":"NATIVE_ORAL_PROXY_OBSERVED_ANATOMY_UNVERIFIED",
  "unverified":["TRUE_YAWNING_OR_SLEEP","REAL_TISSUE_AND_TMJ_MORPHOLOGY",
      "NATIVE_AIRWAY_OR_TONGUE_PALATE_CONTACT","ANATOMICAL_SEAL_OR_PHYSICAL_ORAL_APERTURE",
      "CONTINUOUS_TIME_COLLISION_CERTIFICATE","REAL_PERSON_IDENTITY"]
 }

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--actor",required=True,choices=sorted(ACTORS))
 p.add_argument("--blend",required=True,type=Path)
 p.add_argument("--manifest",required=True,type=Path)
 p.add_argument("--out",required=True,type=Path)
 args=p.parse_args()
 if args.out.exists():raise ValueError("OUTPUT_OVERWRITE_DENIED")
 out=readback(args.actor,args.blend,args.manifest)
 args.out.write_text(json.dumps(out,indent=2)+"\n")
 print("R07_NATIVE_ORAL_SURFACE_PROXY_READBACK",args.actor,len(out["rows"]),out["rows"][24]["lip_vertical_bbox_clearance_proxy_m"])
if __name__=="__main__":main()
