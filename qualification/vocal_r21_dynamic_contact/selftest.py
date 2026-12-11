#!/usr/bin/env python3
"""Pure preflight: independent structural false acceptance tests, no Blender."""
import importlib.util
import math
from pathlib import Path
p = Path(__file__).with_name('oracle.py')
spec = importlib.util.spec_from_file_location('r21contact', p)
o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
assert o.bbox_distance([0.,1.,0.,1.,0.,1.], [0.,1.,0.,1.,0.,1.]) == 0
assert o.bbox_distance([0.,1.,0.,1.,0.,1.], [0.2,1.,0.,1.,0.,1.]) > 0.1
# Pure synthetic source structural witness; actual native BVH is checked separately.
parts = o.PARTS
def make(kind):
    frames=[]
    for i in range(48):
        frames.append({'frame':i+1, 'source_sample_index':i*2000, 'purse':float(i%2),
                       'volume_key': 0.0 if kind == 'derived' else None,
                       'parts':{name:{'bbox':[0.,1.,0.,1.,0.,1.], 'vertex_count':4,'triangle_count':4} for name in parts},
                       'pairs':[{'other':name,'triangle_intersection_pairs':0,'sampled_min_vertex_surface_distance':1.,
                                 'target_triangle_count':4,'other_triangle_count':4} for name in parts[1:]]})
    return frames
r={'schema':'vocal_r21_native_dynamic_proxy_contact.v0','status':'MEASURED_PROXY_BVH_ONLY',
   'source_fixture_sha256':o.SHA,'actor':'fictional_actor_a','rights':'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC',
   'anatomy':'UNVERIFIED','material':'UNMEASURED','contact':'UNKNOWN','airway_pressure_flow':'UNMEASURED',
   'sample_rate_hz':48000,'fps_num':24,'fps_den':1,'parts':list(parts),'pairs':list(parts[1:]),
   'original':make('original'),'derived':make('derived')}
assert o.policy(r)['compared_source_pairs']==288
assert o.mutate_checks(r)==10
print('PASS_R21_A_PURE_STRUCTURAL_PREFLIGHT mutants=10; no source/native claim')
