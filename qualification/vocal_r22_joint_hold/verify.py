#!/usr/bin/env python3
"""Independent same-take R21-A/B joint HOLD: geometry ≠ contact, OOD ≠ camera.

This artifact is a public fictional mechanical-proxy critic only. It never
accepts source anatomy, vocal acoustics, physical contact or a private person.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables R22 source/contact/camera gates')
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
SOURCE_SHA='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'


def load(name,path):
    p=ROOT/path
    spec=importlib.util.spec_from_file_location(name,p)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

# Load previously qualified original critics only from the actual PR test tree.
# Pure preflight imports this module without borrowing their source.


def check(good,name):
    if not good:
        raise AssertionError(name)


def gate(a,b,am,bm):
    check(am['schema']=='vocal_r21_native_dynamic_proxy_contact.v0' and
          bm['schema']=='vocal_r21_original_camera_profile_readback.v0' and
          b['schema']=='vocal_r21_camera_ood_independent.v0','SOURCE_RECEIPT_SCHEMA')
    check(a['native_frames']==b['source_frames']==48 and a['compared_source_pairs']==288, 'SOURCE_FRAME_PAIR_OWNERSHIP')
    check(a['contact_status']=='HOLD_PROXY_BVH_INTERSECTIONS_NOT_PHYSICAL_CONTACT' and
          a['collision_free']=='UNVERIFIED','CONTACT_FALSE_GREEN')
    check(b['experimental_view_status']=='HOLD_UNQUALIFIED_CAMERA_PROFILES' and
          b['anatomy_contact_acoustics']=='UNVERIFIED', 'CAMERA_FALSE_GREEN')
    check(a['source_triangle_pair_intersections']==6578 and a['derived_triangle_pair_intersections']==7219,
          'ORIGINAL_SOURCE_NATIVE_PAIR_COUNT_DRIFT')
    check(a['derived_triangle_pair_intersections']>a['source_triangle_pair_intersections'], 'CONTACT_REGRESSION_ABSENT_OR_SPOOFED')
    check(a['new_intersection_cells']==0 and a['removed_intersection_cells']==0 and
          a['proximity_cells_closer_by_0p001_world_units']==37, 'CONTACT_PAIR_STATUS_DRIFT')
    check(tuple(b['original_views'])==('R03_FrontCam','R03_ObliqueCam') and len(b['experimental_views'])==4,
          'VIEW_PROFILE_IDENTITY')
    check(max(b['original_view_max_px'].values())<2., 'ORIGINAL_NARROW_VIEW_RED')
    check(all(0. <= v < 100. for v in b['experimental_view_max_px'].values()), 'OOD_BUDGET')
    check(am['source_fixture_sha256']==bm['source_fixture_sha256']==SOURCE_SHA and
          am['original_blend_sha256']==bm['original_blend_sha256'] and
          len(am['original_blend_sha256'])==64, 'CROSS_SOURCE_NOT_SAME_TAKE')
    check(am['anatomy']=='UNVERIFIED' and am['contact']=='UNKNOWN' and
          bm['anatomy']=='UNVERIFIED' and bm['contact']=='UNKNOWN','FALSE_ANATOMICAL_ADMISSION')
    return {'schema':'vocal_r22_same_source_contact_camera_hold.v0',
            'status':'PASS_SOFTWARE_SOURCE_JOIN_ONLY',
            'geometry_status':'HOLD_INCREASED_PROXY_BVH_INTERSECTIONS',
            'camera_status':'HOLD_UNQUALIFIED_CAMERA_PROFILES',
            'biology_acoustics_material_contact':'UNVERIFIED',
            'source': 'EXACT_R02_SCRIPT_ANNOTATION_R03_FICTIONAL_BLENDER',
            'actor':'fictional_actor_a',
            'source_frame_count':48,
            'source_pair_measurements':288,
            'source_intersection_pairs':a['source_triangle_pair_intersections'],
            'derived_intersection_pairs':a['derived_triangle_pair_intersections'],
            'added_intersection_pairs':a['derived_triangle_pair_intersections']-a['source_triangle_pair_intersections'],
            'closer_proximity_cells':a['proximity_cells_closer_by_0p001_world_units'],
            'original_view_max_px':b['original_view_max_px'],
            'counterfactual_view_max_px':b['experimental_view_max_px'],
            'counterfactual_admission':'HOLD_OOD_NOT_PERCEPTUALLY_CALIBRATED',
            'source_fixture_sha256':SOURCE_SHA,
            'original_blend_sha256':am['original_blend_sha256']}


def mutations(a,b,am,bm):
    changes=[
        ('false_contact',lambda x,y,p,q:x.__setitem__('contact_status','PASS_PHYSICAL_CONTACT')),
        ('fake_collision_free',lambda x,y,p,q:x.__setitem__('collision_free','VERIFIED')),
        ('suppress_intersections',lambda x,y,p,q:x.__setitem__('derived_triangle_pair_intersections',6578)),
        ('invent_intersections',lambda x,y,p,q:x.__setitem__('source_triangle_pair_intersections',0)),
        ('hide_nearest_regression',lambda x,y,p,q:x.__setitem__('proximity_cells_closer_by_0p001_world_units',0)),
        ('falsify_camera',lambda x,y,p,q:y.__setitem__('experimental_view_status','CALIBRATED')),
        ('forge_ood',lambda x,y,p,q:y.__setitem__('anatomy_contact_acoustics','VERIFIED')),
        ('remove_camera',lambda x,y,p,q:y['experimental_views'].pop()),
        ('reparent_source',lambda x,y,p,q:q.__setitem__('original_blend_sha256','0'*64)),
        ('false_biology',lambda x,y,p,q:p.__setitem__('anatomy','VALIDATED')),
    ]
    for name,effect in changes:
        x,y,p,q=copy.deepcopy(a),copy.deepcopy(b),copy.deepcopy(am),copy.deepcopy(bm)
        effect(x,y,p,q)
        try:gate(x,y,p,q)
        except AssertionError: pass
        else: raise AssertionError('FALSE_JOINT_ADMISSION_'+name)
    return len(changes)


def main():
    if len(sys.argv)!=7:
        raise SystemExit('usage: verify.py <contact.json> <camera.json> <fixture.json> <original.blend> <source.mp4> <original-mesh.json>')
    ca,cv,fixture,blend,video,source=(Path(x) for x in sys.argv[1:])
    am,bm=json.loads(ca.read_text()),json.loads(cv.read_text())
    check(am['source_fixture_sha256']==bm['source_fixture_sha256']==hashlib.sha256(fixture.read_bytes()).hexdigest()==SOURCE_SHA, 'FIXTURE_BYTES')
    check(am['original_blend_sha256']==bm['original_blend_sha256']==hashlib.sha256(blend.read_bytes()).hexdigest(), 'BLEND_BYTES')
    check(bm['original_video_sha256']==hashlib.sha256(video.read_bytes()).hexdigest(), 'VIDEO_BYTES')
    check(bm['original_raw_sha256']==hashlib.sha256(source.read_bytes()).hexdigest(), 'RAW_SOURCE_BYTES')
    # Real R21-A/B original source files are separately imported from the exact
    # combined Git source tree; no new solver/observer is implemented here.
    A=load('r21contact','qualification/vocal_r21_dynamic_contact/oracle.py')
    B=load('r21camera','qualification/vocal_r21_camera_ood/oracle.py')
    a=A.policy(am)
    b=B.policy(bm)
    out=gate(a,b,am,bm)
    out['policy_mutants_rejected']=mutations(a,b,am,bm)
    print('PASS_R22_SOURCE_JOIN_CONTACT_AND_OOD_HELD',json.dumps(out,sort_keys=True))


if __name__=='__main__':main()
