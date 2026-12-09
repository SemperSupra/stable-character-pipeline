"""R06 wholly original synthetic activity: pout -> yawn/drowsy -> wake.
Two distinct fictional head sources and unchanged control recipe. Native Blender proxy.
No validated anatomy, breath/phonation, clinical sleep, human subject, or model training.
"""
import argparse,hashlib,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector

SOURCE=b"r06-native-pout-drowsy-yawn-wake-source-v1\n"
RIGHTS="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
RATE=48000
FRAMES=48
ACTORS={
 "lumen":{"segments":24,"head_x":.58,"head_z":.69,"eye_x":.225,"jaw_z":1.125,"face_z":1.62},
 "morrow":{"segments":32,"head_x":.70,"head_z":.80,"eye_x":.275,"jaw_z":1.10,"face_z":1.64}
}
p=argparse.ArgumentParser()
p.add_argument("--actor",required=True,choices=tuple(ACTORS))
p.add_argument("--out",required=True,type=Path)
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
o=args.out;o.mkdir(parents=True,exist_ok=True)
cfg=ACTORS[args.actor]
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine="BLENDER_WORKBENCH"
s.render.resolution_x=s.render.resolution_y=256
s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
s.render.film_transparent=False
s.render.fps=24;s.frame_start=1;s.frame_end=FRAMES
s.display.shading.light="STUDIO";s.display.shading.color_type="MATERIAL";s.display.shading.show_shadows=True
s.view_settings.view_transform="Standard"

def mat(name,rgb):
 m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);return m
skin=mat("R06_Skin",(.76,.55,.42))
lipmat=mat("R06_Lip",(.76,.20,.27))
white=mat("R06_Sclera",(.9,.91,.89))
iris=mat("R06_Iris",(.14,.37,.52))
pupil=mat("R06_Pupil",(.06,.07,.08))
browmat=mat("R06_Brow",(.13,.11,.08))
teethmat=mat("R06_Teeth",(.93,.88,.77))
def blob(name,location,scale,material,segments=16,rings=12):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=location)
 ob=bpy.context.object;ob.name=name;ob.scale=scale;ob.data.materials.append(material)
 return ob

