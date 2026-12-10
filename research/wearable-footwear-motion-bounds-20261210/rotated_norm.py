"""Check the effect of rigid frame changes on CCD minimum-separation semantics."""

import argparse
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import subprocess


PROBE_SHA = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
MARGIN = Q(1, 512)
HALF_EXTENT = Q(1, 16)
ROTATIONS = {"original": (Q(1), Q(0)), "axis_permutation": (Q(0), Q(1)),
             "oblique": (Q(3, 5), Q(4, 5))}
DISTANCES = {"touch": Q(0), "near": MARGIN * Q(3, 4),
             "diagonal": MARGIN * Q(6, 5), "far": 2 * MARGIN}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def rotate(point, c, s):
    x, y, z = point
    return c * x - s * y, s * x + c * y, z


def geometry(kind, gap, c, s):
    a = HALF_EXTENT
    if kind == "vf":
        vertices = ((0, 0, 0), (gap, -a, -a), (gap, a, -a), (gap, 0, a))
        coordinatewise = gap / (abs(c) + abs(s))
        target = (coordinatewise if c else Q(0), coordinatewise if s else Q(0), Q(0))
        back = rotate(target, c, -s)
        # The face section at z=0 contains all y in [-a/2,a/2].
        need(back[0] == gap and abs(back[1]) < a / 2, "closest coordinatewise point lost face support")
    else:
        vertices = ((0, 0, -a), (0, 0, a), (gap, 0, -a), (gap, 0, a))
        coordinatewise = gap * max(abs(c), abs(s))
    return [rotate(p, c, s) for p in vertices], coordinatewise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-euclidean", action="store_true")
    args = parser.parse_args()
    need(hashlib.sha256(args.probe.read_bytes()).hexdigest() == PROBE_SHA, "unexpected R20 probe binary")
    requests, cases = [], {}
    max_input_rounding = Q(0)
    for kind, name, orientation, margin in product(("vf", "ee"), DISTANCES, ROTATIONS, (Q(0), MARGIN)):
        gap = DISTANCES[name]
        c, s = ROTATIONS[orientation]
        need(c * c + s * s == 1, "exact rigid rotation")
        points, coordinatewise = geometry(kind, gap, c, s)
        flat = [value for point in points for value in point]
        max_input_rounding = max(max_input_rounding, *(abs(Q(float(v)) - v) for v in flat))
        key = f"{kind}:{name}:{orientation}:{int(bool(margin))}"
        coords = " ".join(repr(float(value)) for value in flat + flat)
        requests.append(f"{key} {kind} {float(margin)!r} 1e-8 10000 {coords}")
        cases[key] = dict(euclidean_distance_m=str(gap), coordinatewise_distance_m=str(coordinatewise),
                          margin_m=str(margin), expected_possible=coordinatewise <= margin,
                          euclidean_within_margin=gap <= margin)


    raw_input = ("\n".join(requests) + "\n").encode("ascii")
    raw_output = subprocess.run([args.probe.resolve()], input=raw_input, stdout=subprocess.PIPE,
                                check=True, timeout=30).stdout
    for key, line in zip(cases, raw_output.decode("ascii").splitlines(), strict=True):
        observed, kind, candidate, padded, possible, toi, achieved, error = line.split("\t")
        need(observed == key and kind == key.split(":")[0], "query/result order")
        need(all(flag in ("0", "1") for flag in (candidate, padded, possible)), "invalid result flag")
        need(math.isfinite(float(achieved)) and float(achieved) > 0 and math.isfinite(float(error)) and float(error) >= 0,
             f"invalid output precision for {key}")
        need((possible == "1" and float(toi) == 0) or (possible == "0" and toi == "inf"),
             f"unexpected time on stationary fixture {key}")
        expected = cases[key]["expected_possible"]
        need((possible == "1") == expected and (not expected or padded == "1"),
             f"unexpected coordinatewise decision for {key}")
        cases[key].update(possible=possible == "1", candidate=candidate == "1", padded=padded == "1",
                          achieved_m=float(achieved), above_target=float(achieved) > 1e-8)

    differences = [key for key, case in cases.items() if case["possible"] != case["euclidean_within_margin"]]
    need(differences == ["vf:diagonal:oblique:1", "ee:diagonal:oblique:1"],
         "rotation control did not isolate the expected convention")
    args.out.mkdir()
    (args.out / "queries.txt").write_bytes(raw_input)
    (args.out / "results.tsv").write_bytes(raw_output)
    report = dict(cases=cases, count=len(cases), euclidean_gate_differences=differences,
                  above_target=sum(case["above_target"] for case in cases.values()),
                  max_binary64_input_rounding_m=str(max_input_rounding),
                  requests_sha256=hashlib.sha256(raw_input).hexdigest(),
                  results_sha256=hashlib.sha256(raw_output).hexdigest())
    (args.out / "norm.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"{len(cases)} exact-prediction controls, {len(differences)} Euclidean-gate differences")
    if args.qualify_euclidean:
        need(not differences, "coordinatewise minimum separation differs from a Euclidean threshold")


if __name__ == "__main__":
    main()
