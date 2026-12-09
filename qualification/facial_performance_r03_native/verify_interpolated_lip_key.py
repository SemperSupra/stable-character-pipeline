"""Read-only admission of fictional R03 interpolation evidence; not native replay or contact acceptance."""
import argparse
import copy
import hashlib
import itertools
import json
import math
from pathlib import Path

FILES = dict(blend="synthetic_face_r03.blend", axis="cap_axis_screen.json",
             regional="cap_shaft_diagnostic.json", witness="evaluated_surface_observation.json",
             doe="bilateral_factor_screen.json", rest_skin="lower_lip_rest_skin_screen.json",
             static="static_lower_lip_key_screen.json")
PACKET = "interpolated_lower_lip_key_screen.json"
ANCHORS = (24000, 30000, 40000)
SAMPLES = tuple(range(24000, 42000, 2000))
LEVELS = (0., .5, 1.)
REGIONS = {"mouth_cap", "shaft", "far_cap"}
TOL = 3e-6


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def number(x, nonnegative=False):
    need(type(x) in (float, int) and math.isfinite(x) and
         (not nonnegative or x >= 0), "NUMERIC_DOMAIN")
    return x


def near(a, b, tol=TOL):
    need(abs(number(a)-number(b)) <= tol, "NUMERIC_DRIFT")


def vector(a, b):
    need(len(a)==len(b)==3, "VECTOR_SHAPE")
    for x,y in zip(a,b):
        near(x,y)


def boundary(d):
    need(d["physical_contact"]=="UNKNOWN" and d["treatment_selected"] is False
         and d["physical_or_activity_acceptance"] is False, "ACCEPTANCE_BOUNDARY")


def lipcheck(lip, reference=None):
    distances=lip["region_sampled_min_m"]
    counts=lip["region_overlap_candidate_counts"]
    need(set(distances)==set(counts)==REGIONS,"REGION_COVERAGE")
    for k in REGIONS:
        number(distances[k],True)
        need(type(counts[k]) is int and counts[k]>=0,"COUNT_DOMAIN")
    number(lip["reverse_lip_vertex_sampled_min_m"],True)
    number(lip["centroid_axial_from_mouth_cap_m"])
    number(lip["centroid_radial_from_axis_m"],True)
    vector(lip["mesh_vertex_centroid_world_m"],lip["mesh_vertex_centroid_world_m"])
    if reference is not None:
        vector(lip["mesh_vertex_centroid_world_m"],reference["mesh_vertex_centroid_world_m"])
        for k in REGIONS:
            near(distances[k],reference["region_sampled_min_m"][k])
            need(counts[k]==reference["region_overlap_candidate_counts"][k],"COUNT_DRIFT")
        for k in ("reverse_lip_vertex_sampled_min_m","centroid_axial_from_mouth_cap_m","centroid_radial_from_axis_m"):
            near(lip[k],reference[k])


