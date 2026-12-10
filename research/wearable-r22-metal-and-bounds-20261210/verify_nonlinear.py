"""Audit R22 raw coordinates independently of its fixture-generation functions."""
from collections import Counter
import csv
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def quadratic(start, middle, finish):
    second = 2 * (start + finish - 2 * middle)
    return start, finish - start - second, second


def value(poly, t):
    a, b, c = poly
    return a + t * (b + t * c)


def extent(poly, lo, hi):
    samples = [value(poly, lo), value(poly, hi)]
    _, b, c = poly
    if c and lo <= -b / (2 * c) <= hi:
        samples.append(value(poly, -b / (2 * c)))
    return min(samples), max(samples)


def verify(label):
    summary = json.loads(Path(f"{label}-summary.json").read_bytes())
    request_path = Path(f"{label}-requests.txt")
    result_path = Path(f"{label}-results.tsv")
    for path, key in ((request_path, "input_sha256"), (result_path, "output_sha256")):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == summary[key], f"{key} mismatch")
    rows = {}
    with request_path.open() as requests, result_path.open() as results:
        for input_text, answer in zip(requests, csv.reader(results, delimiter=chr(9)), strict=True):
            ident, kind, margin, tol, limit, *coords = input_text.split()
            require(answer[:2] == [ident, kind] and len(coords) == 24, "raw receipt pairing")
            points = [tuple(Q.from_float(float(v)) for v in coords[i:i + 3]) for i in range(0, 24, 3)]
            require(all(Q(repr(float(Q(v)))) == Q(v) for v in coords), "input decimals changed in binary readback")
            rows[ident] = (points, Q.from_float(float(margin)), answer)

    audit = Counter()
    for treatment in summary["treatments"]:
        if treatment["mode"] == "withheld":
            require(treatment["count"] == 0 and treatment["status"] == "unknown", "withheld treatment")
            audit["no_oracle_calls"] += 1
            continue
        fixture = treatment["fixture"]
        kind = treatment["kind"]
        left = rows[f"{kind}:{fixture}:sum:2:0"][0]
        right = rows[f"{kind}:{fixture}:sum:2:1"][0]
        trajectories = [tuple(quadratic(a, b, c) for a, b, c in zip(left[i], left[i + 4], right[i + 4]))
                        for i in range(4)]
        split = 1 if kind == "vf" else 2
        # The signed biases cancel for these two fixtures. All others place
        # A downward by 1/64 and B upward by 3/64 in the exact reference.
        relative_bias = Q(0) if fixture in ("common_mode_clears_after_split", "clear_with_cancelled_position_bias") else -Q(1, 16)
        gap = [a - b for a, b in zip(trajectories[0][2], trajectories[split][2])]
        gap[0] += relative_bias
        for section in treatment["sections"]:
            lo, hi = map(Q, section["interval"])
            points, margin, answer = rows[section["name"]]
            for i, t in enumerate((lo, hi)):
                require([tuple(value(p, t) for p in vertex) for vertex in trajectories] == points[4 * i:4 * i + 4],
                        "reconstructed quadratic does not match endpoints")
            curvature = (
                max(abs(c) for vertex in trajectories[:split] for _, _, c in vertex),
                max(abs(c) for vertex in trajectories[split:] for _, _, c in vertex),
            )
            e_motion = tuple(c * (hi - lo)**2 / 4 for c in curvature)
            require(e_motion == tuple(map(Q, section["motion_error"])), "secant residual bound")
            radius = tuple(x + y for x, y in zip(map(Q, section["position_error"]), e_motion))
            separation = Q(section["physical_margin"])
            gap_low, gap_high = extent(gap, lo, hi)
            min_distance = Q(0) if gap_low <= 0 <= gap_high else min(abs(gap_low), abs(gap_high))
            require(Q(section["analytic"]["minimum_distance"]) == min_distance, "reference distance")
            if treatment["mode"] == "sum":
                require(margin == separation + sum(radius), "minimum-separation composition")
                a = points[:split] + points[4:4 + split]
                b = points[split:4] + points[4 + split:]
                expected_candidate = True
                for axis in range(3):
                    a0, a1 = min(p[axis] for p in a), max(p[axis] for p in a)
                    b0, b1 = min(p[axis] for p in b), max(p[axis] for p in b)
                    expected_candidate &= max(a0 - b1, b0 - a1) <= margin
                require(expected_candidate == (answer[2] == "1"), "independent swept AABB")
                if min_distance <= separation:
                    require(expected_candidate and section["accepted_clear"] is False,
                            "discarded exact reference contact")
                    audit["composed_contact_rows_retained"] += 1
                audit["composed_bounds_recomputed"] += 1
            audit["section_rows_recomputed"] += 1
    require(len(rows) == audit["section_rows_recomputed"], "section count")
    print(json.dumps(audit, sort_keys=True))


if __name__ == "__main__":
    verify(sys.argv[1])
