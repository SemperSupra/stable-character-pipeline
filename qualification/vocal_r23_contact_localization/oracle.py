#!/usr/bin/env python3
"""Independent R23-A localization of original R21 fictional lip BVH regressions.

Consumes genuine source-bound R21 observations; never certifies contact, tissue,
material, containment, forces, pressure, or actual human/animal anatomy.
"""
if not __debug__:
    raise RuntimeError("optimized Python disables R23-A intersection localization admission")
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qualification.vocal_r21_dynamic_contact import oracle as source_oracle

PARTS=source_oracle.TARGETS
BASELINE=(6578,7219,37)

def need(ok,reason):
    if not ok:
        raise AssertionError(reason)

def within(inner,outer):
    return all(outer[a]<=inner[a] and inner[a+1]<=outer[a+1] for a in (0,2,4))

def analyze(r,strict=True):
    upstream=source_oracle.policy(r)
    need(r["geometry_units"]=="BLENDER_WORLD_UNCALIBRATED", "UNIT_PROMOTION")
    need(r["measurement_limits"]==[
        "BVH_TRIANGLE_SURFACE_OVERLAP_NOT_VOLUME_CONTAINMENT",
        "RECIPROCAL_VERTEX_TO_SURFACE_PROXIMITY_NOT_SIGNED_CONTACT"],"SOURCE_LIMITS")
    groups={name:{"other":name,"original_intersection_pairs":0,
                  "derived_intersection_pairs":0,
                  "increase":0,"decrease":0,
                  "closer_cells":0,"lip_inside_neighbor_aabb_warnings":0,
                  "neighbor_inside_lip_aabb_warnings":0,
                  "largest_frame_increase":0,"largest_increase_frame":None}
            for name in PARTS}
    cells=[]
    for i,(orig,derived) in enumerate(zip(r["original"],r["derived"])):
        need(orig["frame"]==derived["frame"]==i+1, "FRAME_ORDER")
        for j,name in enumerate(PARTS):
            x,y=orig["pairs"][j],derived["pairs"][j]
            need(x["other"]==y["other"]==name,"PAIR_ORDER")
            diff=y["triangle_intersection_pairs"]-x["triangle_intersection_pairs"]
            nearer=x["sampled_min_vertex_surface_distance"]-y["sampled_min_vertex_surface_distance"]
            row=groups[name]
            row["original_intersection_pairs"]+=x["triangle_intersection_pairs"]
            row["derived_intersection_pairs"]+=y["triangle_intersection_pairs"]
            row["increase"]+=max(0,diff)
            row["decrease"]+=max(0,-diff)
            row["closer_cells"]+=int(nearer>0.001)
            for label,metric in (("lip_inside_neighbor_aabb_warnings",
                                  within(derived["parts"]["R03_UpperLip"]["bbox"],derived["parts"][name]["bbox"])),
                                 ("neighbor_inside_lip_aabb_warnings",
                                  within(derived["parts"][name]["bbox"],derived["parts"]["R03_UpperLip"]["bbox"]))):
                row[label]+=int(metric)
            if diff>row["largest_frame_increase"]:
                row["largest_frame_increase"]=diff
                row["largest_increase_frame"]=i+1
            if diff!=0 or nearer>0.001:
                cells.append({"frame":i+1,"sample_index":i*2000,"neighbor":name,
                              "original_intersections":x["triangle_intersection_pairs"],
                              "derived_intersections":y["triangle_intersection_pairs"],
                              "delta":diff,"closer_by_more_than_0p001":nearer>0.001})
    total_original=sum(x["original_intersection_pairs"] for x in groups.values())
    total_derived=sum(x["derived_intersection_pairs"] for x in groups.values())
    closer=sum(x["closer_cells"] for x in groups.values())
    need((total_original,total_derived,closer)==
         (upstream["source_triangle_pair_intersections"],
          upstream["derived_triangle_pair_intersections"],
          upstream["proximity_cells_closer_by_0p001_world_units"]), "INDEPENDENT_REAGGREGATION")
    need(sum(x["increase"]-x["decrease"] for x in groups.values())==total_derived-total_original,
         "DELTA_CONSERVATION")
    if strict:
        need((total_original,total_derived,closer)==BASELINE,"PINNED_R22_SOURCE_DRIFT")
        need(total_derived>total_original,"EXPECTED_SOURCE_REGRESSION_MISSING")
    cells.sort(key=lambda c:(-max(0,c["delta"]),c["frame"],c["neighbor"]))
    return {"schema":"vocal_r23_contact_localization.v0",
            "source_fixture_sha256":r["source_fixture_sha256"],
            "original_blend_sha256":r["original_blend_sha256"],
            "derived_blend_sha256":r["derived_blend_sha256"],
            "source_native_frames":48,"compared_pairs":288,
            "original_intersection_pairs":total_original,
            "derived_intersection_pairs":total_derived,
            "net_increase":total_derived-total_original,
            "closer_cells":closer,"by_neighbor":list(groups.values()),
            "largest_delta_cells":cells[:12],
            "diagnostic":"PINNED_SOURCE_LOCALIZED" if strict else "SYNTHETIC_STRUCTURE_ONLY",
            "collision":"HOLD_INCREASED_BVH_TRIANGLE_PAIR_COUNT",
            "full_mesh_containment":"UNMEASURED",
            "signed_surface_distance":"UNMEASURED",
            "contact_forces":"UNMEASURED",
            "physical_material":"UNMEASURED",
            "anatomy":"UNVERIFIED",
            "aabb_warnings_are_not_solid_containment":True}

