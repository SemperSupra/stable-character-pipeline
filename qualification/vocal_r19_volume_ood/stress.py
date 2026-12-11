#!/usr/bin/env python3
"""Independent actual-source 3D volume-only adversaries with 2D camera veto.

Proves why even a source-original closed constant-volume proxy does not imply
correct visible morphology, tissue state, anatomical identity or contact.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables R19-B visual-geometric evidence checks')
import collections
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

SOURCE_SHA='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
FRAMES=(1,18,26,34,48)
TRANSFORMS=('screen_translate','xy_anisotropic','depth_to_height','z_shear')

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def exactint(x):return type(x) is int

def signed_volume(points,faces):
    check(4<=len(points)<=1500 and 4<=len(faces)<=3000,'MESH_COUNT')
    check(all(type(p) is list and len(p)==3 and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<1000 for x in p) for p in points),'MESH_VERTEX')
    center=[math.fsum(p[i] for p in points)/len(points) for i in range(3)]
    tris=[];edges=collections.Counter();signed=collections.Counter()
    for tri in faces:
        check(type(tri) is list and len(tri)==3 and len(set(tri))==3 and all(exactint(x) and 0<=x<len(points) for x in tri),'MESH_FACE')
        ids=tri
        p,q,r=[[points[k][j]-center[j] for j in range(3)] for k in ids]
        tris.append((p[0]*(q[1]*r[2]-q[2]*r[1])+p[1]*(q[2]*r[0]-q[0]*r[2])+p[2]*(q[0]*r[1]-q[1]*r[0]))/6)
        for a,b in ((ids[0],ids[1]),(ids[1],ids[2]),(ids[2],ids[0])):
            edge=tuple(sorted((a,b)));edges[edge]+=1;signed[edge]+=1 if a<b else -1
    check(all(n==2 and signed[k]==0 for k,n in edges.items()),'TOPOLOGY_OR_WINDING')
    v=math.fsum(tris)
    check(v>1e-12 and math.isfinite(v),'INVERTED_VOLUME')
    return v

def project(points,camera):
    m=camera['inverse_world_rows'];scale=camera['ortho_scale']
    check(len(m)==4 and all(len(row)==4 and all(type(v) in (float,int) and math.isfinite(v) for v in row) for row in m),'CAMERA_MATRIX')
    check(type(scale) in (float,int) and .1<scale<100 and abs(camera['shift_x'])<1e-10 and abs(camera['shift_y'])<1e-10,'CAMERA_SOURCE')
    uv=[]
    for x,y,z in points:
        p=[x,y,z,1]
        local=[math.fsum(a*b for a,b in zip(row,p)) for row in m]
        check(abs(local[3]-1)<1e-6,'NONAFFINE_CAMERA')
        uv.append((.5+local[0]/scale,.5+local[1]/scale))
    return [min(p[0] for p in uv),max(p[0] for p in uv),min(p[1] for p in uv),max(p[1] for p in uv)]

def warped(points,method):
    c=[math.fsum(p[i] for p in points)/len(points) for i in range(3)]
    out=[]
    for x,y,z in points:
        u,v,w=x-c[0],y-c[1],z-c[2]
        if method=='screen_translate':out.append([x+.65,y,z])
        elif method=='xy_anisotropic':out.append([c[0]+1.9*u,c[1]+v/1.9,z])
        elif method=='depth_to_height':out.append([x,c[1]+v/2.5,c[2]+2.5*w])
        elif method=='z_shear':out.append([c[0]+u+6.0*w,y,z])
        else:raise ValueError('UNKNOWN_CONTROL')
    return out

def verify(source,cameras,fixture_bytes,blend_bytes,video_bytes,raw_bytes):
    check(source['schema']=='vocal_r18_native_evaluated_mesh_raw.v0','SOURCE_MESH_SCHEMA')
    check(source['actor']=='fictional_actor_a' and source['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and source['source_input_kind']=='SCRIPT_ANNOTATION_NOT_MEDIA','SOURCE_RIGHTS_ACTOR')
    check(hashlib.sha256(fixture_bytes).hexdigest()==source['source_fixture_sha256']==SOURCE_SHA,'SOURCE_SHA')
    check(hashlib.sha256(blend_bytes).hexdigest()==source['native_blend_sha256']==cameras['original_blend_sha256'],'BLEND_SHA')
    check(hashlib.sha256(video_bytes).hexdigest()==source['native_video_sha256']==cameras['original_video_sha256'],'VIDEO_SHA')
    check(hashlib.sha256(raw_bytes).hexdigest()==cameras['original_raw_sha256'],'RAW_SHA')
    check(cameras['schema']=='vocal_r19_actual_original_camera.v0' and cameras['source_fixture_sha256']==SOURCE_SHA,'CAMERA_PROVENANCE')
    check(all(exactint(source[k]) for k in ('sample_rate_hz','fps_num','fps_den')) and (source['sample_rate_hz'],source['fps_num'],source['fps_den'])==(48000,24,1),'SOURCE_CLOCK')
    check(all(exactint(cameras[k]) for k in ('sample_rate_hz','fps_num','fps_den','width','height')) and (cameras['sample_rate_hz'],cameras['fps_num'],cameras['fps_den'],cameras['width'],cameras['height'])==(48000,24,1,256,256),'CAMERA_CLOCK')
    check(source['anatomical_status']=='UNVERIFIED' and source['contact_status']=='UNKNOWN' and source['acoustic_boundary_status']=='UNMEASURED' and source['material_model_status']=='NO_MEASURED_CONSTITUTIVE_LAW','FALSE_ANATOMICAL_OR_MATERIAL_CLAIM')
    check(cameras['camera_models'].keys()=={'R03_FrontCam','R03_ObliqueCam'},'CAMERA_SET')
    frames=source['frames']
    check(len(frames)==48 and all(exactint(f['sample_index']) and f['sample_index']==i*2000 and f['frame']==i+1 for i,f in enumerate(frames)),'SOURCE_48_FRAME_CLOCK')
    origin=next(m for m in frames[0]['meshes'] if m['component_id']=='R03_UpperLip')
    for camname,cam in cameras['camera_models'].items():
        got=project(origin['vertices_world_units'],cam)
        check(all(abs(a-b)<2e-5 for a,b in zip(got,cam['frame1_native_bbox'])),'INDEPENDENT_PINNED_CAMERA_PROJECTION')
    results=[]
    for index in FRAMES:
        frame=frames[index-1]
        upper=next(m for m in frame['meshes'] if m['component_id']=='R03_UpperLip')
        points,faces=upper['vertices_world_units'],upper['triangles']
        control=signed_volume(points,faces)
        baseline={name:project(points,cam) for name,cam in cameras['camera_models'].items()}
        for name in TRANSFORMS:
            changed=warped(points,name)
            delta=signed_volume(changed,faces)
            rel=abs(delta-control)/control
            check(rel<1e-6,'VOLUME_PRESERVING_CONTROL_CHANGED_VOLUME')
            displacements={}
            for camname,cam in cameras['camera_models'].items():
                b=project(changed,cam)
                displacements[camname]=max(abs(a-bb) for a,bb in zip(baseline[camname],b))*256
            maximum=max(displacements.values())
            check(maximum>3.0,f'VISUAL_ADVERSARY_NOT_OBSERVABLE:frame={index} transform={name} measured_max_px={maximum:.6f}')
            results.append({'frame':index,'source_sample_index':frame['sample_index'],'perturbation':name,
                            'signed_volume_ratio':delta/control,'source_world_volume':control,
                            'projected_bbox_displacement_px':displacements,
                            'volume_metric_alone':'FALSE_GREEN','independent_view_gate':'HOLD_PROJECTED_GEOMETRY_CHANGED',
                            'material_status':'UNKNOWN','physical_identity':'UNVERIFIED'})
    check(len(results)==len(FRAMES)*len(TRANSFORMS),'MISSING_CROSS_VIEW_ADVERSARY')
    return {'schema':'vocal_r19_volume_only_projection_stress.v0','status':'PASS_SOURCE_ORIGINAL_VIEW_AWARE_FALSIFIERS_ONLY',
            'source':'EXACT_R02_SCRIPT_ANNOTATION_ORIGINAL_R03_BLENDER',
            'original_anatomy':'UNVERIFIED','screen_calibration':'FIXED_ORTHOGRAPHIC_FICTIONAL_256PX',
            'volume_preserved_but_visual_conflict_count':len(results),
            'observations':results,'science':'NO_MATERIAL_OR_TISSUE_ACCEPTANCE'}

def rejects(name,source,cam,change,fixture,blend,video,raw):
    s=copy.deepcopy(source);c=copy.deepcopy(cam);change(s,c)
    try:verify(s,c,fixture,blend,video,raw)
    except (AssertionError, KeyError, TypeError, IndexError, ValueError):return
    raise AssertionError('ODD_MUTANT_ADMITTED_'+name)

def main():
    if len(sys.argv)!=6:raise SystemExit('usage: stress.py <original-raw.json> <camera.json> <fixture.json> <blend> <H264>')
    paths=list(map(Path,sys.argv[1:]));raw=paths[0].read_bytes();camera=paths[1].read_bytes();fixture=paths[2].read_bytes();blend=paths[3].read_bytes();video=paths[4].read_bytes()
    src=json.loads(raw);cam=json.loads(camera)
    out=verify(src,cam,fixture,blend,video,raw)
    mutations=[
      ('false_anatomy',lambda s,c:s.__setitem__('anatomical_status','VALIDATED')),
      ('false_material',lambda s,c:s.__setitem__('material_model_status','INCOMPRESSIBLE_VERIFIED')),
      ('source_sha',lambda s,c:s.__setitem__('source_fixture_sha256','0'*64)),
      ('wrong_actor',lambda s,c:s.__setitem__('actor','alpha')),
      ('bool_rate',lambda s,c:s.__setitem__('fps_den',True)),
      ('clock_skip',lambda s,c:s['frames'][12].__setitem__('sample_index',24001)),
      ('bad_camera',lambda s,c:c['camera_models']['R03_FrontCam'].__setitem__('ortho_scale',1)),
      ('camera_bbox_spoof',lambda s,c:c['camera_models']['R03_ObliqueCam']['frame1_native_bbox'].__setitem__(0,42)),
      ('inverted_triangle',lambda s,c:s['frames'][0]['meshes'][0]['triangles'][0].reverse()),
      ('nonfinite_vertex',lambda s,c:s['frames'][17]['meshes'][0]['vertices_world_units'][0].__setitem__(0,float('nan'))),
      ('source_media_mismatch',lambda s,c:c.__setitem__('original_video_sha256','0'*64)),
    ]
    for name,change in mutations:rejects(name,src,cam,change,fixture,blend,video,raw)
    print('PASS_R19_VOLUME_ONLY_FALSE_GREEN',json.dumps(out,sort_keys=True),'independent_hostile_mutants',len(mutations))
    print('R19_NATIVE_ORIGINAL_VOLUME_STRESS_SOURCE_SHA',hashlib.sha256(raw).hexdigest())

if __name__=='__main__':main()
