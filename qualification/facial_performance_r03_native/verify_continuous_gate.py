"""Independent clock and packet readback; not vertex replay or physical qualification."""
import argparse
import copy
import itertools
import json
from pathlib import Path
from verify_interpolated_lip_key import (
    FILES, PACKET, need, digest, number, near, vector, boundary, lipcheck,
    admit as admit_interpolation,
)

MODES = ("hard", "pre", "in")
SAMPLES = range(0, 96000, 500)
COORDS = ("mouth_cap_world_m", "far_cap_world_m", "jaw_pivot_world_m")
GATE_PACKET = "continuous_gate_screen.json"


def ramp(sample, start, end):
    u = min(1., max(0., (sample-start)/(end-start)))
    return 3*u*u - 2*u*u*u


def expected_weights(mode, s):
    t = min(40000, max(24000, s))
    a, b = (24000, 30000) if t <= 30000 else (30000, 40000)
    f = (t-a)/(b-a)
    if mode == "hard":
        gain = float(24000 <= s < 42000)
    else:
        f = ramp(t, a, b)
        start, end = (12000, 24000) if mode == "pre" else (24000, 30000)
        gain = ramp(s, start, end)*ramp(52000-s, 0, 10000)
    return [gain*((1-f) if k == a else f if k == b else 0.)
            for k in (24000, 30000, 40000)]


def admit(d, raw, fixture):
    need(d["schema"] == "scp.r03.continuous_gate_screen.v0", "SCHEMA")
    boundary(d)
    need(d["input_sha256"] == {k:digest(v) for k,v in raw.items()}
         and d["fixture_sha256"] == digest(fixture), "INPUT_BINDING")
    need(type(d["sample_stride"]) is int and d["sample_stride"] == 500, "STRIDE")
    rows = d["records"]
    expected = list(itertools.product(MODES, SAMPLES))
    need(len(rows) == len(expected) and
         [(r["mode"], r["sample"]) for r in rows] == expected, "ORDER_COVERAGE")
    refs = {r["sample"]:r for r in rows if r["mode"] == "hard"}
    for r in rows:
        mode, s = r["mode"], r["sample"]
        need(type(s) is int, "CLOCK_TYPE")
        w = expected_weights(mode, s)
        need(len(r["weights"]) == 3, "WEIGHT_SHAPE")
        for a,b in zip(r["weights"], w):
            near(a,b,1e-12)
            need(0 <= a <= 1, "WEIGHT_DOMAIN")
        base = refs[s]
        for k in COORDS:
            vector(r[k],base[k])
        for key in ("lips", "baseline_lips"):
            need(set(r[key]) == {"upper", "lower"}, "LIP_COVERAGE")
        for n in ("upper", "lower"):
            lipcheck(r["baseline_lips"][n],base["baseline_lips"][n])
            fixed = n == "upper" or sum(w) == 0
            lipcheck(r["lips"][n],r["baseline_lips"][n] if fixed else None)
        v = r["correction_velocity_max_m_s"]
        if s == 0:
            need(v is None,"INITIAL_SPEED_UNKNOWN")
        else:
            number(v,True)
            if sum(w) == 0 and sum(expected_weights(mode,s-500)) == 0:
                need(v <= 0.000576, "NEUTRAL_SPEED")
        strain = number(r["max_edge_relative_change"],True)
        if sum(w) == 0:
            need(strain <= 1e-6,"NEUTRAL_STRAIN")
    summary = []
    for mode in MODES:
        group = [r for r in rows if r["mode"] == mode]
        phase = [r for r in group if 24000 <= r["sample"] < 42000]
        peak = max(group[1:],key=lambda r:r["correction_velocity_max_m_s"])
        summary.append(dict(mode=mode,
            worst_lower_cap_m=max(r["lips"]["lower"]["region_sampled_min_m"]["mouth_cap"] for r in phase),
            lower_cap_candidate_samples=sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in phase),
            lower_shaft_candidate_samples=sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["shaft"]>0 for r in group),
            peak_correction_velocity_m_s=peak["correction_velocity_max_m_s"],
            peak_relative_edge_change=max(r["max_edge_relative_change"] for r in group)))
    need(d["summary"] == summary, "SUMMARY_DRIFT")
    return dict(summary=summary, records=len(rows), physical_contact="UNKNOWN",
                treatment_selected=False, physical_or_activity_acceptance=False,
                native_vertex_replay=False, speed_and_strain="PRODUCER_SCALARS_ONLY",
                causal_factor_isolation=False)


def controls(d,raw,fixture):
    edits = (
        lambda x:x.update(physical_contact="PASS"),
        lambda x:x.update(treatment_selected=True),
        lambda x:x.update(physical_or_activity_acceptance=True),
        lambda x:x["input_sha256"].update(interpolated="0"*64),
        lambda x:x.update(sample_stride=501),
        lambda x:x["records"].pop(),
        lambda x:x["records"].reverse(),
        lambda x:x["records"][0].update(sample=False),
        lambda x:x["records"][0].update(weights=[1,0,0]),
        lambda x:x["records"][0].update(correction_velocity_max_m_s=0.),
        lambda x:x["records"][1].update(correction_velocity_max_m_s=float("nan")),
        lambda x:x["records"][0].update(max_edge_relative_change=.1),
        lambda x:x["records"][192]["mouth_cap_world_m"].__setitem__(0,99),
        lambda x:x["records"][192]["baseline_lips"]["lower"]["region_overlap_candidate_counts"].update(shaft=999),
        lambda x:x["records"][0]["lips"]["upper"]["region_sampled_min_m"].update(mouth_cap=-1),
        lambda x:x["summary"][0].update(lower_cap_candidate_samples=0),
    )
    for edit in edits:
        mutant=copy.deepcopy(d)
        edit(mutant)
        try:
            admit(mutant,raw,fixture)
        except (ValueError,TypeError,KeyError):
            continue
        raise RuntimeError("MUTANT_ACCEPTED")
    return len(edits)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--fixture",type=Path,required=True)
    args=parser.parse_args()
    raw={k:(args.artifact/v).read_bytes() for k,v in FILES.items()}
    fixture=args.fixture.read_bytes()
    prior=(args.artifact/PACKET).read_bytes()
    admit_interpolation(json.loads(prior),raw,fixture)
    raw["interpolated"]=prior
    packet=(args.artifact/GATE_PACKET).read_bytes()
    d=json.loads(packet)
    result=admit(d,raw,fixture)
    result.update(packet_sha256=digest(packet),controls_passed=controls(d,raw,fixture))
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
