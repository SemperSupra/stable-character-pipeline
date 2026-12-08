"""Independent clock and packet readback; including sampled vertex metric replay; not physical qualification."""
import argparse
import copy
import itertools
import json
import math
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


def admit_vertices(witness, packet):
    """Reconstruct sampled displacement and strain from exported world coordinates.
    Float32 native vector operations versus double precision here use explicit bounds.
    This is not a second native scene execution or a signed-contact oracle.
    """
    d = json.loads(packet)
    need(witness["schema"] == "scp.r03.factorial_vertex_witness.v0"
         and witness["packet_sha256"] == digest(packet)
         and witness["coordinate_space"] == "world_m"
         and type(witness["sample_stride"]) is int and witness["sample_stride"] == 500
         and witness["physical_contact"] == "UNKNOWN"
         and witness["physical_or_activity_acceptance"] is False, "VERTEX_BINDING")
    rows = witness["records"]
    need(len(rows) == len(d["records"]) == 1152, "VERTEX_ROW_COUNT")
    last = None
    topology = None
    baseline_by_sample = {}
    max_speed_error = max_strain_error = 0.
    for row, ref in zip(rows, d["records"]):
        need(type(row["sample"]) is int and all(row[k] == ref[k] for k in ("mode","interpolation","sample")), "VERTEX_ROW_ID")
        base, actual, edges = row["baseline"], row["corrected"], row["edges"]
        n = len(base)
        need(0 < n == len(actual) <= 100000 and bool(edges), "VERTEX_COVERAGE")
        for p in itertools.chain(base, actual):
            need(len(p) == 3 and all(type(x) in (int,float) and math.isfinite(x) for x in p), "VERTEX_FINITE")
        for e in edges:
            need(len(e) == 2 and all(type(i) is int and 0 <= i < n for i in e) and e[0] != e[1], "EDGE_INDEX")
        need(len({tuple(sorted(e)) for e in edges}) == len(edges), "EDGE_DUPLICATE")
        if topology is None:
            topology = (n, edges)
        need((n, edges) == topology, "EDGE_TOPOLOGY_DRIFT")
        sample = row["sample"]
        if sample in baseline_by_sample:
            need(base == baseline_by_sample[sample], "VERTEX_BASELINE_DRIFT")
        else:
            baseline_by_sample[sample] = base
        displacement = [tuple(a-b for a,b in zip(p,q)) for p,q in zip(actual,base)]
        if sum(ref["weights"]) == 0:
            need(max(math.hypot(*v) for v in displacement) <= 3e-6, "VERTEX_NEUTRAL")
        if sample == 0:
            need(ref["correction_velocity_max_m_s"] is None, "VERTEX_INITIAL_SPEED")
        else:
            speed = max(math.dist(p,q) for p,q in zip(displacement,last))*96.
            delta = abs(speed-ref["correction_velocity_max_m_s"])
            need(delta <= 1e-4, "VERTEX_SPEED_MISMATCH")
            max_speed_error = max(max_speed_error,delta)
        last = displacement
        strain = []
        for i,j in edges:
            length = math.dist(base[i],base[j])
            if length > 1e-8:
                strain.append(abs(math.dist(actual[i],actual[j])/length-1.))
        need(bool(strain), "VERTEX_NO_VALID_EDGES")
        delta = abs(max(strain)-ref["max_edge_relative_change"])
        need(delta <= 1e-5, "VERTEX_STRAIN_MISMATCH")
        max_strain_error = max(max_strain_error,delta)
    return dict(vertex_rows=len(rows), vertices_per_row=topology[0], edges_per_row=len(topology[1]),
                max_speed_error_m_s=max_speed_error, max_strain_error=max_strain_error,
                speed_tolerance_m_s=1e-4, strain_tolerance=1e-5,
                sampled_vertex_metric_replay=True, native_vertex_replay=False,
                physical_contact="UNKNOWN", physical_or_activity_acceptance=False)


def vertex_controls(witness, packet):
    # Copy only affected row, keeping the real witness immutable.
    edits = (
        lambda w: w.update(packet_sha256="0"*64),
        lambda w: w.update(physical_contact="PASS"),
        lambda w: w["records"].pop(),
        lambda w: w["records"][0].update(sample=True),
        lambda w: w["records"][0]["baseline"][0].__setitem__(0,float("nan")),
        lambda w: w["records"][0]["edges"][0].__setitem__(0,-1),
        lambda w: w["records"][0]["corrected"][0].__setitem__(0,99.),
    )
    for edit in edits:
        mutant=dict(witness, records=list(witness["records"]))
        mutant["records"][0]=copy.deepcopy(mutant["records"][0])
        edit(mutant)
        try:
            admit_vertices(mutant, packet)
        except (ValueError,TypeError,KeyError):
            continue
        raise RuntimeError("VERTEX_MUTANT_ACCEPTED")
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
    if args.factorial:
        witness_raw=(args.artifact/"factorial_vertex_witness.json").read_bytes()
        witness=json.loads(witness_raw)
        result.update(admit_vertices(witness,packet), vertex_witness_sha256=digest(witness_raw),
                      vertex_controls_passed=vertex_controls(witness,packet),
                      speed_and_strain="RECONSTRUCTED_FROM_EXPORTED_VERTICES")
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
