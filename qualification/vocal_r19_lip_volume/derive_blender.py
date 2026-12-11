"""Experimental derived, source-preserving 48-frame original-fictional lip shape-key DOE.

Operates ONLY on a transient copy of pinned R03 Blender source. It is not a
biological constitutive law, tissue FEM, material calibration, or audio actor.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view

SOURCE_SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
DOSES = (0.0, 0.5, 1.0, 1.25)
Z_MAX = 1.0 / (0.76 * 1.08)


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def weight(purse, dose):
    x, y = 1.0 - 0.24 * purse, 1.0 + 0.08 * purse
    need(0.0 <= purse <= 1.0 and dose in DOSES, 'WEIGHT_BOUNDS')
    return dose * ((1.0 / (x*y)) - 1.0) / (Z_MAX - 1.0)


def coords_and_faces(obj):
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    need(mesh is not None, 'MESH_EVALUATION')
    try:
        vertices = [[float(v) for v in (ev.matrix_world @ x.co)] for x in mesh.vertices]
        faces = []
        for poly in mesh.polygons:
            face = list(poly.vertices)
            for i in range(1, len(face) - 1):
                faces.append([face[0],face[i],face[i+1]])
        return vertices, faces
    finally:
        ev.to_mesh_clear()


def bbox(scene, camera, vertices):
    view = [world_to_camera_view(scene, camera, v) for v in map(lambda x: __import__('mathutils').Vector(x), vertices)]
    return [float(min(v.x for v in view)), float(max(v.x for v in view)),
            float(min(v.y for v in view)), float(max(v.y for v in view))]


def run():
    p = argparse.ArgumentParser()
    for key in ('blend', 'fixture', 'original_raw', 'native_video', 'out'):
        p.add_argument('--'+key.replace('_','-'), required=True, type=Path)
    opts=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    need(bpy.app.version[:3] == (4,5,0), 'WRONG_BPY_VERSION')
    fixture_data=opts.fixture.read_bytes()
    need(hashlib.sha256(fixture_data).hexdigest()==SOURCE_SHA,'ORIGINAL_R02_SOURCE_SHA')
    fixture=json.loads(fixture_data)
    need(fixture['actor']=='fictional_actor_a' and fixture['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC', 'SOURCE_AUTHORITY')
    original=json.loads(opts.original_raw.read_text())
    need(original['source_fixture_sha256']==SOURCE_SHA and original['actor']=='fictional_actor_a' and len(original['frames'])==48,'ORIGINAL_MESH_AUTHORITY')
    need(original['native_blend_sha256']==hashlib.sha256(opts.blend.read_bytes()).hexdigest(),'ORIGINAL_BLEND_SHA')
    need(original['native_video_sha256']==hashlib.sha256(opts.native_video.read_bytes()).hexdigest(),'ORIGINAL_VIDEO_SHA')
    bpy.ops.wm.open_mainfile(filepath=str(opts.blend), load_ui=False)
    scene=bpy.context.scene
    need((scene.render.fps,scene.frame_start,scene.frame_end)==(24,1,48),'SOURCE_FRAME_CLOCK')
    up=bpy.data.objects['R03_UpperLip']
    need(up.type=='MESH' and up.data.shape_keys is not None, 'NO_UPPER_LIP_SHAPE')
    keys=up.data.shape_keys.key_blocks
    need('Basis' in keys and 'Purse' in keys and 'VolumeComp_R19' not in keys,'ORIGINAL_KEY_CHANNELS')
    basis,purse=keys['Basis'],keys['Purse']
    need(len(basis.data)==len(purse.data),'MORPH_TOPOLOGY')
    for i,(b,q) in enumerate(zip(basis.data,purse.data)):
        need(abs(q.co.x - .76*b.co.x)<1e-5 and abs(q.co.y-1.08*b.co.y)<1e-5 and abs(q.co.z-b.co.z)<1e-5, 'UNEXPECTED_ORIGINAL_PURSE_SHAPE_'+str(i))
    comp=up.shape_key_add(name='VolumeComp_R19',from_mix=False)
    for i,v in enumerate(comp.data):v.co.z=basis.data[i].co.z*Z_MAX
    comp.slider_min=0.0;comp.slider_max=1.5
    cameras=[]
    for name in ('R03_FrontCam','R03_ObliqueCam'):
        ob=bpy.data.objects[name]
        need(ob.type=='CAMERA' and ob.data.type=='ORTHO' and ob.data.ortho_scale>0, 'CAMERA_CONTRACT')
        cameras.append(ob)
    optic={c.name:{'world_to_camera_rows':[[float(x) for x in row] for row in c.matrix_world.inverted()],
                    'ortho_scale':float(c.data.ortho_scale),'shift_x':float(c.data.shift_x),'shift_y':float(c.data.shift_y)} for c in cameras}
    need(all(abs(v['shift_x'])<1e-9 and abs(v['shift_y'])<1e-9 for v in optic.values()),'UNSUPPORTED_CAMERA_SHIFT')
    out={'schema':'vocal_r19_original_native_volume_doe_raw.v0',
         'classification':'PUBLIC_ORIGINAL_FICTIONAL_MECHANICAL_PROXY_ONLY',
         'source_input_kind':'SCRIPT_ANNOTATION_NOT_MEDIA','actor':'fictional_actor_a',
         'source_fixture_sha256':SOURCE_SHA,'original_blend_sha256':original['native_blend_sha256'],
         'original_video_sha256':original['native_video_sha256'],
         'original_raw_sha256':hashlib.sha256(opts.original_raw.read_bytes()).hexdigest(),
         'sample_rate_hz':48000,'fps_num':24,'fps_den':1,'geometry_units':'BLENDER_WORLD_UNCALIBRATED',
         'material_status':'NO_CONSTITUTIVE_LAW','anatomy':'UNVERIFIED','contact':'UNKNOWN',
         'acoustic_boundary':'UNMEASURED','source_original_unchanged':True,
         'original_volume_variation_fraction':.17919999685582513,
         'volume_comp_final_z_scale':Z_MAX,'camera_models':optic,'doses':[]}
    original_vertices=[next(m for m in frame['meshes'] if m['component_id']=='R03_UpperLip') for frame in original['frames']]
    for dose in DOSES:
        rec={'dose':dose,'frames':[]}
        for frame in range(1,49):
            scene.frame_set(frame)
            w=float(purse.value)
            k=weight(w,dose)
            comp.value=k
            bpy.context.view_layer.update()
            vertices,triangles=coords_and_faces(up)
            entry={'frame':frame,'source_sample_index':(frame-1)*2000,'purse':w,
                   'volume_key':float(k),'vertices_world_units':vertices,
                   'triangles':triangles,'projected_bboxes':{c.name:bbox(scene,c,vertices) for c in cameras}}
            if dose==0:
                origin=original_vertices[frame-1]
                need(triangles==origin['triangles'] and len(vertices)==len(origin['vertices_world_units']), 'ORIGINAL_FACE_MISMATCH')
                need(max(abs(a-b) for v,u in zip(vertices,origin['vertices_world_units']) for a,b in zip(v,u))<1e-5,'ORIGINAL_POSE_CHANGED')
            rec['frames'].append(entry)
        out['doses'].append(rec)
    opts.out.mkdir(exist_ok=False,parents=True)
    raw=opts.out/'derived-indexed-poses.json'
    with raw.open('x') as f:json.dump(out,f,separators=(',',':'),allow_nan=False);f.write('\n')
    # Only the volume-stable candidate is rendered; original source is preserved.
    for frame in range(1,49):
        scene.frame_set(frame)
        comp.value=weight(float(purse.value),1.0)
        comp.keyframe_insert(data_path='value',frame=frame)
    bpy.ops.wm.save_as_mainfile(filepath=str(opts.out/'derived_volume_candidate.blend'))
    frames=opts.out/'frames';frames.mkdir()
    for frame in range(1,49):
        scene.frame_set(frame);scene.camera=cameras[0]
        scene.render.filepath=str(frames/f'frame_{frame:03d}.png')
        bpy.ops.render.render(write_still=True)
    print('R19_NATIVE_ORIGINAL_BLENDER_DERIVED',len(out['doses']),48,'raw_sha256',hashlib.sha256(raw.read_bytes()).hexdigest())

if __name__=='__main__':run()
