#!/usr/bin/env python3
"""Independent triangle-index reconstruction of native Blender time-indexed volume.
Reports volume and topology, never tissue material/contact or physiological truth.
"""
if not __debug__:raise RuntimeError('optimized Python disables independent native mesh-volume evidence checks')
import collections
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

COMPONENTS=('R03_UpperLip','R03_LowerLip','R03_Cup')
SOURCE_SHA='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
DESCRIPTOR_SHA='9307b58c4c646f8b3e363b5a0f76b1de72963dc136871ee38021515c60cdf149'

def check(cond,why):
    if not cond:raise AssertionError(why)

def exactint(v):return type(v) is int

def metric(mesh):
    verts=mesh['vertices_world_units'];triangles=mesh['triangles']
    check(type(verts) is list and type(triangles) is list and 4<=len(verts)<=1500 and 4<=len(triangles)<=3000,'triangle resource budget')
    check(all(type(v) is list and len(v)==3 and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<1000 for x in v) for v in verts),'nonfinite/invalid native vertex')
    edges=collections.Counter();signed_edges=collections.Counter();terms=[]
    for face in triangles:
        check(type(face) is list and len(face)==3 and all(exactint(v) and 0<=v<len(verts) for v in face) and len(set(face))==3,'bad indexed face')
        a,b,c=face;p,q,r=verts[a],verts[b],verts[c]
        terms.append((p[0]*(q[1]*r[2]-q[2]*r[1])+p[1]*(q[2]*r[0]-q[0]*r[2])+p[2]*(q[0]*r[1]-q[1]*r[0]))/6)
        for i,j in ((a,b),(b,c),(c,a)):
            key=tuple(sorted((i,j)));edges[key]+=1;signed_edges[key]+=1 if i<j else -1
    signed=math.fsum(terms)
    manifold=all(v==2 and signed_edges[k]==0 for k,v in edges.items())
    status='CLOSED_ORIENTED_PROXY_VOLUME' if manifold and signed>0 else ('OPEN_OR_NONMANIFOLD_PROXY' if not manifold else 'INVERTED_OR_ZERO_VOLUME_PROXY')
    check(math.isfinite(signed),'nonfinite volume')
    return {'vertex_count':len(verts),'triangle_count':len(triangles),'signed_volume_world_units3':signed,'closed_oriented':manifold,'topology_status':status}

