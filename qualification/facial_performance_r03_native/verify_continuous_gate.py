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


def expected_weights(mode, s, interpolation=None):
    t = min(40000, max(24000, s))
    a, b = (24000, 30000) if t <= 30000 else (30000, 40000)
    f = (t-a)/(b-a)
    if interpolation is None:
        interpolation = "linear" if mode == "hard" else "smooth"
    need(interpolation in ("linear", "smooth"), "ANCHOR_INTERPOLATION")
    if interpolation == "smooth":
        f = ramp(t, a, b)
    if mode == "hard":
        gain = float(24000 <= s < 42000)
    else:
        start, end = (12000, 24000) if mode == "pre" else (24000, 30000)
        gain = ramp(s, start, end)*ramp(52000-s, 0, 10000)
    return [gain*((1-f) if k == a else f if k == b else 0.)
            for k in (24000, 30000, 40000)]


def admit(d, raw, fixture, legacy=None):
    factorial = legacy is not None
    schema = "scp.r03.envelope_anchor_factorial.v0" if factorial else "scp.r03.continuous_gate_screen.v0"
    need(d["schema"] == schema, "SCHEMA")
    boundary(d)
    need(d["input_sha256"] == {k:digest(v) for k,v in raw.items()}
         and d["fixture_sha256"] == digest(fixture), "INPUT_BINDING")
    need(type(d["sample_stride"]) is int and d["sample_stride"] == 500, "STRIDE")
    rows = d["records"]
    factors = list(itertools.product(MODES, ("linear", "smooth"))) if factorial else [(m,None) for m in MODES]
    expected = [(m,i,s) for m,i in factors for s in SAMPLES]
    need(len(rows) == len(expected) and
         [(r["mode"], r.get("interpolation"), r["sample"]) for r in rows] == expected, "ORDER_COVERAGE")
    refs = {r["sample"]:r for r in rows[:len(SAMPLES)]}
    if factorial:
        admit(legacy, raw, fixture)
        replay = [{k:v for k,v in r.items() if k != "interpolation"} for r in rows
                  if r["interpolation"] == ("linear" if r["mode"] == "hard" else "smooth")]
        need(replay == legacy["records"], "LEGACY_REPLAY_DRIFT")
    for r in rows:
        mode, s = r["mode"], r["sample"]
        need(type(s) is int, "CLOCK_TYPE")
        interpolation = r.get("interpolation")
        w = expected_weights(mode, s, interpolation)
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
            if sum(w) == 0 and sum(expected_weights(mode,s-500,interpolation)) == 0:
                need(v <= 0.000576, "NEUTRAL_SPEED")
        strain = number(r["max_edge_relative_change"],True)
        if sum(w) == 0:
            need(strain <= 1e-6,"NEUTRAL_STRAIN")
    summary = []
    for mode,interpolation in factors:
        group = [r for r in rows if r["mode"] == mode and r.get("interpolation") == interpolation]
        phase = [r for r in group if 24000 <= r["sample"] < 42000]
        peak = max(group[1:],key=lambda r:r["correction_velocity_max_m_s"])
        summary.append(dict(mode=mode, **({"interpolation": interpolation} if factorial else {}),
            worst_lower_cap_m=max(r["lips"]["lower"]["region_sampled_min_m"]["mouth_cap"] for r in phase),
            lower_cap_candidate_samples=sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in phase),
            lower_shaft_candidate_samples=sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["shaft"]>0 for r in group),
            peak_correction_velocity_m_s=peak["correction_velocity_max_m_s"],
            peak_relative_edge_change=max(r["max_edge_relative_change"] for r in group)))
    need(d["summary"] == summary, "SUMMARY_DRIFT")
    return dict(summary=summary, records=len(rows), physical_contact="UNKNOWN",
                treatment_selected=False, physical_or_activity_acceptance=False,
                native_vertex_replay=False, speed_and_strain="PRODUCER_SCALARS_ONLY",
                causal_factor_isolation=False, **({"crossed_factor_packet_admitted": True} if factorial else {}))


def controls(d,raw,fixture,legacy=None):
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
    if legacy is not None:
        edits += (
            lambda x:x["records"][192].update(interpolation="linear"),
            lambda x:x["records"][192+65].update(weights=[1.,0.,0.]),
            lambda x:x["records"][48].update(max_edge_relative_change=.05),
        )
    for edit in edits:
        mutant=copy.deepcopy(d)
        edit(mutant)
        try:
            admit(mutant,raw,fixture,legacy)
        except (ValueError,TypeError,KeyError):
            continue
        raise RuntimeError("MUTANT_ACCEPTED")
    return len(edits)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--fixture",type=Path,required=True)
    parser.add_argument("--factorial",action="store_true",help="Admit crossed envelope/anchor treatments against legacy replay")
    args=parser.parse_args()
    raw={k:(args.artifact/v).read_bytes() for k,v in FILES.items()}
    fixture=args.fixture.read_bytes()
    prior=(args.artifact/PACKET).read_bytes()
    admit_interpolation(json.loads(prior),raw,fixture)
    raw["interpolated"]=prior
    legacy=json.loads((args.artifact/GATE_PACKET).read_bytes()) if args.factorial else None
    packet=(args.artifact/("envelope_anchor_factorial.json" if args.factorial else GATE_PACKET)).read_bytes()
    d=json.loads(packet)
    result=admit(d,raw,fixture,legacy)
    result.update(packet_sha256=digest(packet),controls_passed=controls(d,raw,fixture,legacy))
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
