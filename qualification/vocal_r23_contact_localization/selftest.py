#!/usr/bin/env python3
"""Small, deterministic synthetic controls. Actual R21 native source only on GHA."""
import copy
import importlib.util
from pathlib import Path
import sys
PATH=Path(__file__).with_name("oracle.py")
spec=importlib.util.spec_from_file_location("r23_contact_localization",PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def make():
    parts=m.source_oracle.PARTS; targets=m.PARTS
    out=[]
    for derived in (False,True):
        frames=[]
        for i in range(48):
            pts={n:{"vertex_count":8,"triangle_count":12,
                    "bbox":[0.,1.,0.,1.,0.,1.]} for n in parts}
            pairs=[{"other":n,"triangle_intersection_pairs":
                    (4 if derived else 2) if i==4 and n==targets[0] else 0,
                    "sampled_min_vertex_surface_distance":
                    (0.01 if derived else 0.02) if i==4 and n==targets[0] else 0.2,
                    "target_triangle_count":12,"other_triangle_count":12}
                   for n in targets]
            frames.append({"frame":i+1,"source_sample_index":i*2000,
                           "purse":0.0,"volume_key":0.0 if derived else None,
                           "parts":pts,"pairs":pairs})
        out.append(frames)
    return {"schema":"vocal_r21_native_dynamic_proxy_contact.v0",
            "status":"MEASURED_PROXY_BVH_ONLY",
            "source_fixture_sha256":m.source_oracle.SHA,
            "original_blend_sha256":"a"*64,"derived_blend_sha256":"b"*64,
            "actor":"fictional_actor_a","rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
            "geometry_units":"BLENDER_WORLD_UNCALIBRATED",
            "sample_rate_hz":48000,"fps_num":24,"fps_den":1,
            "anatomy":"UNVERIFIED","material":"UNMEASURED","contact":"UNKNOWN",
            "airway_pressure_flow":"UNMEASURED",
            "measurement_limits":["BVH_TRIANGLE_SURFACE_OVERLAP_NOT_VOLUME_CONTAINMENT",
                                  "RECIPROCAL_VERTEX_TO_SURFACE_PROXIMITY_NOT_SIGNED_CONTACT"],
            "parts":list(parts),"pairs":list(targets),
            "original":out[0],"derived":out[1]}

r=make()
v=m.analyze(r,strict=False)
assert (v["original_intersection_pairs"],v["derived_intersection_pairs"],v["net_increase"],v["closer_cells"])==(2,4,2,1)
assert v["signed_surface_distance"]=="UNMEASURED" and v["anatomy"]=="UNVERIFIED"
assert len(v["largest_delta_cells"])==1 and v["largest_delta_cells"][0]["sample_index"]==8000
assert m.negative_controls(r)==12
try:m.analyze(r,strict=True)
except AssertionError as e:assert "PINNED_R22_SOURCE_DRIFT" in str(e)
else:raise AssertionError("FAKE_SOURCE_ACCEPTED_AS_PINNED")
print("PASS_R23_A_SOURCE_ONLY_12_NEGATIVE_CONTROLS_AND_LOCALIZATION")
