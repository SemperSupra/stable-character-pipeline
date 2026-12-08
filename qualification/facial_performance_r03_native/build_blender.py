"""R03 original fictional head+prop native demonstration from pinned R02 event annotations.
Mechanical teaching proxy ONLY. No human/anatomical, swallow, speech, or liquid physics claim.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from phase_schedule import prop_bounds, prop_fraction, lip_bounds, lip_fraction

p=argparse.ArgumentParser()
p.add_argument("--fixture",required=True,type=Path)
p.add_argument("--out",required=True,type=Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out.mkdir(parents=True,exist_ok=True)
data=a.fixture.read_bytes()
fixture=json.loads(data)
assert fixture["schema"]=="scp.face_activity_evidence.v0"
assert fixture["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert fixture["audio_hz"]==48000 and fixture["duration_samples"]==96000
assert fixture["actor"]=="fictional_actor_a" and fixture["activity"]=="straw_sip"
assert [x["id"] for x in fixture["phases"]]==["approach","lip_seal","sip","swallow","retreat"]
assert fixture["source_sha256"]==hashlib.sha256(b"fictional-straw-sip-annotated-event-script-v1\n").hexdigest()

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine="BLENDER_WORKBENCH"
s.render.resolution_x=256
s.render.resolution_y=256
s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
s.render.film_transparent=False
s.render.fps=24
s.frame_start=1
s.frame_end=48
s.display.shading.light="STUDIO"
s.display.shading.color_type="MATERIAL"
s.display.shading.show_shadows=True
s.view_settings.view_transform="Standard"

def material(name,rgba):
 m=bpy.data.materials.new(name);m.diffuse_color=(*rgba,1);return m
skin=material("R03_skin_proxy",(0.73,0.48,0.34))
lips=material("R03_lip_proxy",(0.80,0.17,0.25))
white=material("R03_eye_white",(0.92,0.93,0.91))
black=material("R03_pupil",(0.08,0.10,0.15))
iris_mat=material("R03_iris",(0.24,0.40,0.55))
browmat=material("R03_brow",(0.17,0.11,0.09))
strawmat=material("R03_straw",(0.10,0.65,0.74))
cupmat=material("R03_cup",(0.18,0.48,0.67))
teethmat=material("R03_teeth",(0.97,0.91,0.76))

def sphere(name,loc,scale,mat):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=loc)
 o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat);return o

head=sphere("R03_Head", (0,0,1.56),(.66,.49,.78),skin)
for sign,tag in [(-1,"L"),(1,"R")]:
 sphere("R03_Ear_"+tag,(sign*.63,-.01,1.66),(.14,.14,.23),skin)
 sphere("R03_Cheek_"+tag,(sign*.39,-.37,1.40),(.20,.16,.23),skin)
 sphere("R03_Eye_"+tag,(sign*.26,-.465,1.81),(.17,.11,.13),white)
 sphere("R03_Iris_"+tag,(sign*.26,-.572,1.81),(.077,.035,.079),iris_mat)
 sphere("R03_Pupil_"+tag,(sign*.26,-.601,1.81),(.037,.018,.042),black)
 sphere("R03_Lid_"+tag,(sign*.26,-.540,1.925),(.18,.078,.060),skin)
 sphere("R03_Brow_"+tag,(sign*.26,-.55,2.08),(.17,.046,.033),browmat)
sphere("R03_Nose",(0,-.53,1.63),(.105,.17,.20),skin)

# A real armature deformation channel: lower jaw and lower lip skinned to c_jaw.
bpy.ops.object.armature_add(location=(0,0,0))
rig=bpy.context.object;rig.name="R03_FaceRig"
bpy.ops.object.mode_set(mode="EDIT")
eb=rig.data.edit_bones[0];eb.name="jaw";eb.head=(0,0,1.47);eb.tail=(0,0,1.13)
bpy.ops.object.mode_set(mode="OBJECT")
jawbone=rig.pose.bones["jaw"];jawbone.rotation_mode="XYZ"
def attach_jaw(obj):
 bpy.context.view_layer.objects.active=obj
 bpy.ops.object.select_all(action="DESELECT");obj.select_set(True)
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
 group=obj.vertex_groups.new(name="jaw")
 group.add(list(range(len(obj.data.vertices))),1,"REPLACE")
 modifier=obj.modifiers.new(name="R03_Jaw_Skin",type="ARMATURE")
 modifier.object=rig
 return obj
jaw=attach_jaw(sphere("R03_Jaw",(0,-.28,1.13),(.37,.31,.27),skin))
low=attach_jaw(sphere("R03_LowerLip",(0,-.515,1.27),(.27,.09,.067),lips))
up=sphere("R03_UpperLip",(0,-.52,1.365),(.285,.085,.052),lips)
bpy.context.view_layer.objects.active=up
bpy.ops.object.select_all(action="DESELECT");up.select_set(True)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
up.shape_key_add(name="Basis")
key=up.shape_key_add(name="Purse")
for v in key.data:
 v.co.x*=.76
 v.co.y*=1.08
sphere("R03_UpperTeeth",(0,-.48,1.31),(.18,.065,.035),teethmat)
tongue=sphere("R03_Tongue",(0,-.47,1.25),(.135,.08,.035),lips)

prop=bpy.data.objects.new("R03_CupAssembly",None)
bpy.context.collection.objects.link(prop)
# Real open-rim mesh cup, not the prior solid ellipsoid (visual-QA first RED).
def hollow_cup(name,mat,parent,sides=24):
 rings=[(.165,-.155),(.218,.145),(.190,.145),(.145,-.105)]
 vertices=[(math.cos(2*math.pi*i/sides)*r, math.sin(2*math.pi*i/sides)*r,z)
           for r,z in rings for i in range(sides)]
 faces=[]
 for level in range(3):
  for i in range(sides):
   j=(i+1)%sides
   faces.append((level*sides+i,level*sides+j,(level+1)*sides+j,(level+1)*sides+i))
 faces.append(tuple(reversed(tuple(range(sides)))))
 faces.append(tuple(range(3*sides,4*sides)))
 mesh=bpy.data.meshes.new(name+"_OpenShell")
 mesh.from_pydata(vertices,[],faces);mesh.update()
 mesh.materials.append(mat)
 obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj)
 obj.parent=parent
 assert len(obj.data.vertices)==4*sides and len(obj.data.polygons)>=3*sides
 return obj
cup=hollow_cup("R03_Cup",cupmat,prop)
bpy.ops.mesh.primitive_torus_add(major_segments=24,minor_segments=8,
                               major_radius=.12,minor_radius=.027,
                               location=(.232,0,-.005),rotation=(math.pi/2,0,0))
handle=bpy.context.object;handle.name="R03_CupHandle"
handle.data.materials.append(cupmat);handle.parent=prop
def cylinder(name,start,end,radius,mat,parent):
 a,b=Vector(start),Vector(end);delta=b-a
 bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=radius,depth=delta.length,location=(a+b)/2)
 o=bpy.context.object;o.name=name;o.rotation_euler=delta.to_track_quat("Z","Y").to_euler()
 o.data.materials.append(mat)
 o.parent=parent
 return o
cylinder("R03_Straw",(0,-.02,-.075),(-.37,-.02,.29),.016,strawmat,prop)

def camera(name,where):
 bpy.ops.object.camera_add(location=where)
 o=bpy.context.object;o.name=name
 target=Vector((0,-.15,1.54))
 o.rotation_euler=(target-o.location).to_track_quat("-Z","Y").to_euler()
 o.data.type="ORTHO";o.data.ortho_scale=3.0
 return o
front=camera("R03_FrontCam",(0,-4.6,1.55))
oblique=camera("R03_ObliqueCam",(2.6,-3.9,1.65))

def env(t,start,end,fade):
 return max(0.0,min(1.0,(t-start)/fade,(end-t)/fade))
def clamp(v):return max(0.0,min(1.0,v))
bounds=prop_bounds(fixture)
lip_phase=lip_bounds(fixture)
trace=[]
for f in range(1,49):
 sample=(f-1)*2000
 purse=lip_fraction(sample,lip_phase)
 blink=env(sample,44000,60000,4000)
 brow=env(sample,22000,55000,6000)
 propv=prop_fraction(sample,bounds)
 jawangle=.14-.095*purse+.015*blink
 s.frame_set(f)
 jawbone.rotation_euler.x=jawangle
 jawbone.keyframe_insert(data_path="rotation_euler",frame=f)
 up.data.shape_keys.key_blocks["Purse"].value=purse
 up.data.shape_keys.key_blocks["Purse"].keyframe_insert(data_path="value",frame=f)
 for tag in ("L","R"):
  lid=bpy.data.objects["R03_Lid_"+tag]
  lid.location.z=1.925-.107*blink
  lid.keyframe_insert(data_path="location",frame=f)
  eyebrow=bpy.data.objects["R03_Brow_"+tag]
  eyebrow.location.z=2.08+.035*brow
  eyebrow.keyframe_insert(data_path="location",frame=f)
  iris=bpy.data.objects["R03_Iris_"+tag]
  iris.location.x=(-.26 if tag=="L" else .26)+.026*propv
  iris.keyframe_insert(data_path="location",frame=f)
 prop.location=(.97-.59*propv,-.76+.175*propv,1.055+.02*propv)
 prop.keyframe_insert(data_path="location",frame=f)
 tongue.location.y=-.47-.025*env(sample,38000,55000,5000)
 tongue.keyframe_insert(data_path="location",frame=f)
 trace.append({"frame":f,"sample":sample,"jaw_x_rad":jawangle,"purse":purse,
               "blink":blink,"cup_x":prop.location.x,"inferred_activity":True})
s.frame_set(1)
s.camera=front
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/"synthetic_face_r03.blend"))
bpy.ops.export_scene.gltf(filepath=str(a.out/"synthetic_face_r03.glb"),export_format="GLB",export_animations=True)
frames=a.out/"frames";frames.mkdir(exist_ok=True)
for frame in range(1,49):
 s.frame_set(frame);s.camera=front
 s.render.filepath=str(frames/("frame_%03d.png"%frame))
 bpy.ops.render.render(write_still=True)
for frame in (1,18,26,34):
 for cam in (front,oblique):
  s.frame_set(frame);s.camera=cam
  s.render.filepath=str(a.out/("view_%s_%02d.png"%(cam.name,frame)))
  bpy.ops.render.render(write_still=True)

manifest={
 "schema":"scp.r03.original_native_facial_proxy.v1",
 "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
 "source_kind":"SCRIPT_ANNOTATION_NOT_MEDIA",
 "source_fixture_sha256":hashlib.sha256(data).hexdigest(),
 "source_event_descriptor_sha256":fixture["source_sha256"],
 "source_video_audio_media_present":False,
 "description":"Stylized armature jaw, lip purse shape key, eyelids, brows, pupil proxy, tongue proxy, visibly hollow cup/handle/straw contact-approach proxy; no validated morphology, speech, sipping, swallowing, airtight seal, physical contact or learning.",
 "frames":48,"fps_num":24,"fps_den":1,"audio_hz":48000,
 "actor":fixture["actor"],"activity":fixture["activity"],
 "rig_bones":len(rig.data.bones),
 "mesh_objects":sum(o.type=="MESH" for o in bpy.data.objects),
 "prop_schedule_bounds_samples":list(bounds),
 "prop_schedule_status":"AUTHORED_KINEMATIC_TARGET_NOT_MEASURED_CONTACT",
 "lip_schedule_bounds_samples":list(lip_phase),
 "lip_schedule_status":"AUTHORED_PROXY_TARGET_ASSUMED_RELEASE_NOT_MEASURED_SEAL",
 "trace":trace
}
(a.out/"source_native_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print("R03_SOURCE_ORIGINAL_NATIVE_PRODUCER_FINISHED",len(trace),manifest["rig_bones"],manifest["mesh_objects"])
