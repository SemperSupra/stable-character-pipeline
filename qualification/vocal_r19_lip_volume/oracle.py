#!/usr/bin/env python3
"""Independent centroid-based volume / camera / source / H264 observation critic.

Do not treat stable fictional lip-proxy volume as anatomical validity. This
observer never imports Blender or the producer's mathematical helpers.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables R19-A original geometry/visual checks')
import collections
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

SOURCE_SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
DOSES=(0.0,0.5,1.0,1.25)
Z_MAX=1.0/(0.76*1.08)

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def strictint(x):return type(x) is int

def volume(vertices,faces):
    check(4<=len(vertices)<=1500 and 4<=len(faces)<=3000, 'MESH_BUDGET')
    check(all(type(p) is list and len(p)==3 and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<1000 for x in p) for p in vertices), 'VERTICES')
    centroid=[math.fsum(p[i] for p in vertices)/len(vertices) for i in range(3)]
    terms=[];edge=collections.Counter();signed=collections.Counter()
    for tri in faces:
        check(type(tri) is list and len(tri)==3 and len(set(tri))==3 and all(strictint(x) and 0<=x<len(vertices) for x in tri),'FACE')
        a,b,c=tri
        p,q,r=[[vertices[j][i]-centroid[i] for i in range(3)] for j in (a,b,c)]
        terms.append((p[0]*(q[1]*r[2]-q[2]*r[1])+p[1]*(q[2]*r[0]-q[0]*r[2])+p[2]*(q[0]*r[1]-q[1]*r[0]))/6)
        for i,j in ((a,b),(b,c),(c,a)):
            k=tuple(sorted((i,j)));edge[k]+=1;signed[k]+=1 if i<j else -1
    check(all(c==2 and signed[k]==0 for k,c in edge.items()), 'OPEN_OR_INVERTED_EDGE')
    v=math.fsum(terms)
    check(v>1e-12 and math.isfinite(v),'BAD_VOLUME')
    return v

def bbox(camera,vertices):
    m=camera['world_to_camera_rows'];s=camera['ortho_scale']
    check(type(m) is list and len(m)==4 and all(type(row) is list and len(row)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in row) for row in m),'CAMERA_MATRIX')
    check(type(s) in (float,int) and .1<s<100 and abs(camera['shift_x'])<1e-10 and abs(camera['shift_y'])<1e-10,'CAMERA_CONTRACT')
    vals=[]
    for x,y,z in vertices:
        v=[x,y,z,1]
        local=[math.fsum(a*b for a,b in zip(row,v)) for row in m]
        check(abs(local[3]-1)<1e-5,'CAMERA_WORLD_AFFINE')
        vals.append((.5+local[0]/s,.5+local[1]/s))
    return [min(p[0] for p in vals),max(p[0] for p in vals),min(p[1] for p in vals),max(p[1] for p in vals)]

def verify(data,original,fixture_bytes,blend_bytes,video_bytes,original_raw_bytes):
    check(data['schema']=='vocal_r19_original_native_volume_doe_raw.v0','SCHEMA')
    check(data['classification']=='PUBLIC_ORIGINAL_FICTIONAL_MECHANICAL_PROXY_ONLY' and data['actor']=='fictional_actor_a','SOURCE_ACTOR')
    check(data['source_input_kind']=='SCRIPT_ANNOTATION_NOT_MEDIA','SOURCE_INPUT_KIND')
    check(hashlib.sha256(fixture_bytes).hexdigest()==data['source_fixture_sha256']==SOURCE_SHA,'SOURCE_SHA')
    check(data['original_blend_sha256']==hashlib.sha256(blend_bytes).hexdigest()==original['native_blend_sha256'],'BLEND_SOURCE')
    check(data['original_video_sha256']==hashlib.sha256(video_bytes).hexdigest()==original['native_video_sha256'],'VIDEO_SOURCE')
    check(data['original_raw_sha256']==hashlib.sha256(original_raw_bytes).hexdigest(),'ORIGINAL_RAW_SOURCE')
    check(all(strictint(data[k]) for k in ('sample_rate_hz','fps_num','fps_den')) and (data['sample_rate_hz'],data['fps_num'],data['fps_den'])==(48000,24,1),'CLOCK')
    check(data['geometry_units']=='BLENDER_WORLD_UNCALIBRATED' and data['material_status']=='NO_CONSTITUTIVE_LAW' and data['acoustic_boundary']=='UNMEASURED','MATERIAL_OR_SOUND_OVERCLAIM')
    check(data['anatomy']=='UNVERIFIED' and data['contact']=='UNKNOWN' and data['source_original_unchanged'] is True,'PHYSICAL_OR_SOURCE_OVERCLAIM')
    check(abs(data['volume_comp_final_z_scale']-Z_MAX)<1e-12,'MODEL_PARAMETER')
    check(len(original['frames'])==48 and [f['sample_index'] for f in original['frames']]==list(range(0,96000,2000)), 'SOURCE_CLOCK')
    cameras=data['camera_models'];check(set(cameras)=={'R03_FrontCam','R03_ObliqueCam'},'CAMERA_PROVENANCE')
    doses=data['doses'];check(len(doses)==4 and [d['dose'] for d in doses]==list(DOSES),'DOSE_COVERAGE')
    old=[next(m for m in f['meshes'] if m['component_id']=='R03_UpperLip') for f in original['frames']]
    ref=volume(old[0]['vertices_world_units'],old[0]['triangles'])
    checks=0;summary={}
    for treatment in doses:
        dose=treatment['dose'];frames=treatment['frames']
        check(len(frames)==48,'DOSE_FRAMES')
        vv=[];projection_shift=[]
        for i,f in enumerate(frames):
            check(strictint(f['frame']) and strictint(f['source_sample_index']) and (f['frame'],f['source_sample_index'])==(i+1,2000*i),'FRAME_CLOCK')
            src=original['frames'][i]
            check(abs(float(f['purse'])-float(src['purse']))<=1e-6,'SHAPE_KEY_SOURCE')
            w=f['purse'];check(type(w) in (int,float) and math.isfinite(w) and 0<=w<=1,'Purse_AUTHORITY')
            d=w*(.08-.24)-.0192*w*w
            xy=(1-.24*w)*(1+.08*w)
            k=dose*(1/xy-1)/(Z_MAX-1)
            check(type(f['volume_key']) in (int,float) and abs(f['volume_key']-k)<1e-5,'CALCULATED_VOLUME_COMP_WEIGHT')
            check(f['triangles']==old[i]['triangles'],'TRIANGLE_TOPOLOGY')
            got=volume(f['vertices_world_units'],f['triangles'])
            target=ref*(xy+dose*(1-xy))
            check(abs(got-target)<=3e-4*ref,'INDEPENDENT_VOLUME_BEHAVIOR')
            for vec0,vec1 in zip(f['vertices_world_units'],old[i]['vertices_world_units']):
                check(abs(vec0[0]-vec1[0])<2e-5 and abs(vec0[1]-vec1[1])<2e-5,'UNINTENDED_XY_DEFORMATION')
                if dose==0:check(max(abs(a-b) for a,b in zip(vec0,vec1))<2e-5,'ORIGINAL_REWRITE')
            check(set(f['projected_bboxes'])==set(cameras),'CAMERA_SET')
            for name,camera in cameras.items():
                calc=bbox(camera,f['vertices_world_units']);claimed=f['projected_bboxes'][name]
                check(all(abs(a-b)<2e-5 for a,b in zip(calc,claimed)),'CAMERA_PROJECTION_WITNESS')
            vv.append(got)
            if dose>0:
                main=bbox(cameras['R03_FrontCam'],f['vertices_world_units'])
                orig=bbox(cameras['R03_FrontCam'],old[i]['vertices_world_units'])
                projection_shift.append(max(abs(a-b) for a,b in zip(main,orig)))
            checks+=1
        variation=(max(vv)-min(vv))/ref
        expected=(1-dose)*.1792 if dose<=1 else (dose-1)*.1792
        check(abs(variation-expected)<2e-4,'TREATMENT_VOLUME_CURVE')
        summary[str(dose)]={'variation_fraction':variation,'screen_bbox_max_shift_normalized':max(projection_shift,default=0),'frame1_volume':vv[0],'frame24_volume':vv[23]}
    check(summary['0.0']['variation_fraction']>.17,'ORIGINAL_VOLUME_RED_LOST')
    check(summary['1.0']['variation_fraction']<.0005,'DOSE1_VOLUME_NOT_FIXED')
    check(summary['0.5']['variation_fraction']>summary['1.0']['variation_fraction'],'DOSE_ORDER')
    check(summary['1.25']['variation_fraction']>summary['1.0']['variation_fraction'],'OVERCOMPENSATION_UNOBSERVED')
    return {'schema':'vocal_r19_original_volume_aware_doe.v0','status':'PASS_SOURCE_ORIGINAL_FICTIONAL_VOLUME_DOE_ONLY','source_3d_frames':48,'dose_count':4,'computed_indexed_meshes':checks,'dosage':summary,'science':'MATERIAL_ANATOMY_CONTACT_ACOUSTICS_UNVERIFIED'}

def decoded(path):
    q=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(path)],timeout=45))
    pts=[float(f['best_effort_timestamp_time']) for f in q['frames']]
    check(len(pts)==48 and all(abs(t-i/24)<.00015 for i,t in enumerate(pts)),'VIDEO_PTS')
    rgb=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'],timeout=90)
    check(len(rgb)==48*256*256*3,'VIDEO_RGB_LENGTH')
    return rgb

def visual(original_file,candidate_file):
    a,b=decoded(original_file),decoded(candidate_file)
    n=256*256*3;counts=[];roi=[]
    for frame in range(48):
        aa,bb=memoryview(a)[frame*n:(frame+1)*n],memoryview(b)[frame*n:(frame+1)*n]
        count=sum(any(abs(aa[j+c]-bb[j+c])>20 for c in range(3)) for j in range(0,n,3))
        # Original R03 front projection: synthetic lip region near the face center.
        region=0
        for y in range(119,163):
            for x in range(82,175):
                j=(y*256+x)*3
                if any(abs(aa[j+c]-bb[j+c])>20 for c in range(3)):region+=1
        counts.append(count);roi.append(region)
    check(counts[0]<800,'REST_POSE_CHANGED')
    check(max(roi)>8,'VOLUME_COMP_VISUAL_EFFECT_MISSING')
    return {'all_48_source_frames_pts_exact':True,'unchanged_first_frame_changed_pixels':counts[0],
            'peak_global_changed_pixels':max(counts),'peak_lip_roi_changed_pixels':max(roi),
            'no_human_perceptual_or_anatomical_approval':True,
            'original_video_sha256':hashlib.sha256(Path(original_file).read_bytes()).hexdigest(),
            'derived_video_sha256':hashlib.sha256(Path(candidate_file).read_bytes()).hexdigest()}

def rejects(name,data,mut,old,source,blend,video,raw):
    changed=copy.deepcopy(data);mut(changed)
    try:verify(changed,old,source,blend,video,raw)
    except (AssertionError, KeyError, TypeError, IndexError, ValueError):return
    raise AssertionError('FALSE_PASS_'+name)

def main():
    if len(sys.argv)!=7:
        raise SystemExit('usage: oracle.py <derived.json> <original.json> <fixture.json> <blend> <original.mp4> <derived.mp4>')
    derived,old,fixture,blend,video,candidate=map(Path,sys.argv[1:]);raw=derived.read_bytes();baseline=old.read_bytes()
    data=json.loads(raw);olddata=json.loads(baseline)
    source=fixture.read_bytes();origblend=blend.read_bytes();origvideo=video.read_bytes()
    report=verify(data,olddata,source,origblend,origvideo,baseline)
    report['visual']=visual(video,candidate)
    mutants=[
      ('false_anatomy',lambda r:r.__setitem__('anatomy','VERIFIED')),
      ('false_material',lambda r:r.__setitem__('material_status','TISSUE_INCOMPRESSIBLE_VERIFIED')),
      ('wrong_source',lambda r:r.__setitem__('source_fixture_sha256','0'*64)),
      ('faked_clock',lambda r:r.__setitem__('sample_rate_hz',48000.0)),
      ('sample_drift',lambda r:r['doses'][1]['frames'][19].__setitem__('source_sample_index',38001)),
      ('pose_reparent',lambda r:r.__setitem__('actor','alpha')),
      ('inverted_triangle',lambda r:r['doses'][2]['frames'][20]['triangles'][0].reverse()),
      ('volume_spoof',lambda r:r['doses'][2]['frames'][20]['vertices_world_units'][0].__setitem__(2,999)),
      ('camera_shift',lambda r:r['camera_models']['R03_FrontCam'].__setitem__('ortho_scale',1.0)),
      ('projected_bbox_spoof',lambda r:r['doses'][1]['frames'][18]['projected_bboxes']['R03_FrontCam'].__setitem__(0,42)),
    ]
    for name,change in mutants:rejects(name,data,change,olddata,source,origblend,origvideo,baseline)
    print('PASS_R19_ORIGINAL_LIP_COMPENSATION',json.dumps(report,sort_keys=True),'negatives',len(mutants))
    print('R19_NATIVE_ORIGINAL_VOLUME_DOE_SHA',hashlib.sha256(raw).hexdigest())

if __name__=='__main__':main()
