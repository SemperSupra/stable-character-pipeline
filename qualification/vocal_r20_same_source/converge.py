#!/usr/bin/env python3
"""Independent same-source R19-A/B convergence: volume and appearance both gated.

Source is a publicly self-authored fictional Blender mechanical proxy, NOT a
physical/biological phonation model. No private identity or voice data.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables R20 multiobjective source checks')
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

S=Path(__file__).resolve().parents[2]

def load(label,path):
    spec=importlib.util.spec_from_file_location(label,S/path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

A=load('r19a_oracle','qualification/vocal_r19_lip_volume/oracle.py')
B=load('r19b_stress','qualification/vocal_r19_volume_ood/stress.py')

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def gate(a,b,metrics):
    check(a['status']=='PASS_SOURCE_ORIGINAL_FICTIONAL_VOLUME_DOE_ONLY','A_SOURCE_READBACK_NOT_QUALIFIED')
    check(b['status']=='PASS_SOURCE_ORIGINAL_VIEW_AWARE_FALSIFIERS_ONLY','B_VISUAL_NEGATIVES_NOT_QUALIFIED')
    check(a['computed_indexed_meshes']==192 and a['source_3d_frames']==48 and a['dose_count']==4,'INCOMPLETE_VOLUME_DOE')
    check(a['dosage']['0.0']['variation_fraction']>.17,'ORIGINAL_RESEARCH_FAILURE_NOT_REPRODUCED')
    check(a['dosage']['1.0']['variation_fraction']<=.0005,'SOURCE_DERIVED_VOLUME_GATE_RED')
    check(.3<=metrics['dose1_peak_camera_envelope_shift_px']<=2.0,'SOURCE_DERIVED_VIEW_GATE_RED')
    check(metrics['dose1_rest_frame_max_shift_px']<.01,'SOURCE_REST_POSE_DRIFT')
    check(b['volume_preserved_but_visual_conflict_count']==20,'VOLUME_ONLY_FALSE_GREENS_NOT_REPRODUCED')
    for observation in b['observations']:
        check(observation['volume_metric_alone']=='FALSE_GREEN' and observation['independent_view_gate']=='HOLD_PROJECTED_GEOMETRY_CHANGED','FALSE_ACCEPTED_EQUAL_VOLUME_DISTORTION')
        check(abs(observation['signed_volume_ratio']-1)<1e-6 and max(observation['projected_bbox_displacement_px'].values())>3,'INCOMPLETE_VIEW_VS_VOLUME_CONFLICT')
    check(metrics['same_fixture_and_original_media'] is True,'CROSS_SOURCE_REPARENTING')
    check(metrics['material_status']=='UNVERIFIED','PHYSIOLOGICAL_CLAIM_FORBIDDEN')
    return True

def verify(original,derived,cameras,source_bytes,blend_bytes,video_bytes,raw_bytes,video_path,candidate_path):
    a=A.verify(derived,original,source_bytes,blend_bytes,video_bytes,raw_bytes)
    b=B.verify(original,cameras,source_bytes,blend_bytes,video_bytes,raw_bytes)
    check(derived['original_raw_sha256']==cameras['original_raw_sha256']==hashlib.sha256(raw_bytes).hexdigest(),'DIFFERENT_SOURCE_MESH_TAKE')
    check(derived['original_blend_sha256']==cameras['original_blend_sha256']==original['native_blend_sha256'],'DIFFERENT_SOURCE_BLENDER_TAKE')
    check(derived['original_video_sha256']==cameras['original_video_sha256']==original['native_video_sha256'],'DIFFERENT_SOURCE_R03_H264')
    check(derived['source_fixture_sha256']==cameras['source_fixture_sha256']==original['source_fixture_sha256'],'DIFFERENT_SOURCE_FIXTURE')
    dose1=next(x for x in derived['doses'] if x['dose']==1.)
    shifts=[];rest=[]
    for frame_index,frame in enumerate(dose1['frames']):
        original_upper=next(m for m in original['frames'][frame_index]['meshes'] if m['component_id']=='R03_UpperLip')
        byview={}
        for name,camera in cameras['camera_models'].items():
            pre=B.project(original_upper['vertices_world_units'],camera)
            post=B.project(frame['vertices_world_units'],camera)
            byview[name]=max(abs(a-b) for a,b in zip(pre,post))*256
        shifts.append(max(byview.values()))
        if frame_index==0:rest.append(max(byview.values()))
    metrics={'same_fixture_and_original_media':True,'dose1_peak_camera_envelope_shift_px':max(shifts),
             'dose1_rest_frame_max_shift_px':max(rest),'material_status':'UNVERIFIED'}
    gate(a,b,metrics)
    visible=A.visual(video_path,candidate_path)
    check(visible['unchanged_first_frame_changed_pixels']==0 and visible['peak_lip_roi_changed_pixels']>=8,'DERIVED_PIXEL_SOURCE_DRIFT')
    report={'schema':'vocal_r20_original_volume_view_convergence.v0','status':'PASS_SOURCE_ORIGINAL_FICTIONAL_MULTI_OBJECTIVE_ONLY',
            'source':'EXACT_R02_SCRIPT_ANNOTATION_R03_ORIGINAL_BLENDER',
            'original_volume_variation_pct':a['dosage']['0.0']['variation_fraction']*100,
            'dose1_volume_variation_pct':a['dosage']['1.0']['variation_fraction']*100,
            'dose1_peak_camera_shift_px':metrics['dose1_peak_camera_envelope_shift_px'],
            'derived_video_peak_source_lip_region_changed_pixels':visible['peak_lip_roi_changed_pixels'],
            'adversarial_equal_volume_screen_mismatches_held':b['volume_preserved_but_visual_conflict_count'],
            'source_fixture_sha256':original['source_fixture_sha256'],
            'source_blend_sha256':original['native_blend_sha256'],
            'source_video_sha256':original['native_video_sha256'],
            'derived_source_data_sha256':hashlib.sha256(json.dumps(derived,separators=(',',':'),allow_nan=False).encode()).hexdigest(),
            'biology_material_contact_phonation':'UNVERIFIED'}
    mutants=[
        ('false_source',lambda x,y,z:x.__setitem__('status','PASS_REAL_PHYSIOLOGY')),
        ('fake_morph',lambda x,y,z:x['dosage']['1.0'].__setitem__('variation_fraction',.1)),
        ('pretend_visual',lambda x,y,z:z.__setitem__('dose1_peak_camera_envelope_shift_px',9.)),
        ('too_static',lambda x,y,z:z.__setitem__('dose1_peak_camera_envelope_shift_px',0.)),
        ('moved_rest',lambda x,y,z:z.__setitem__('dose1_rest_frame_max_shift_px',1.)),
        ('missing_B',lambda x,y,z:y.__setitem__('volume_preserved_but_visual_conflict_count',19)),
        ('admit_bad_volume_only',lambda x,y,z:y['observations'][0].__setitem__('independent_view_gate','PASS_ANATOMY')),
        ('source_reparent',lambda x,y,z:z.__setitem__('same_fixture_and_original_media',False)),
        ('fake_biology',lambda x,y,z:z.__setitem__('material_status','VERIFIED')),
    ]
    for name,mutation in mutants:
        x,y,z=copy.deepcopy(a),copy.deepcopy(b),copy.deepcopy(metrics)
        mutation(x,y,z)
        try:gate(x,y,z)
        except AssertionError:pass
        else:raise AssertionError('FALSE_ADMISSION_'+name)
    report['separate_multiobjective_policy_mutations_rejected']=len(mutants)
    return report

def main():
    if len(sys.argv)!=8:
        raise SystemExit('usage: converge.py <original-raw.json> <derived.json> <camera.json> <fixture.json> <source.blend> <source.mp4> <derived.mp4>')
    paths=list(map(Path,sys.argv[1:]))
    original_bytes=paths[0].read_bytes();derived_bytes=paths[1].read_bytes();camera_bytes=paths[2].read_bytes()
    r=verify(json.loads(original_bytes),json.loads(derived_bytes),json.loads(camera_bytes),
             paths[3].read_bytes(),paths[4].read_bytes(),paths[5].read_bytes(),original_bytes,paths[5],paths[6])
    print('PASS_R20_MULTI_OBJECTIVE_SOURCE_HOLDS',json.dumps(r,sort_keys=True))

if __name__=='__main__':main()
