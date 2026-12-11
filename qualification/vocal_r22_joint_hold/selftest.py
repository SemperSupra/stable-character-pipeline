#!/usr/bin/env python3
"""Pure joint preflight with expected source-only observed metrics, not native.
Native reproducibility MUST still be established by the public CI jobs.
"""
import importlib.util
from pathlib import Path
p=Path(__file__).with_name('verify.py')
spec=importlib.util.spec_from_file_location('r22joint',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
a={'native_frames':48,'compared_source_pairs':288,
   'contact_status':'HOLD_PROXY_BVH_INTERSECTIONS_NOT_PHYSICAL_CONTACT','collision_free':'UNVERIFIED',
   'source_triangle_pair_intersections':6578,'derived_triangle_pair_intersections':7219,
   'new_intersection_cells':0,'removed_intersection_cells':0,'proximity_cells_closer_by_0p001_world_units':37}
b={'schema':'vocal_r21_camera_ood_independent.v0','source_frames':48,
   'experimental_view_status':'HOLD_UNQUALIFIED_CAMERA_PROFILES','anatomy_contact_acoustics':'UNVERIFIED',
   'original_views':['R03_FrontCam','R03_ObliqueCam'],
   'experimental_views':['yaw_plus','yaw_minus','zoom1','zoom2'],
   'original_view_max_px':{'R03_FrontCam':.968773,'R03_ObliqueCam':.968491},
   'experimental_view_max_px':{'yaw_plus':.968773,'yaw_minus':.968773,'zoom1':1.210968,'zoom2':.807068}}
am={'schema':'vocal_r21_native_dynamic_proxy_contact.v0','source_fixture_sha256':m.SOURCE_SHA,'original_blend_sha256':'a'*64,
    'original_raw_sha256':'b'*64,'original_video_sha256':'c'*64,'anatomy':'UNVERIFIED','contact':'UNKNOWN'}
bm={**am,'schema':'vocal_r21_original_camera_profile_readback.v0'}
assert m.gate(a,b,am,bm)['added_intersection_pairs']==641
assert m.mutations(a,b,am,bm)==10
print('PASS_R22_MATH_AND_HOLD_PRECHECK original fictional source summary only')
