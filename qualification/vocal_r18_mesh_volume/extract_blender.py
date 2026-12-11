"""Cold Blender 4.5 extraction of ACTUAL evaluated fictional R03 mesh vertices.
Separate from original source producer; no anatomical/material solver.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy

p=argparse.ArgumentParser()
p.add_argument('--blend',required=True,type=Path)
p.add_argument('--fixture',required=True,type=Path)
p.add_argument('--video',required=True,type=Path)
p.add_argument('--out',required=True,type=Path)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
for path in (args.blend,args.fixture,args.video):
    if not path.is_file():raise RuntimeError('MISSING_SOURCE_FILE')
fixture_bytes=args.fixture.read_bytes()
fixture=json.loads(fixture_bytes)
if fixture['rights']!='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' or fixture['audio_hz']!=48000 or fixture['duration_samples']!=96000 or fixture['actor']!='fictional_actor_a':
    raise RuntimeError('WRONG_SOURCE_FIXTURE')
if hashlib.sha256(fixture_bytes).hexdigest()!='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a':
    raise RuntimeError('ORIGINAL_R02_FIXTURE_BYTES_CHANGED')
assert bpy.app.version[:3]==(4,5,0),bpy.app.version_string
bpy.ops.wm.open_mainfile(filepath=str(args.blend),load_ui=False)
scene=bpy.context.scene
if (scene.render.fps,scene.frame_start,scene.frame_end)!=(24,1,48):
    raise RuntimeError('BLENDER_SAMPLE_CLOCK_MISMATCH')
components=('R03_UpperLip','R03_LowerLip','R03_Cup')
raw={
 'schema':'vocal_r18_native_evaluated_mesh_raw.v0',
 'rights':'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC',
 'actor':'fictional_actor_a',
 'source_input_kind':'SCRIPT_ANNOTATION_NOT_MEDIA',
 'source_fixture_sha256':hashlib.sha256(fixture_bytes).hexdigest(),
 'source_descriptor_sha256':fixture['source_sha256'],
 'native_blend_sha256':hashlib.sha256(args.blend.read_bytes()).hexdigest(),
 'native_video_sha256':hashlib.sha256(args.video.read_bytes()).hexdigest(),
 'sample_rate_hz':48000,
 'fps_num':24,'fps_den':1,
 'material_model_status':'NO_MEASURED_CONSTITUTIVE_LAW',
 'acoustic_boundary_status':'UNMEASURED',
 'anatomical_status':'UNVERIFIED',
 'contact_status':'UNKNOWN',
 'mesh_components':list(components),
 'frames':[]
}
for frame in range(1,49):
    scene.frame_set(frame)
    dep=bpy.context.evaluated_depsgraph_get()
    entry={'frame':frame,'sample_index':(frame-1)*2000,
           'purse':float(bpy.data.objects['R03_UpperLip'].data.shape_keys.key_blocks['Purse'].value),
           'meshes':[]}
    for name in components:
        obj=bpy.data.objects.get(name)
        if obj is None or obj.type!='MESH':raise RuntimeError('MISSING_MESH_'+name)
        ev=obj.evaluated_get(dep)
        mesh=ev.to_mesh()
        if mesh is None:raise RuntimeError('EVALUATION_FAILED_'+name)
        try:
            verts=[list(map(float,ev.matrix_world @ v.co)) for v in mesh.vertices]
            triangles=[]
            for poly in mesh.polygons:
                face=list(poly.vertices)
                for j in range(1,len(face)-1):
                    triangles.append([face[0],face[j],face[j+1]])
            entry['meshes'].append({'component_id':name,'vertices_world_units':verts,'triangles':triangles})
        finally:
            ev.to_mesh_clear()
    raw['frames'].append(entry)
raw['geometry_units']='BLENDER_WORLD_UNCALIBRATED'
args.out.parent.mkdir(parents=True,exist_ok=True)
with args.out.open('x') as out:
    json.dump(raw,out,separators=(',',':'),allow_nan=False)
    out.write('\n')
print('R18_NATIVE_COLD_EVALUATED_3D_MESH_FRAMES',len(raw['frames']),'components',','.join(components),'raw_sha256',hashlib.sha256(args.out.read_bytes()).hexdigest())
