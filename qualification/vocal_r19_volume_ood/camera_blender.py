"""Read ONLY original fictional R03 camera matrices and front source ROI.

Fresh Blender observer; original animation/rig must remain unmodified.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view

SOURCE_SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
p=argparse.ArgumentParser()
for arg in ('blend','fixture','video','raw','out'):
    p.add_argument('--'+arg,required=True,type=Path)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
for src in (a.blend,a.fixture,a.video,a.raw):
    if not src.is_file():raise RuntimeError('SOURCE_INPUT_MISSING')
if hashlib.sha256(a.fixture.read_bytes()).hexdigest()!=SOURCE_SHA:raise RuntimeError('SOURCE_FIXTURE_MISMATCH')
if bpy.app.version[:3]!=(4,5,0):raise RuntimeError('WRONG_BPY')
raw=json.loads(a.raw.read_text())
if raw['native_blend_sha256']!=hashlib.sha256(a.blend.read_bytes()).hexdigest():raise RuntimeError('BLEND_PROVENANCE')
if raw['native_video_sha256']!=hashlib.sha256(a.video.read_bytes()).hexdigest():raise RuntimeError('VIDEO_PROVENANCE')
bpy.ops.wm.open_mainfile(filepath=str(a.blend),load_ui=False)
s=bpy.context.scene
if (s.render.fps,s.render.resolution_x,s.render.resolution_y,s.frame_start,s.frame_end)!=(24,256,256,1,48):
    raise RuntimeError('ORIGINAL_VIEW_CLOCK')
s.frame_set(1)
up=bpy.data.objects['R03_UpperLip']
eval=up.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=eval.to_mesh()
if mesh is None:raise RuntimeError('ORIGINAL_UPPER_LIP')
try:
    points=[eval.matrix_world @ v.co for v in mesh.vertices]
finally:eval.to_mesh_clear()
result={'schema':'vocal_r19_actual_original_camera.v0','source_fixture_sha256':SOURCE_SHA,
        'original_blend_sha256':raw['native_blend_sha256'],'original_video_sha256':raw['native_video_sha256'],
        'original_raw_sha256':hashlib.sha256(a.raw.read_bytes()).hexdigest(),
        'sample_rate_hz':48000,'fps_num':24,'fps_den':1,'width':256,'height':256,
        'camera_models':{}}
for name in ('R03_FrontCam','R03_ObliqueCam'):
    camera=bpy.data.objects[name]
    if camera.type!='CAMERA' or camera.data.type!='ORTHO':raise RuntimeError('NONORTHO_CAMERA')
    projected=[world_to_camera_view(s,camera,v) for v in points]
    bbox=[float(min(x.x for x in projected)),float(max(x.x for x in projected)),
          float(min(x.y for x in projected)),float(max(x.y for x in projected))]
    result['camera_models'][name]={
      'inverse_world_rows':[[float(x) for x in row] for row in camera.matrix_world.inverted()],
      'ortho_scale':float(camera.data.ortho_scale),
      'shift_x':float(camera.data.shift_x),'shift_y':float(camera.data.shift_y),
      'frame1_native_bbox':bbox}
a.out.parent.mkdir(parents=True,exist_ok=True)
with a.out.open('x') as out:json.dump(result,out,separators=(',',':'),allow_nan=False);out.write('\n')
print('R19_NATIVE_ORIGINAL_BLENDER_CAMERA',','.join(result['camera_models']))