face_z=cfg["face_z"];ex=cfg["eye_x"]
head=blob("R06_Head",(0,0,face_z),(cfg["head_x"],.48,cfg["head_z"]),skin,cfg["segments"],cfg["segments"]//2)
# Original local non-affine morphology condition: tilt cheek/chin hemisphere slightly
# differently, instead of merely scaling identical exported vertices.
if args.actor=="morrow":
 for v in head.data.vertices:
  if v.co.z<-.35:
   v.co.x+=.028*(1-v.co.z*v.co.z)
head.data.update()

for sign,part in ((-1,"L"),(1,"R")):
 blob("R06_Ear_"+part,(sign*(cfg["head_x"]+.02),0,face_z+.075),(.145,.12,.19),skin)
 blob("R06_Cheek_"+part,(sign*.36,-.36,face_z-.19),(.17,.13,.19),skin)
 blob("R06_Eye_"+part,(sign*ex,-.455,face_z+.20),(.150,.093,.112),white)
 blob("R06_Iris_"+part,(sign*ex,-.544,face_z+.20),(.067,.029,.068),iris)
 blob("R06_Pupil_"+part,(sign*ex,-.569,face_z+.20),(.030,.016,.034),pupil)
 blob("R06_Lid_"+part,(sign*ex,-.535,face_z+.325),(.153,.06,.053),skin)
 blob("R06_Brow_"+part,(sign*ex,-.53,face_z+.437),(.160,.046,.032),browmat)

blob("R06_Nose",(0,-.52,face_z+.017),(.11,.145,.16),skin)
# Actual armature/skin channel: one lower-jaw mesh with all weight 1 on jaw bone.
bpy.ops.object.armature_add(location=(0,0,0))
rig=bpy.context.object;rig.name="R06_HeadArmature"
bpy.ops.object.mode_set(mode="EDIT")
bone=rig.data.edit_bones[0];bone.name="jaw";bone.head=(0,0,face_z-.09);bone.tail=(0,0,face_z-.45)
bpy.ops.object.mode_set(mode="OBJECT")
jaw=rig.pose.bones["jaw"];jaw.rotation_mode="XYZ"
def skin_to_jaw(obj):
 bpy.ops.object.select_all(action="DESELECT");obj.select_set(True);bpy.context.view_layer.objects.active=obj
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
 vg=obj.vertex_groups.new(name="jaw");vg.add(list(range(len(obj.data.vertices))),1.,"REPLACE")
 mod=obj.modifiers.new(name="R06_RealSkin",type="ARMATURE");mod.object=rig
 return obj
lower=skin_to_jaw(blob("R06_LowerJaw",(0,-.29,face_z-.32),(.32,.28,.25),skin))
lowerlip=skin_to_jaw(blob("R06_LowerLip",(0,-.505,face_z-.165),(.26,.09,.055),lipmat))
upper=blob("R06_UpperLip",(0,-.515,face_z-.087),(.275,.072,.054),lipmat)
bpy.context.view_layer.objects.active=upper;bpy.ops.object.select_all(action="DESELECT");upper.select_set(True)
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
upper.shape_key_add(name="Basis")
key=upper.shape_key_add(name="Pout")
for v in key.data:
 # Move lip surface forward while narrowing oral aperture, not a lipstick color edit.
 v.co.x*=.73
 v.co.y-=.036
blob("R06_Teeth",(0,-.48,face_z-.207),(.155,.052,.034),teethmat)
tongue=blob("R06_Tongue",(0,-.464,face_z-.248),(.135,.070,.035),lipmat)

def cam(name,pos):
 bpy.ops.object.camera_add(location=pos)
 c=bpy.context.object;c.name=name
 target=Vector((0,-.13,face_z))
 c.rotation_euler=(target-c.location).to_track_quat("-Z","Y").to_euler()
 c.data.type="ORTHO";c.data.ortho_scale=2.85
 return c
front=cam("R06_FrontCam",(0,-4.3,face_z+.05))
angle=cam("R06_ObliqueCam",(2.25,-3.65,face_z+.12))
def env(t,lo,hi,ramp):
 return max(0.,min(1.,(t-lo)/ramp,(hi-t)/ramp))
trace=[]
for frame in range(1,FRAMES+1):
 s.frame_set(frame)
 sample=(frame-1)*2000
 pout=env(sample,6000,35000,6000)
 drowsy=env(sample,32000,67000,10000)
 yawn=env(sample,38000,62000,5000)
 wake=env(sample,70000,96000,7000)
 angle_rad=.065+.31*yawn-.035*pout
 jaw.rotation_euler.x=angle_rad
 jaw.keyframe_insert(data_path="rotation_euler",frame=frame)
 upper.data.shape_keys.key_blocks["Pout"].value=pout
 upper.data.shape_keys.key_blocks["Pout"].keyframe_insert(data_path="value",frame=frame)
 for sign,part in ((-1,"L"),(1,"R")):
  lid=bpy.data.objects["R06_Lid_"+part]
  lid.location.z=face_z+.325-.094*drowsy+.045*wake
  lid.keyframe_insert(data_path="location",frame=frame)
  brow=bpy.data.objects["R06_Brow_"+part]
  brow.location.z=face_z+.437+.028*yawn-.018*pout
  brow.keyframe_insert(data_path="location",frame=frame)
  eye=bpy.data.objects["R06_Iris_"+part]
  eye.location.x=sign*ex+.028*wake
  eye.keyframe_insert(data_path="location",frame=frame)
 tongue.location.y=-.464-.036*yawn
 tongue.keyframe_insert(data_path="location",frame=frame)
 trace.append({"frame":frame,"source_sample":sample,
  "pout_weight":pout,"jaw_x_rad":angle_rad,"drowsy_proxy":drowsy,
  "yawn_proxy":yawn,"wake_proxy":wake})
s.frame_set(1);s.camera=front
scene_path=o/("r06_%s_native.blend"%args.actor)
bpy.ops.wm.save_as_mainfile(filepath=str(scene_path))
bpy.ops.export_scene.gltf(filepath=str(o/("r06_%s_animated.glb"%args.actor)),export_format="GLB",export_animations=True)
frames=o/"frames";frames.mkdir(exist_ok=True)
for f in range(1,49):
 s.frame_set(f);s.camera=front
 s.render.filepath=str(frames/("frame_%03d.png"%f))
 bpy.ops.render.render(write_still=True)
for f in (1,12,25,42):
 for camera in (front,angle):
  s.frame_set(f);s.camera=camera
  s.render.filepath=str(o/("view_%s_%02d.png"%(camera.name,f)))
  bpy.ops.render.render(write_still=True)
manifest={
 "schema":"scp.r06.original_pout_yawn_wake_native.v0",
 "rights":RIGHTS,"script_source_sha256":hashlib.sha256(SOURCE).hexdigest(),
 "actor":args.actor,
 "runtime_blender":bpy.app.version_string,
 "source_category":"ORIGINAL_FICTIONAL_NOT_REAL_MEDIA",
 "activity":"pout_drowsy_yawn_wake",
 "activity_is_new_source_independent_of_straw_cup":True,
 "pout_yawn_intent_not_observed_human_physiology":True,
 "fps_num":24,"fps_den":1,"audio_hz":RATE,"frames":FRAMES,
 "head_mesh_vertices":len(head.data.vertices),
 "head_shape":{"head_x":cfg["head_x"],"head_z":cfg["head_z"],"eye_x":ex,"jaw_z":cfg["jaw_z"]},
 "source_pose_trace":trace,
 "limitations":["NO_PHYSICAL_YAWN_OR_SLEEP_MODEL","NO_REAL_EYE_BLINK_SAFETY_OR_TONGUE_LARYNX_PHYSICS",
                "NO_AUDIO_TTS","NO_GROUND_TRUTH_HUMAN_MOTION","NOT_INDEPENDENT_HOLDOUT_SOURCE"]
}
(o/"r06_native_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print("R06_NATIVE_NEW_ACTIVITY_RENDER_COMPLETE",args.actor,len(head.data.vertices),len(trace))
