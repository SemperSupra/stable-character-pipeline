#!/usr/bin/env python3
"""Independent camera-matrix and OOD admissibility oracle; never anatomy."""
if not __debug__:
    raise RuntimeError('optimized Python disables R21-B camera OOD geometry evidence checks')
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

SHA='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
FIXED=('R03_FrontCam','R03_ObliqueCam')
OOD=('R21_FrontYawPlus20','R21_FrontYawMinus20','R21_FrontZoom080','R21_ObliqueZoom120')
PROFILES=FIXED+OOD


def check(good,reason):
    if not good:
        raise AssertionError(reason)


def computed_bbox(vertices,camera):
    matrix=camera['inverse_world_rows']
    scale=camera['ortho_scale']
    check(type(scale) is float and .1<scale<100 and len(matrix)==4
          and all(len(row)==4 and all(type(v) is float and math.isfinite(v) for v in row) for row in matrix), 'CAMERA_MATRIX')
    check(camera['shift_x']==camera['shift_y']==0., 'UNSUPPORTED_CAMERA_SHIFT')
    xy=[]
    for v in vertices:
        check(len(v)==3 and all(type(c) is float and math.isfinite(c) for c in v), 'SOURCE_VERTEX')
        w=v+[1.]
        c=[math.fsum(a*b for a,b in zip(row,w)) for row in matrix]
        check(abs(c[3]-1.)<1e-5, 'NONAFFINE_VIEW')
        xy.append((.5+c[0]/scale,.5+c[1]/scale))
    return [min(q[0] for q in xy),max(q[0] for q in xy),min(q[1] for q in xy),max(q[1] for q in xy)]


def policy(r):
    check(r['schema']=='vocal_r21_original_camera_profile_readback.v0' and
          r['status']=='UNQUALIFIED_OOD_VIEW_GEOMETRY_MEASURED', 'SCHEMA_STATUS')
    check(r['source_fixture_sha256']==SHA and
          r['source_family']=='R02_FICTIONAL_ANNOTATION_NOT_ACOUSTIC_VOICE', 'SOURCE_CUSTODY')
    check(r['anatomy']=='UNVERIFIED' and r['contact']=='UNKNOWN'
          and r['pressure_flow']=='UNMEASURED' and r['camera_calibration']=='FIXED_ORIGINAL_VIEWS_ONLY', 'BIOLOGICAL_OR_OOD_FALSE_PASS')
    check(type(r['sample_rate_hz']) is int and type(r['fps_num']) is int and type(r['fps_den']) is int
          and (r['sample_rate_hz'],r['fps_num'],r['fps_den'])==(48000,24,1)
          and (r['width'],r['height'])==(256,256), 'FRAME_CLOCK')
    check(tuple(r['camera_profiles'])==PROFILES, 'CAMERA_PROFILE_ID')
    check(len(r['frames'])==48, 'SOURCE_FRAMES')
    maxshift={x:0. for x in PROFILES}
    for index,f in enumerate(r['frames']):
        check(type(f['frame']) is int and type(f['source_sample_index']) is int
              and (f['frame'],f['source_sample_index'])==(index+1,index*2000), 'SAMPLE_FRAME_CLOCK')
        check(f['profiles'].keys()==set(PROFILES), 'FRAME_PROFILE_COMPLETENESS')
        check(len(f['source_vertices'])==len(f['derived_vertices'])>=4, 'MESH_IDENTITY')
        for key in PROFILES:
            meta=r['camera_profiles'][key]
            check(meta['camera_kind']==('ORIGINAL_QUALIFIED_PROFILE' if key in FIXED else 'OOD_EXPERIMENTAL_PROFILE'), 'UNQUALIFIED_CAMERA_PROMOTION')
            for dataset,expected in (('source_vertices','source_bbox'),('derived_vertices','derived_bbox')):
                observed=computed_bbox(f[dataset],meta)
                original=f['profiles'][key][expected]
                check(len(original)==4 and all(type(x) is float and math.isfinite(x) for x in original), 'FRAME_BBOX')
                check(max(abs(a-b) for a,b in zip(observed,original))<3e-5, 'INDEPENDENT_CAMERA_PROJECTION_MISMATCH')
            old=f['profiles'][key]['source_bbox'];new=f['profiles'][key]['derived_bbox']
            shift=max(abs(a-b) for a,b in zip(old,new))*256
            maxshift[key]=max(maxshift[key],shift)
    check(max(maxshift[k] for k in FIXED)<=2., 'FIXED_PROFILE_SOURCE_DOSE_OUTSIDE_R20')
    return {'schema':'vocal_r21_camera_ood_independent.v0',
            'source_frames':len(r['frames']), 'original_views':list(FIXED),
            'original_view_max_px':{k:round(maxshift[k],6) for k in FIXED},
            'experimental_views':list(OOD),
            'experimental_view_max_px':{k:round(maxshift[k],6) for k in OOD},
            'experimental_view_status':'HOLD_UNQUALIFIED_CAMERA_PROFILES',
            'original_status':'MEASURED_ORIGINAL_PROFILE_GEOMETRY_ONLY',
            'anatomy_contact_acoustics':'UNVERIFIED'}


def false_accepts(r):
    changes=[
        ('forged_source',lambda x:x.__setitem__('source_fixture_sha256','0'*64)),
        ('fake_anatomy',lambda x:x.__setitem__('anatomy','VERIFIED')),
        ('fake_camera_cert',lambda x:x.__setitem__('camera_calibration','CALIBRATED_ANY_CAMERA')),
        ('wrong_rate_type',lambda x:x.__setitem__('fps_den',True)),
        ('shift_frame',lambda x:x['frames'][12].__setitem__('source_sample_index',24001)),
        ('missing_camera',lambda x:x['camera_profiles'].pop(OOD[-1])),
        ('fake_ood_promotion',lambda x:x['camera_profiles'][OOD[0]].__setitem__('camera_kind','ORIGINAL_QUALIFIED_PROFILE')),
        ('camera_matrix_forge',lambda x:x['camera_profiles'][FIXED[0]]['inverse_world_rows'][0].__setitem__(0,4.)),
        ('bad_projection',lambda x:x['frames'][17]['profiles'][FIXED[0]]['source_bbox'].__setitem__(0,123.)),
        ('nonfinite_mesh',lambda x:x['frames'][20]['derived_vertices'][0].__setitem__(0,float('nan'))),
        ('false_contact',lambda x:x.__setitem__('contact','ACCEPTED')),
    ]
    for name,effect in changes:
        variant=copy.deepcopy(r)
        effect(variant)
        try:policy(variant)
        except AssertionError:pass
        else:raise AssertionError('FALSE_CAMERA_ADMISSION_'+name)
    return len(changes)


def main():
    if len(sys.argv)!=5:
        raise SystemExit('usage: oracle.py <camera.json> <fixture.json> <source.blend> <source.mp4>')
    path,fixture,blend,video=map(Path,sys.argv[1:])
    r=json.loads(path.read_text())
    check(r['source_fixture_sha256']==hashlib.sha256(fixture.read_bytes()).hexdigest(),'FIXTURE_BYTES')
    check(r['original_blend_sha256']==hashlib.sha256(blend.read_bytes()).hexdigest(), 'BLEND_BYTES')
    check(r['original_video_sha256']==hashlib.sha256(video.read_bytes()).hexdigest(), 'VIDEO_BYTES')
    out=policy(r)
    out['mutants_rejected']=false_accepts(r)
    print('PASS_R21_B_ACTUAL_NATIVE_CAMERA_MATRICES_OOD_HOLD',json.dumps(out,sort_keys=True))


if __name__=='__main__':main()
