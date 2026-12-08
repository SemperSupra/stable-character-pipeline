"""Independent stdlib readback of fictional cap-anchored orientation screen.
Validate recorded coordinates and summaries, not native contact or mechanics.
"""
import argparse
import copy
import itertools
import json
import math
from pathlib import Path
from verify_bilateral import digest, require, assess as assess_doe
from verify_surface import read, assess as assess_surface
from verify_cap_shaft import assess as assess_regional, finite, vector, LIPS, REGIONS

LEVELS = (-math.pi/6, 0., math.pi/6)
DESIGN = tuple(itertools.product(LEVELS, repeat=2))
TOL = 2e-6


def close(a, b):
    return math.dist(vector(a), vector(b)) <= TOL


def assess(p, regional, raw, fixture, regional_raw, phase, admitted):
    require(p["schema"] == "scp.r03.cap_anchored_axis_screen.v0", "SCHEMA")
    require(p["blend_sha256"] == digest(raw) and p["fixture_sha256"] == digest(fixture)
            and p["regional_sha256"] == digest(regional_raw), "BINDING")
    require(p["physical_contact"] == "UNKNOWN" and p["treatment_selected"] is False
            and p["physical_or_activity_acceptance"] is False
            and p["distance_semantics"] == "UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY"
            and p["overlap_semantics"] == "BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH", "EPISTEMIC")
    require(p["factors"] == ["world_x_rad", "world_z_rad"] and tuple(p["levels"]) == LEVELS,
            "DESIGN")
    treatment = admitted["diagnostic_treatment_only"]
    require(p["reference_translation_and_jaw"] == treatment, "REFERENCE")
    samples = range(phase["lip_phase_start_sample"], phase["lip_phase_end_exclusive_sample"], 2000)
    refs = {r["sample"]:r for r in regional["records"] if r["factors"] == treatment}
    require(set(refs) == set(samples), "REFERENCE")
    expected = set(itertools.product(samples, DESIGN))
    rows = {}
    max_error = 0.
    for r in p["records"]:
        key = (r["sample"], tuple(r["factors"]))
        require(type(r["sample"]) is int and all(map(finite, r["factors"]))
                and key in expected and key not in rows, "COVERAGE")
        a,b = key[1]
        ref = refs[key[0]]
        cap = vector(ref["mouth_cap_world_m"])
        require(close(r["mouth_cap_world_m"],cap), "ANCHOR")
        require(close(r["jaw_pivot_world_m"],ref["jaw_pivot_world_m"]), "PIVOT")
        x,y,z = [u-v for u,v in zip(ref["far_cap_world_m"],cap)]
        y,z = y*math.cos(a)-z*math.sin(a), y*math.sin(a)+z*math.cos(a)
        x,y = x*math.cos(b)-y*math.sin(b), x*math.sin(b)+y*math.cos(b)
        far_expected = [cap[0]+x,cap[1]+y,cap[2]+z]
        far = vector(r["far_cap_world_m"])
        err = math.dist(far,far_expected)
        require(err <= TOL,"ENDPOINT")
        max_error = max(max_error,err)
        mouth = r["mouth_cap_world_m"]
        delta = [u-v for u,v in zip(mouth,far)]
        length = math.hypot(*delta)
        require(length > TOL and math.isfinite(length), "AXIS")
        axis = [u/length for u in delta]
        require(set(r["lips"]) == set(LIPS),"LIPS")
        for lip in LIPS:
            m,old = r["lips"][lip],ref["lips"][lip]
            c = vector(m["mesh_vertex_centroid_world_m"])
            require(close(c,old["mesh_vertex_centroid_world_m"]), "LIP_DRIFT")
            rel = [u-v for u,v in zip(c,mouth)]
            axial = sum(u*v for u,v in zip(rel,axis))
            radial = math.hypot(*(u-axial*v for u,v in zip(rel,axis)))
            av,rv = m["centroid_axial_from_mouth_cap_m"],m["centroid_radial_from_axis_m"]
            require(finite(av) and finite(rv) and rv >= 0 and
                    abs(av-axial)<=TOL and abs(rv-radial)<=TOL, "COORDINATE")
            d,k = m["region_sampled_min_m"],m["region_overlap_candidate_counts"]
            require(set(d)==set(k)==set(REGIONS),"REGION")
            rev=m["reverse_lip_vertex_sampled_min_m"]
            require(all(finite(v) and v>=0 for v in d.values()) and finite(rev) and rev>=0
                    and all(type(v) is int and v>=0 for v in k.values()), "METRIC")
            if a==b==0.:
                require(k==old["region_overlap_candidate_counts"] and
                        all(abs(d[n]-old["region_sampled_min_m"][n])<=TOL for n in REGIONS)
                        and abs(rev-old["reverse_lip_vertex_sampled_min_m"])<=TOL,"ZERO_REPLAY")
        rows[key]=r
    require(set(rows)==expected,"COVERAGE")
    summary=[]
    for f in DESIGN:
        group=[rows[s,f] for s in samples]
        summary.append({"factors":list(f),"lips":{
            n:{"worst_sampled_cap_min_m":max(r["lips"][n]["region_sampled_min_m"]["mouth_cap"] for r in group),
               "shaft_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["shaft"]>0 for r in group),
               "cap_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in group)}
            for n in LIPS}})
    require(p["summary"]==summary,"SUMMARY")
    return {"records":len(rows),"summary":summary,"max_endpoint_error_m":max_error,
            "physical_contact":"UNKNOWN","treatment_selected":False,"physical_or_activity_acceptance":False}


def controls(p,*args):
    def lip(x):
        return x["records"][0]["lips"]["lower"]
    def zero(x):
        return next(r for r in x["records"] if r["factors"]==[0.,0.])["lips"]["lower"]
    cases=[
        ("BINDING",lambda x:x.update(regional_sha256="0"*64)),
        ("EPISTEMIC",lambda x:x.update(treatment_selected=True)),
        ("DESIGN",lambda x:x.update(levels=[-1.,0.,1.])),
        ("COVERAGE",lambda x:x["records"].pop()),
        ("COVERAGE",lambda x:x["records"].append(x["records"][0])),
        ("ANCHOR",lambda x:x["records"][0]["mouth_cap_world_m"].__setitem__(0,100.)),
        ("ENDPOINT",lambda x:x["records"][0]["far_cap_world_m"].__setitem__(0,100.)),
        ("PIVOT",lambda x:x["records"][0]["jaw_pivot_world_m"].__setitem__(0,100.)),
        ("LIP_DRIFT",lambda x:lip(x)["mesh_vertex_centroid_world_m"].__setitem__(0,100.)),
        ("COORDINATE",lambda x:lip(x).update(centroid_radial_from_axis_m=100.)),
        ("METRIC",lambda x:lip(x)["region_sampled_min_m"].update(shaft=float("nan"))),
        ("ZERO_REPLAY",lambda x:zero(x)["region_overlap_candidate_counts"].update(shaft=99999)),
        ("SUMMARY",lambda x:x["summary"][0]["lips"]["lower"].update(cap_candidate_frames=99)),
    ]
    for expected, mutate in cases:
        c=copy.deepcopy(p)
        mutate(c)
        try:
            assess(c,*args)
        except ValueError as exc:
            require(str(exc)==expected,"WRONG_REJECTION:"+str(exc))
        else:
            raise ValueError("CONTROL_ACCEPTED:"+expected)
    return len(cases)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--fixture",type=Path,required=True)
    args=parser.parse_args()
    root=args.artifact
    raw,fixture,witness_raw,doe_raw,regional_raw,axis_raw=(
        p.read_bytes() for p in (root/"synthetic_face_r03.blend",args.fixture,
        root/"evaluated_surface_observation.json",root/"bilateral_factor_screen.json",
        root/"cap_shaft_diagnostic.json",root/"cap_axis_screen.json"))
    witness,doe,regional,p=map(read,(witness_raw,doe_raw,regional_raw,axis_raw))
    phase=assess_surface(witness,fixture,raw)
    design=assess_doe(doe,witness,raw,witness_raw)
    admitted=assess_regional(regional,design,phase,doe,raw,fixture,witness_raw,doe_raw)
    inputs=(regional,raw,fixture,regional_raw,phase,admitted)
    result=assess(p,*inputs)
    result["axis_controls_passed"]=controls(p,*inputs)
    result["axis_packet_sha256"]=digest(axis_raw)
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
