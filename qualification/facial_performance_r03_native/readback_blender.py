"""Fresh-process Blender rig/deformation/source-clock observer; separate from producer."""
import argparse
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument("--out",required=True,type=Path)
p.add_argument("--blend",required=True,type=Path)
p.add_argument("--fixture",required=True,type=Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out.mkdir(parents=True,exist_ok=True)
assert a.blend.is_file()
bpy.ops.wm.open_mainfile(filepath=str(a.blend),load_ui=False)
s=bpy.context.scene
assert s.render.fps==24 and s.frame_end==48 and s.frame_start==1
rig=bpy.data.objects["R03_FaceRig"]
assert len(rig.data.bones)==1 and "jaw" in rig.pose.bones
jaw=bpy.data.objects["R03_Jaw"]
lip=bpy.data.objects["R03_LowerLip"]
upper=bpy.data.objects["R03_UpperLip"]
cup=bpy.data.objects["R03_CupAssembly"]
for obj in (jaw,lip):
 assert any(m.type=="ARMATURE" and m.object==rig for m in obj.modifiers)
 assert obj.vertex_groups.get("jaw") is not None
assert upper.data.shape_keys is not None
assert "Purse" in upper.data.shape_keys.key_blocks
cupmesh=bpy.data.objects["R03_Cup"]
assert cupmesh.type=="MESH" and len(cupmesh.data.vertices)==96
assert bpy.data.objects.get("R03_CupHandle") is not None
top_radii=[math.hypot(v.co.x,v.co.y) for v in cupmesh.data.vertices if abs(v.co.z-.145)<.0001]
assert len(top_radii)==48 and min(top_radii)<.195 and max(top_radii)>.215

mesh_count=sum(o.type=="MESH" for o in bpy.data.objects)
assert mesh_count>=23,mesh_count

def observe(frame):
 s.frame_set(frame)
 dep=bpy.context.evaluated_depsgraph_get()
 evaluated=jaw.evaluated_get(dep)
 mesh=evaluated.to_mesh()
 positions=[evaluated.matrix_world @ v.co for v in mesh.vertices]
 centroid=sum((p.z for p in positions))/len(positions)
 evaluated.to_mesh_clear()
 return {
  "frame":frame,
  "jaw_angle_rad":rig.pose.bones["jaw"].rotation_euler.x,
  "jaw_evaluated_mean_z":centroid,
  "purse":upper.data.shape_keys.key_blocks["Purse"].value,
  "eyelid_L_z":bpy.data.objects["R03_Lid_L"].location.z,
  "eye_R_iris_x":bpy.data.objects["R03_Iris_R"].location.x,
  "cup_x":cup.location.x
 }
# Sample the actual evaluated lip geometry against the authored straw tip at frame 18.
s.frame_set(18)
lip_ob=bpy.data.objects["R03_UpperLip"]
cup_assembly=bpy.data.objects["R03_CupAssembly"]
tip=cup_assembly.matrix_world @ Vector((-.37,-.02,.29))
lip_eval=lip_ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
lip_mesh=lip_eval.to_mesh()
lip_tip_nearest_m=min(((lip_eval.matrix_world @ vertex.co)-tip).length for vertex in lip_mesh.vertices)
lip_eval.to_mesh_clear()
assert lip_tip_nearest_m<.06,("STRAW_TOO_FAR_FROM_LIP_PROXY",lip_tip_nearest_m)

measure=[observe(f) for f in (1,18,26,34,48)]
for entry in measure:
 assert all(math.isfinite(value) for key,value in entry.items() if key!="frame")
baseline,seal,swallow,retreat,final=measure
assert baseline["jaw_angle_rad"]>seal["jaw_angle_rad"]+.05
assert seal["purse"]>baseline["purse"]+.6
assert swallow["eyelid_L_z"]<baseline["eyelid_L_z"]-.05
assert seal["cup_x"]<baseline["cup_x"]-.3
assert abs(final["cup_x"]-baseline["cup_x"])<.04
assert abs(baseline["jaw_evaluated_mean_z"]-seal["jaw_evaluated_mean_z"])>.002
assert abs(baseline["eye_R_iris_x"]-seal["eye_R_iris_x"])>.01
# Separate cold observer: derive endpoints from original annotation, not producer trace.
fixture=json.loads(a.fixture.read_text())
anchors={(r["phase"],r["anchor"]):r["sample"] for r in fixture["observations"]
         if r["modality"]=="video" and r["origin"]=="source_annotated"}
a0,a1=anchors["approach","start"],anchors["approach","end"]
r0,r1=anchors["retreat","start"],anchors["retreat","end"]
phase_measurements=[]
for frame in range(1,49):
 sample=(frame-1)*2000
 s.frame_set(frame)
 x=float(cup.matrix_world.translation.x)
 if sample<a1:
  expected=.97-.59*max(0.,(sample-a0)/(a1-a0))
 elif sample<=r0:
  expected=.38
 elif sample<r1:
  expected=.38+.59*(sample-r0)/(r1-r0)
 else:
  expected=.97
 if not math.isfinite(x) or abs(x-expected)>1e-6:
  raise ValueError("PROP_NATIVE_PHASE_MISMATCH:"+str(sample))
 phase_measurements.append({"sample":sample,"observed_x":x,"expected_x":expected})
print("R03_PROP_NATIVE_PHASE_PASS",len(phase_measurements))
# Independent geometric observation: no producer helper, no contact inference.
ls, le = anchors["lip_seal","start"], anchors["lip_seal","end"]
inside = [r["sample"] for r in fixture["observations"]
          if r["phase"]=="lip_seal" and r["modality"]=="image"
          and r["origin"]=="source_annotated" and r["anchor"]=="inside"]
if len(inside)!=1 or not ls<inside[0]<le<r0:
 raise ValueError("LIP_OBSERVER_ANCHORS")
li=inside[0]
lip_measurements=[]
for frame in range(1,49):
 sample=(frame-1)*2000
 s.frame_set(frame)
 expected=0. if sample<=ls or sample>=r0 else ((sample-ls)/(li-ls) if sample<li else (1. if sample<=le else (r0-sample)/(r0-le)))
 actual=float(upper.data.shape_keys.key_blocks["Purse"].value)
 if not math.isfinite(actual) or abs(actual-expected)>1e-6:
  raise ValueError("LIP_NATIVE_PHASE_MISMATCH:"+str(sample))
 dep=bpy.context.evaluated_depsgraph_get()
 tip=cup.matrix_world @ Vector((-.37,-.02,.29))
 distances={}
 for name,obj in (("upper",upper),("lower",lip)):
  ev=obj.evaluated_get(dep)
  mesh=ev.to_mesh()
  try:
   distances[name]=min(((ev.matrix_world @ v.co)-tip).length for v in mesh.vertices)
  finally:
   ev.to_mesh_clear()
 if not all(math.isfinite(x) and x>=0 for x in distances.values()):
  raise ValueError("LIP_NATIVE_DISTANCE")
 lip_measurements.append({"sample":sample,"observed_purse":actual,"expected_purse":expected,
                          "tip_nearest_proxy_vertex_m":distances,"contact":"UNKNOWN"})
print("R03_LIP_NATIVE_PHASE_PASS",len(lip_measurements))
out={
 "schema":"scp.r03.independent_native_readback.v1",
 "status":"MECHANICAL_PROXY_ONLY",
 "frame_count":48,
 "rig_bone_count":len(rig.data.bones),
 "mesh_count":mesh_count,
 "open_cup_rim_top_vertex_count":len(top_radii),
 "open_cup_handle_present":True,
 "straw_lip_nearest_proxy_vertex_m":lip_tip_nearest_m,
 "frame_measurements":measure,
 "prop_phase_measurements":phase_measurements,
 "prop_phase_status":"KINEMATIC_TARGET_ONLY",
 "lip_phase_measurements":lip_measurements,
 "lip_phase_status":"KINEMATIC_TARGET_ONLY_CONTACT_UNKNOWN",
 "anatomical_validity":"UNVERIFIED",
 "actual_swallow_or_liquid":"NONE",
 "physics_contact":"UNVERIFIED",
 "camera_render":"SEPARATE_OBSERVER_REQUIRED"
}
(a.out/"native_readback.json").write_text(json.dumps(out,indent=2)+"\n")
print("R03_NATIVE_RIG_READBACK_PASS",len(measure),mesh_count)