def verify(raw,source_bytes,blend_bytes,video_bytes):
    check(type(raw) is dict and raw['schema']=='vocal_r18_native_evaluated_mesh_raw.v0','schema')
    check(raw['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and raw['actor']=='fictional_actor_a','rights/identity')
    check(raw['source_input_kind']=='SCRIPT_ANNOTATION_NOT_MEDIA','source mode')
    check(hashlib.sha256(source_bytes).hexdigest()==raw['source_fixture_sha256']==SOURCE_SHA,'exact pinned R02 source')
    check(raw['source_descriptor_sha256']==DESCRIPTOR_SHA,'source descriptor')
    check(hashlib.sha256(blend_bytes).hexdigest()==raw['native_blend_sha256'] and hashlib.sha256(video_bytes).hexdigest()==raw['native_video_sha256'],'native media identity')
    check(all(exactint(raw[k]) for k in ('sample_rate_hz','fps_num','fps_den')) and (raw['sample_rate_hz'],raw['fps_num'],raw['fps_den'])==(48000,24,1),'sample clock')
    check(raw['geometry_units']=='BLENDER_WORLD_UNCALIBRATED','fake metric unit calibration')
    check(raw['material_model_status']=='NO_MEASURED_CONSTITUTIVE_LAW' and raw['acoustic_boundary_status']=='UNMEASURED','false physics')
    check(raw['anatomical_status']=='UNVERIFIED' and raw['contact_status']=='UNKNOWN','false anatomy/contact')
    check(raw['mesh_components']==list(COMPONENTS),'component set')
    check(type(raw['frames']) is list and len(raw['frames'])==48,'frame count')
    results={name:[] for name in COMPONENTS};topology={}
    purse=[]
    for i,f in enumerate(raw['frames']):
        check(exactint(f['frame']) and exactint(f['sample_index']) and f['frame']==i+1 and f['sample_index']==i*2000,'ordered exact 48k source clock')
        check(type(f['purse']) in (int,float) and math.isfinite(f['purse']) and 0<=f['purse']<=1,'native key control')
        purse.append(float(f['purse']))
        check(type(f['meshes']) is list and [m['component_id'] for m in f['meshes']]==list(COMPONENTS),'component order')
        for mesh in f['meshes']:
            name=mesh['component_id']
            faces=mesh['triangles']; m=metric(mesh)
            if name in topology:
                check(faces==topology[name],'source topology changed across time')
            else:topology[name]=faces
            results[name].append(m)
    check(min(purse)<.01 and max(purse)>.8,'missing native keyed lip motion')
    for component in COMPONENTS:
        check(len(results[component])==48,'missing volume observations')
        check(len(set(m['vertex_count'] for m in results[component]))==1,'vertex count drift')
    first,last=max(purse),min(purse)
    up=results['R03_UpperLip']
    closed_up=all(m['topology_status']=='CLOSED_ORIENTED_PROXY_VOLUME' for m in up)
    if closed_up:
        ref=up[0]['signed_volume_world_units3']
        variation=(max(m['signed_volume_world_units3'] for m in up)-min(m['signed_volume_world_units3'] for m in up))/ref
        change='PROXY_VOLUME_VARIATION_OBSERVED_MATERIAL_UNKNOWN' if variation>.02 else 'PROXY_NUMERIC_VOLUME_STABLE_NOT_PHYSICAL'
    else:
        variation=None;change='HOLD_UNCLOSED_OR_INVERTED_LIP_PROXY_NO_VOLUME'
    return {'schema':'vocal_r18_native_volume_oracle.v0','status':'PASS_SOURCE_ORIGINAL_NATIVE_GEOMETRY_METRICS_ONLY','source_family':'R02_FICTIONAL_ANNOTATION_NOT_ACOUSTIC_VOICE','frame_count':48,'components':COMPONENTS,'component_topology_status':{k:results[k][0]['topology_status'] for k in COMPONENTS},'native_purse_min_max':[min(purse),max(purse)],'upper_lip_volume_variation_fraction':variation,'upper_lip_volume_status':change,'first_frame_volumes':{k:results[k][0]['signed_volume_world_units3'] for k in COMPONENTS},'frame_24_volumes':{k:results[k][23]['signed_volume_world_units3'] for k in COMPONENTS},'calibration':'BLENDER_WORLD_UNCALIBRATED','anatomy':'UNVERIFIED','material':'UNMEASURED','contact':'UNKNOWN','pressure_flow':'UNMEASURED'}

def main():
    if len(sys.argv)!=5:raise SystemExit('usage: oracle.py <raw.json> <pinned-fixture.json> <blend> <native-h264>')
    raw=json.loads(Path(sys.argv[1]).read_text());source=Path(sys.argv[2]).read_bytes();blend=Path(sys.argv[3]).read_bytes();video=Path(sys.argv[4]).read_bytes()
    witness=verify(raw,source,blend,video)
    mutants=[
     ('false_anatomy',lambda r:r.__setitem__('anatomical_status','VALIDATED')),
     ('false_material',lambda r:r.__setitem__('material_model_status','INCOMPRESSIBLE_VERIFIED')),
     ('wrong_source',lambda r:r.__setitem__('source_fixture_sha256','0'*64)),
     ('false_actor',lambda r:r.__setitem__('actor','alpha')),
     ('sample_shift',lambda r:r['frames'][12].__setitem__('sample_index',r['frames'][12]['sample_index']+1)),
     ('bool_rate',lambda r:r.__setitem__('fps_den',True)),
     ('single_vertex_nan',lambda r:r['frames'][5]['meshes'][0]['vertices_world_units'][0].__setitem__(0,float('nan'))),
     ('reversed_winding',lambda r:r['frames'][2]['meshes'][0]['triangles'][0].reverse()),
     ('duplicate_triangle',lambda r:r['frames'][0]['meshes'][1]['triangles'].append(r['frames'][0]['meshes'][1]['triangles'][0])),
    ]
    for name,change in mutants:
        test=copy.deepcopy(raw);change(test)
        try:verify(test,source,blend,video)
        except AssertionError:pass
        else:raise AssertionError('FAILED_TO_REJECT_'+name)
    print('PASS_R18_NATIVE_MESH_INDEXED_ORACLE',json.dumps(witness,sort_keys=True),'negative_controls=',len(mutants))
    print('SOURCE_VOLUME_OBSERVATIONS raw_sha256',hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())

if __name__=='__main__':main()
