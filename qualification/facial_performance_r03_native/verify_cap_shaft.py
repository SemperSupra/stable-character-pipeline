"""Independent regional readback of source-original R03 diagnostics (stdlib).
No geometry, treatment, contact, or physical acceptance is inferred.
"""
import argparse
import copy
import itertools
import json
import math
from pathlib import Path
from verify_bilateral import assess as assess_doe, controls as doe_controls, digest, require
from verify_surface import assess as assess_surface, read

REGIONS = ("mouth_cap", "shaft", "far_cap")
LIPS = ("upper", "lower")
ZERO = (0., 0., 0.)


def finite(v):
    return type(v) in (float, int) and math.isfinite(v)


def vector(v):
    require(isinstance(v, list) and len(v) == 3 and all(map(finite, v)), "COORDINATE")
    return v


def assess(packet, design, phase, doe, raw, fixture, witness_raw, doe_raw):
    require(packet["schema"] == "scp.r03.cap_shaft_diagnostic.v0", "SCHEMA")
    require(packet["blend_sha256"] == digest(raw)
            and packet["fixture_sha256"] == digest(fixture)
            and packet["witness_sha256"] == digest(witness_raw)
            and packet["doe_sha256"] == digest(doe_raw), "BINDING")
    require(packet["physical_contact"] == "UNKNOWN"
            and packet["treatment_selected"] is False
            and packet["physical_or_activity_acceptance"] is False
            and packet["distance_semantics"] == "UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY"
            and packet["overlap_semantics"] == "BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH", "EPISTEMIC")
    require(len(design["nondominated"]) == 1, "TREATMENT")
    treatment = tuple(design["nondominated"][0]["factors"])
    require(treatment != ZERO and tuple(packet["diagnostic_treatment_only"]) == treatment, "TREATMENT")
    samples = range(phase["lip_phase_start_sample"], phase["lip_phase_end_exclusive_sample"], 2000)
    expected = set(itertools.product(samples, (ZERO, treatment)))
    earlier = {(r["sample"], tuple(r["factors"])): r["lips"] for r in doe["records"]}
    rows = {}
    for r in packet["records"]:
        key = (r["sample"], tuple(r["factors"]))
        require(type(r["sample"]) is int and key in expected and key not in rows, "COVERAGE")
        mouth, far = vector(r["mouth_cap_world_m"]), vector(r["far_cap_world_m"])
        vector(r["jaw_pivot_world_m"])
        delta = [a-b for a,b in zip(mouth, far)]
        length = math.hypot(*delta)
        require(length > 2e-6 and math.isfinite(length), "AXIS")
        axis = [a/length for a in delta]
        require(set(r["lips"]) == set(LIPS), "LIPS")
        for lip in LIPS:
            m = r["lips"][lip]
            c = vector(m["mesh_vertex_centroid_world_m"])
            rel = [a-b for a,b in zip(c, mouth)]
            axial = sum(a*b for a,b in zip(rel, axis))
            radial = math.hypot(*(a-axial*b for a,b in zip(rel, axis)))
            av, rv = m["centroid_axial_from_mouth_cap_m"], m["centroid_radial_from_axis_m"]
            require(finite(av) and finite(rv) and rv >= 0 and
                    abs(av-axial) <= 1e-6 and abs(rv-radial) <= 1e-6, "COORDINATE")
            distances, counts = m["region_sampled_min_m"], m["region_overlap_candidate_counts"]
            require(set(distances) == set(counts) == set(REGIONS), "REGION")
            require(all(finite(v) and v >= 0 for v in distances.values())
                    and finite(m["reverse_lip_vertex_sampled_min_m"])
                    and m["reverse_lip_vertex_sampled_min_m"] >= 0
                    and all(type(v) is int and v >= 0 for v in counts.values()), "METRIC")
            old = earlier[key][lip]
            require(sum(counts.values()) == old["overlap_candidates"], "PARTITION")
            require(distances["mouth_cap"] <= old["min_m"] + 1e-6, "CAP_SUPERSET")
        rows[key] = r["lips"]
    require(set(rows) == expected, "COVERAGE")
    def summary(f):
        return {lip: {reg: {
            "worst_sampled_min_m": max(rows[s,f][lip]["region_sampled_min_m"][reg] for s in samples),
            "candidate_frames": sum(rows[s,f][lip]["region_overlap_candidate_counts"][reg] > 0 for s in samples),
            "candidate_pairs": sum(rows[s,f][lip]["region_overlap_candidate_counts"][reg] for s in samples)
        } for reg in REGIONS} for lip in LIPS}
    return {"records": len(rows), "diagnostic_treatment_only": list(treatment),
            "baseline": summary(ZERO), "experimental": summary(treatment),
            "physical_contact": "UNKNOWN", "treatment_selected": False,
            "physical_or_activity_acceptance": False}


def controls(p, *args):
    def lower(x):
        return x["records"][0]["lips"]["lower"]
    cases = [
        ("BINDING", lambda x: x.update(doe_sha256="0"*64)),
        ("EPISTEMIC", lambda x: x.update(physical_contact="PASS")),
        ("TREATMENT", lambda x: x.update(diagnostic_treatment_only=[0,0,0])),
        ("COVERAGE", lambda x: x["records"].pop()),
        ("COVERAGE", lambda x: x["records"].append(x["records"][0])),
        ("REGION", lambda x: lower(x)["region_overlap_candidate_counts"].pop("shaft")),
        ("METRIC", lambda x: lower(x)["region_sampled_min_m"].update(shaft=float("nan"))),
        ("PARTITION", lambda x: lower(x)["region_overlap_candidate_counts"].update(shaft=999999)),
        ("CAP_SUPERSET", lambda x: lower(x)["region_sampled_min_m"].update(mouth_cap=100.)),
        ("COORDINATE", lambda x: lower(x).update(centroid_radial_from_axis_m=100.)),
    ]
    for expected, mutate in cases:
        c = copy.deepcopy(p)
        mutate(c)
        try:
            assess(c, *args)
        except ValueError as exc:
            require(str(exc) == expected, "WRONG_REJECTION:"+str(exc))
        else:
            raise ValueError("CONTROL_ACCEPTED:"+expected)
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    args = parser.parse_args()
    root = args.artifact
    raw, fixture, witness_raw, doe_raw = (
        p.read_bytes() for p in (root/"synthetic_face_r03.blend", args.fixture,
        root/"evaluated_surface_observation.json", root/"bilateral_factor_screen.json"))
    witness, doe = read(witness_raw), read(doe_raw)
    phase = assess_surface(witness, fixture, raw)
    design = assess_doe(doe, witness, raw, witness_raw)
    packet = read((root/"cap_shaft_diagnostic.json").read_bytes())
    inputs = (design, phase, doe, raw, fixture, witness_raw, doe_raw)
    result = assess(packet, *inputs)
    result["regional_controls_passed"] = controls(packet, *inputs)
    result["doe_controls_passed"] = doe_controls(doe, witness, raw, witness_raw)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
