"""Cold Blender 4.5 source-registered counterfactual camera geometry observer.
Real evaluated source/derived mesh coordinates are independently measured
upstream; this samples actual Blender orthographic camera projection, NOT pixels.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import math
import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

SOURCE_SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
PROFILES = ('R03_FrontCam', 'R03_ObliqueCam', 'R21_FrontYawPlus20', 'R21_FrontYawMinus20',
            'R21_FrontZoom080', 'R21_ObliqueZoom120')


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def copy_camera(src, name, s):
    obj = src.copy()
    obj.data = src.data.copy()
    obj.name = name
    s.collection.objects.link(obj)
    return obj


def profiles(scene):
    f = bpy.data.objects['R03_FrontCam']
    o = bpy.data.objects['R03_ObliqueCam']
    need(f.type == o.type == 'CAMERA' and f.data.type == o.data.type == 'ORTHO', 'CAMERA_SOURCE_KIND')
    cams = {'R03_FrontCam': f, 'R03_ObliqueCam': o}
    target = Vector((0., -.15, 1.54))
    for key, angle in (('R21_FrontYawPlus20', 20.), ('R21_FrontYawMinus20', -20.)):
        cam = copy_camera(f, key, scene)
        rot = Matrix.Rotation(math.radians(angle), 4, 'Z')
        cam.location = target + rot.to_3x3() @ (f.location - target)
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cams[key] = cam
    cam = copy_camera(f, 'R21_FrontZoom080', scene)
    cam.data.ortho_scale = f.data.ortho_scale * 0.8
    cams[cam.name] = cam
    cam = copy_camera(o, 'R21_ObliqueZoom120', scene)
    cam.data.ortho_scale = o.data.ortho_scale * 1.2
    cams[cam.name] = cam
    bpy.context.view_layer.update()
    return cams


def bbox(scene, cam, points):
    uv = [world_to_camera_view(scene, cam, Vector(v)) for v in points]
    need(all(math.isfinite(x) for v in uv for x in (v.x, v.y)), 'BAD_SOURCE_PROJECTION')
    return [float(min(v.x for v in uv)), float(max(v.x for v in uv)),
            float(min(v.y for v in uv)), float(max(v.y for v in uv))]


def main():
    p = argparse.ArgumentParser()
    for k in ('blend', 'fixture', 'video', 'source_raw', 'derived_raw', 'baseline_camera', 'out'):
        p.add_argument('--' + k.replace('_', '-'), required=True, type=Path)
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    need(bpy.app.version[:3] == (4, 5, 0), 'WRONG_BPY')
    need(hashlib.sha256(a.fixture.read_bytes()).hexdigest() == SOURCE_SHA, 'FIXTURE_BYTES')
    src = json.loads(a.source_raw.read_text())
    d = json.loads(a.derived_raw.read_text())
    old_cam = json.loads(a.baseline_camera.read_text())
    need(src['schema'] == 'vocal_r18_native_evaluated_mesh_raw.v0' and d['schema'] == 'vocal_r19_original_native_volume_doe_raw.v0', 'SOURCE_SCHEMA')
    need(src['source_fixture_sha256'] == d['source_fixture_sha256'] == old_cam['source_fixture_sha256'] == SOURCE_SHA, 'SOURCE_FAMILY')
    need(src['native_blend_sha256'] == d['original_blend_sha256'] == old_cam['original_blend_sha256'] == hashlib.sha256(a.blend.read_bytes()).hexdigest(), 'ORIGINAL_BLEND_IDENTITY')
    need(src['native_video_sha256'] == d['original_video_sha256'] == old_cam['original_video_sha256'] == hashlib.sha256(a.video.read_bytes()).hexdigest(), 'ORIGINAL_VIDEO_IDENTITY')
    need(d['original_raw_sha256'] == old_cam['original_raw_sha256'] == hashlib.sha256(a.source_raw.read_bytes()).hexdigest(), 'ORIGINAL_GEOMETRY_IDENTITY')
    dose = [v for v in d['doses'] if v['dose'] == 1.0]
    need(len(dose) == 1 and len(dose[0]['frames']) == len(src['frames']) == 48, 'DOSE_OR_FRAMES')
    bpy.ops.wm.open_mainfile(filepath=str(a.blend), load_ui=False)
    scene = bpy.context.scene
    need((scene.render.fps, scene.frame_start, scene.frame_end, scene.render.resolution_x, scene.render.resolution_y) == (24,1,48,256,256), 'CAMERA_CLOCK')
    cams = profiles(scene)
    need(set(cams) == set(PROFILES), 'CAMERA_PROFILE_SET')
    out = {'schema': 'vocal_r21_original_camera_profile_readback.v0',
           'status': 'UNQUALIFIED_OOD_VIEW_GEOMETRY_MEASURED',
           'source_fixture_sha256': SOURCE_SHA,
           'original_blend_sha256': src['native_blend_sha256'],
           'original_video_sha256': src['native_video_sha256'],
           'original_raw_sha256': hashlib.sha256(a.source_raw.read_bytes()).hexdigest(),
           'derived_raw_sha256': hashlib.sha256(a.derived_raw.read_bytes()).hexdigest(),
           'baseline_camera_sha256': hashlib.sha256(a.baseline_camera.read_bytes()).hexdigest(),
           'sample_rate_hz':48000, 'fps_num':24, 'fps_den':1, 'width':256, 'height':256,
           'camera_profiles':{},'frames':[],
           'anatomy':'UNVERIFIED','contact':'UNKNOWN','pressure_flow':'UNMEASURED',
           'camera_calibration':'FIXED_ORIGINAL_VIEWS_ONLY',
           'source_family':'R02_FICTIONAL_ANNOTATION_NOT_ACOUSTIC_VOICE'}
    for key, cam in cams.items():
        cam.matrix_world = cam.matrix_world.copy()
        out['camera_profiles'][key] = {
            'camera_kind':'ORIGINAL_QUALIFIED_PROFILE' if key in PROFILES[:2] else 'OOD_EXPERIMENTAL_PROFILE',
            'inverse_world_rows':[[float(x) for x in row] for row in cam.matrix_world.inverted()],
            'ortho_scale':float(cam.data.ortho_scale),
            'shift_x':float(cam.data.shift_x), 'shift_y':float(cam.data.shift_y)
        }
        if key in old_cam['camera_models']:
            old = old_cam['camera_models'][key]
            now = out['camera_profiles'][key]
            need(abs(now['ortho_scale']-old['ortho_scale']) < 1e-9 and
                 max(abs(now['inverse_world_rows'][i][j]-old['inverse_world_rows'][i][j]) for i in range(4) for j in range(4)) < 1e-6,
                 'ORIGINAL_CAMERA_MUTATION')
    for i, orig in enumerate(src['frames']):
        scene.frame_set(i+1)
        aorig = next(m for m in orig['meshes'] if m['component_id'] == 'R03_UpperLip')
        aderived = dose[0]['frames'][i]
        need(orig['frame'] == aderived['frame'] == i+1 and orig['sample_index'] == aderived['source_sample_index'] == i*2000, 'SOURCE_FRAME_CLOCK')
        need(aorig['triangles'] == aderived['triangles'], 'SOURCE_FACE_TOPOLOGY')
        row = {'frame':i+1, 'source_sample_index':i*2000,
               'source_vertices':aorig['vertices_world_units'],
               'derived_vertices':aderived['vertices_world_units'], 'profiles':{}}
        for name, cam in cams.items():
            row['profiles'][name] = {'source_bbox': bbox(scene,cam,aorig['vertices_world_units']),
                                     'derived_bbox': bbox(scene,cam,aderived['vertices_world_units'])}
        out['frames'].append(row)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open('x') as f:
        json.dump(out,f,separators=(',',':'),allow_nan=False)
        f.write('\n')
    print('R21_B_NATIVE_BLENDER_48_FRAME_SIX_CAMERA_PROJECTED',len(out['frames']),
          len(out['camera_profiles']),hashlib.sha256(a.out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