def admit(d, raw, fixture):
    need(d["schema"]=="scp.r03.interpolated_lower_lip_key_screen.v0","SCHEMA")
    boundary(d)
    need(d["input_sha256"]=={k:digest(v) for k,v in raw.items()}
         and d["fixture_sha256"]==digest(fixture),"INPUT_BINDING")
    need(d["distance_semantics"]=="UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY"
         and d["overlap_semantics"]=="BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH","SEMANTICS")
    need(d["anchor_samples"]==list(ANCHORS) and d["held_out_samples"]==6
         and d["off_phase_neutral_frames"]==39,"DESIGN")
    rest=json.loads(raw["rest_skin"])
    static=json.loads(raw["static"])
    for dep,exclude in ((rest,{"rest_skin","static"}),(static,{"static"})):
        boundary(dep)
        need(dep["fixture_sha256"]==digest(fixture) and
             dep["input_sha256"]=={k:digest(v) for k,v in raw.items() if k not in exclude},"DEPENDENCY_BINDING")
    refs={(r["sample"],r["jaw_skin_enabled"]):r for r in rest["records"] if r["rest_local_z_offset_m"]==0}
    need(set(refs)==set(itertools.product(SAMPLES,(False,True))),"REFERENCE_COVERAGE")
    rows=d["records"]
    need(len(rows)==27 and {(r["sample"],r["key_value"]) for r in rows}==
         set(itertools.product(SAMPLES,LEVELS)),"COVERAGE")
    for r in rows:
        s,a=r["sample"],r["key_value"]
        need(type(s) is int and type(a) in (int,float),"CLOCK_TYPE")
        need(r["held_out"] is (s not in ANCHORS),"HOLDOUT_LABEL")
        w=([ (30000-s)/6000,(s-24000)/6000,0 ] if s<=30000 else
           [0,(40000-s)/10000,(s-30000)/10000])
        need(len(r["anchor_weights"])==3,"WEIGHT_SHAPE")
        for actual,expected in zip(r["anchor_weights"],w):
            near(actual,expected,1e-12)
        need(number(r["max_affine_vertex_error_m"],True)<=TOL,"AFFINE_ORACLE")
        number(r["max_edge_relative_change"],True)
        residual=number(r["max_bypass_vertex_residual_m"],True)
        base=refs[(s,True)]
        for k in ("mouth_cap_world_m","far_cap_world_m","jaw_pivot_world_m"):
            vector(r[k],base[k])
        need(set(r["lips"])=={"upper","lower"},"LIP_COVERAGE")
        lipcheck(r["lips"]["upper"],base["lips"]["upper"])
        expected=base if a==0 else refs[(s,False)] if a==1 and s in ANCHORS else None
        lipcheck(r["lips"]["lower"],expected["lips"]["lower"] if expected else None)
        if a==1 and s in ANCHORS:
            need(residual<=TOL,"ANCHOR_RESIDUAL")
    summaries=[]
    for a in LEVELS:
        group=[r for r in rows if r["key_value"]==a]
        summaries.append({"key_value":a,"lips":{n:{
            "worst_sampled_cap_min_m":max(r["lips"][n]["region_sampled_min_m"]["mouth_cap"] for r in group),
            "cap_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in group),
            "shaft_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["shaft"]>0 for r in group)}
            for n in ("upper","lower")}})
    need(d["summary"]==summaries,"SUMMARY_DRIFT")
    return {"summary":summaries,"held_out_worst_lower_cap_m":{
        str(a):max(r["lips"]["lower"]["region_sampled_min_m"]["mouth_cap"] for r in rows
                   if r["key_value"]==a and r["held_out"]) for a in LEVELS},
        "max_reported_edge_relative_change":max(r["max_edge_relative_change"] for r in rows if r["key_value"]==1),
        "max_reported_bypass_residual_m":max(r["max_bypass_vertex_residual_m"] for r in rows if r["key_value"]==1),
        "physical_contact":"UNKNOWN","treatment_selected":False,
        "physical_or_activity_acceptance":False,"native_vertex_replay":False,
        "continuous_phase_gating":"NOT_TESTED"}


def controls(d,raw,fixture):
    def rejected(edit):
        mutant=copy.deepcopy(d)
        edit(mutant)
        try:
            admit(mutant,raw,fixture)
        except (ValueError,TypeError,KeyError):
            return
        raise RuntimeError("MUTANT_ACCEPTED")
    for edit in (
        lambda x:x.update(physical_contact="PASS"),
        lambda x:x.update(treatment_selected=True),
        lambda x:x["input_sha256"].update(blend="0"*64),
        lambda x:x["records"].pop(),
        lambda x:x["records"][0].update(held_out=True),
        lambda x:x["records"][0].update(anchor_weights=[0,1,0]),
        lambda x:x["records"][0].update(max_edge_relative_change=float("nan")),
        lambda x:x["records"][0].update(max_affine_vertex_error_m=.01),
        lambda x:x["records"][0]["mouth_cap_world_m"].__setitem__(0,99),
        lambda x:x["records"][0]["lips"]["upper"]["region_overlap_candidate_counts"].update(shaft=999),
        lambda x:x["summary"][0]["lips"]["lower"].update(cap_candidate_frames=9),
        lambda x:x["records"][0]["lips"]["lower"]["region_sampled_min_m"].update(mouth_cap=-1),
    ):
        rejected(edit)
    return 12


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--fixture",type=Path,required=True)
    args=parser.parse_args()
    raw={k:(args.artifact/v).read_bytes() for k,v in FILES.items()}
    packet=(args.artifact/PACKET).read_bytes()
    fixture=args.fixture.read_bytes()
    d=json.loads(packet)
    result=admit(d,raw,fixture)
    result.update(packet_sha256=digest(packet),controls_passed=controls(d,raw,fixture),records=27)
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