def negative_controls(r):
    changes=[
        ("forge_source",lambda x:x.__setitem__("source_fixture_sha256","f"*64)),
        ("fake_contact",lambda x:x.__setitem__("contact","VALIDATED")),
        ("fake_anatomy",lambda x:x.__setitem__("anatomy","VERIFIED")),
        ("missing_frame",lambda x:x["derived"].pop()),
        ("changed_sample",lambda x:x["derived"][2].__setitem__("source_sample_index",2001)),
        ("changed_pair",lambda x:x["derived"][4]["pairs"][0].__setitem__("other","unknown")),
        ("negative_count",lambda x:x["original"][1]["pairs"][0].__setitem__("triangle_intersection_pairs",-1)),
        ("float_count",lambda x:x["derived"][2]["pairs"][0].__setitem__("triangle_intersection_pairs",1.25)),
        ("nan_distance",lambda x:x["derived"][3]["pairs"][0].__setitem__("sampled_min_vertex_surface_distance",float("nan"))),
        ("fake_unit",lambda x:x.__setitem__("geometry_units","SI_METER_CALIBRATED")),
        ("missing_limit",lambda x:x.__setitem__("measurement_limits",[])),
        ("nonupper_move",lambda x:x["derived"][0]["parts"]["R03_Cup"]["bbox"].__setitem__(0,100.0)),
    ]
    for name,effect in changes:
        x=copy.deepcopy(r)
        effect(x)
        try:
            analyze(x,strict=False)
        except (AssertionError, KeyError, ValueError):
            continue
        raise AssertionError("MUTANT_FALSE_PASS_"+name)
    return len(changes)

def main():
    if len(sys.argv)!=4:
        raise SystemExit("usage: oracle.py <r21-native-contact.json> <original.blend> <derived.blend>")
    path,original,derived=map(Path,sys.argv[1:])
    r=json.loads(path.read_text())
    need(r["original_blend_sha256"]==hashlib.sha256(original.read_bytes()).hexdigest() and
         r["derived_blend_sha256"]==hashlib.sha256(derived.read_bytes()).hexdigest(),
         "ACTUAL_NATIVE_BLEND_SHA_MISMATCH")
    receipt=analyze(r,strict=True)
    receipt["mutants_rejected"]=negative_controls(r)
    print("PASS_R23_A_PINNED_NATIVE_LOCALIZATION_SCIENTIFIC_HOLD",json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
