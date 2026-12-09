"""Independent fresh bpy process: reopen actual source-native saved Blender file and measure.
Source actor's semantic labels do not imply biological correctness or sleep diagnosis.
"""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
p=argparse.ArgumentParser()
p.add_argument("--actor",required=True,choices=("lumen","morrow"))
p.add_argument("--out",required=True,type=Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
path=a.out/("r06_%s_native.blend"%a.actor)
assert path.is_file()
bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
scene=bpy.context.scene
assert scene.render.fps==24 and scene.frame_start==1 and scene.frame_end==48
rig=bpy.data.objects["R06_HeadArmature"];j=rig.pose.bones["jaw"]
assert j.rotation_mode=="XYZ" and len(rig.data.bones)==1
jaw=bpy.data.objects["R06_LowerJaw"]
lip=bpy.data.objects["R06_UpperLip"]
assert jaw.vertex_groups.get("jaw") is not None
assert any(m.type=="ARMATURE" and m.object==rig for m in jaw.modifiers)
assert lip.data.shape_keys is not None
assert lip.data.shape_keys.key_blocks.get("Pout") is not None
head=bpy.data.objects["R06_Head"]
assert head.type=="MESH"
def sample(frame):
 scene.frame_set(frame)
 dg=bpy.context.evaluated_depsgraph_get()
 ev=jaw.evaluated_get(dg)
 mesh=ev.to_mesh()
 xyz=[ev.matrix_world @ v.co for v in mesh.vertices]
 cz=sum(v.z for v in xyz)/len(xyz)
 ev.to_mesh_clear()
 k=lip.data.shape_keys.key_blocks["Pout"].value
 lid=bpy.data.objects["R06_Lid_L"].location.z
 iris=bpy.data.objects["R06_Iris_L"].location.x
 tongue=bpy.data.objects["R06_Tongue"].location.y
 return {"frame":frame,"source_sample":(frame-1)*2000,"jaw_x_rad":j.rotation_euler.x,
  "jaw_eval_center_z":cz,"pout":k,"lid_l_z":lid,"iris_l_x":iris,"tongue_y":tongue}
measure=[sample(f) for f in (1,12,25,42,48)]
for row in measure:
 assert all(math.isfinite(v) for k,v in row.items() if k not in ("frame","source_sample"))
rest,pout,yawn,wake,final=measure
assert pout["pout"]>.8 and rest["pout"]==0 and yawn["pout"]<.01
assert yawn["jaw_x_rad"]>rest["jaw_x_rad"]+.25
assert abs(yawn["jaw_eval_center_z"]-rest["jaw_eval_center_z"])>.002
assert yawn["lid_l_z"]<rest["lid_l_z"]-.07
assert wake["lid_l_z"]>rest["lid_l_z"]+.025
assert abs(wake["iris_l_x"]-rest["iris_l_x"])>.02
assert yawn["tongue_y"]<rest["tongue_y"]-.02
assert final["jaw_x_rad"]<yawn["jaw_x_rad"]-.25
report={
 "schema":"scp.r06.native_new_activity_readback.v0",
 "actor":a.actor,"rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
 "observed_source_native_bone_mesh":True,
 "mesh_vertices":len(head.data.vertices),
 "full_48_frame_clock":True,
 "measures":measure,
 "verdict":"NATIVE_MECHANICAL_PROXY_ONLY",
 "unproven":["REAL_YAWNING","SLEEP_STATE","HUMAN_FACS","AIRWAY","SKIN_CONTACT","SPEECH_SYNC","PHYSICAL_ANATOMY"]
}
(a.out/"r06_native_readback.json").write_text(json.dumps(report,indent=2)+"\n")
print("R06_NATIVE_NEW_ACTIVITY_READBACK_PASS",a.actor,len(head.data.vertices))
