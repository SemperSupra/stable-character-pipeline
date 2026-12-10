"""Compose exact signed-gap enclosures on a closed normalized time domain."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
import json
from pathlib import Path


DOMAIN = (Q(0), Q(1))
SOURCE = "declared-witness"


@dataclass(frozen=True)
class Evidence:
    source: str
    left: Q
    right: Q
    lower: Q
    upper: Q


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def partition(records):
    """Emit every closed boundary point and open span with constant evidence coverage."""
    cuts = sorted({*DOMAIN, *(end for r in records for end in (r.left, r.right))})
    for left, right in zip(cuts, cuts[1:]):
        yield left, left, left
        yield left, right, (left + right) / 2
    yield cuts[-1], cuts[-1], cuts[-1]


def decide(records, source=SOURCE):
    records = tuple(records)
    require(all(isinstance(value, Q) for r in records
                for value in (r.left, r.right, r.lower, r.upper)),
            "time and gap enclosures require fractions")
    require(all(DOMAIN[0] <= r.left <= r.right <= DOMAIN[1] and r.lower <= r.upper
                for r in records), "invalid closed time or gap enclosure")
    matching = tuple(r for r in records if r.source == source)
    atoms = []
    for left, right, probe in partition(matching):
        active = [r for r in matching if r.left <= probe <= r.right]
        lower = max((r.lower for r in active), default=None)
        upper = min((r.upper for r in active), default=None)
        atoms.append((left, right, lower, upper))

    unknown = [(str(left), str(right)) for left, right, low, high in atoms
               if low is None or high is None]
    inconsistent = any(low > high for _, _, low, high in atoms if low is not None)
    contact = [(str(left), str(right)) for left, right, low, high in atoms
               if low == high == 0]
    overlap = [(str(left), str(right)) for left, right, low, high in atoms
               if high is not None and low <= high < 0]

    if inconsistent:
        status = "UNKNOWN"
    elif overlap:
        status = "OVERLAP"
    elif not unknown and all(low > 0 for _, _, low, _ in atoms):
        status = "CLEAR"
    elif not unknown and contact and all(low >= 0 for _, _, low, _ in atoms):
        status = "TOUCH"
    else:
        status = "UNKNOWN"
    return {"status": status, "uncovered_atoms": unknown, "inconsistent": inconsistent,
            "exact_touch_atoms": [] if inconsistent else contact,
            "proved_overlap_atoms": [] if inconsistent else overlap}


def polynomial_value(coefficients, time):
    constant, linear, quadratic = coefficients
    return (quadratic * time + linear) * time + constant


def critical_time(coefficients):
    _, linear, quadratic = coefficients
    return -linear / (2 * quadratic) if quadratic else None


def enclosure(coefficients, left, right):
    center = critical_time(coefficients)
    times = (left, center, right) if center is not None and left < center < right else (left, right)
    heights = [polynomial_value(coefficients, time) for time in times]
    return Evidence(SOURCE, left, right, min(heights), max(heights))


def minimum_oracle(coefficients):
    """Independent quadratic minimum from the completed square and derivative direction."""
    constant, linear, quadratic = coefficients
    if quadratic > 0 and -2 * quadratic < linear < 0:
        minimum = constant - linear * linear / (4 * quadratic)
    else:
        minimum = min(constant, constant + linear + quadratic)
    return "OVERLAP" if minimum < 0 else "TOUCH" if minimum == 0 else "CLEAR"


def clipped_records(coefficients, boundaries):
    critical = critical_time(coefficients)
    times = sorted(boundaries)
    if critical is not None and DOMAIN[0] < critical < DOMAIN[1]:
        times = sorted({*times, critical})
    spans = [enclosure(coefficients, left, right) for left, right in zip(times, times[1:])]
    points = [enclosure(coefficients, time, time) for time in times]
    return spans + points


def run():
    polynomials = (
        (1, 0, 0), (-1, 0, 0), (0, 0, 0), (0, 1, 0), (0, -1, 0),
        (1, -1, 0), (-1, 1, 0), (Q(1, 4), -1, 1), (-Q(1, 4), 1, -1),
        (Q(3, 16), -1, 1), (-Q(3, 16), 1, -1), (Q(1, 8), -1, 1),
        (Q(1, 4) + Q(1, 2**30), -1, 1), (Q(1, 4) - Q(1, 2**30), -1, 1),
        (Q(1, 9), -Q(2, 3), 1), (Q(1, 9) - Q(1, 2**30), -Q(2, 3), 1),
    )
    partitions = (
        DOMAIN, (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)),
        (Q(0), Q(1, 3), Q(2, 3), Q(1)), (Q(0), Q(1, 2**22), Q(1)),
    )
    totals = dict(CLEAR=0, TOUCH=0, OVERLAP=0)
    endpoint_false_clear = []
    for coefficients in map(lambda items: tuple(map(Q, items)), polynomials):
        expected = minimum_oracle(coefficients)
        for boundaries in partitions:
            records = clipped_records(coefficients, boundaries)
            result = decide(records)
            require(result["status"] == expected, f"minimum oracle mismatch {coefficients}")
            require(decide([*reversed(records), records[0]]) == result, "order or duplicate drift")
            totals[expected] += 1
        if expected != "CLEAR" and all(polynomial_value(coefficients, t) > 0 for t in DOMAIN):
            endpoint_false_clear.append([str(c) for c in coefficients])

    epsilon = Q(1, 2**24)
    seam = Q(1, 2)
    left = Evidence(SOURCE, Q(0), seam, Q(1), Q(2))
    right = Evidence(SOURCE, seam + epsilon, Q(1), Q(1), Q(2))
    closed_right = Evidence(SOURCE, seam, Q(1), Q(1), Q(2))
    other_source = Evidence("unbound source", seam, seam + epsilon, Q(1), Q(2))
    exact_touch = Evidence(SOURCE, seam, seam, Q(0), Q(0))
    exact_overlap = Evidence(SOURCE, seam, seam, Q(-1), Q(-1))
    uncertain = Evidence(SOURCE, Q(0), Q(1), -epsilon, epsilon)
    cases = (
        ("closed_adjacent_clear", (left, closed_right), "CLEAR"),
        ("subgrid_hole", (left, right), "UNKNOWN"),
        ("foreign_source_cannot_cover_hole", (left, right, other_source), "UNKNOWN"),
        ("partial_touch_only", (exact_touch,), "UNKNOWN"),
        ("partial_overlap_witness", (exact_overlap,), "OVERLAP"),
        ("negative_bound_uncertainty_at_touch", (uncertain, exact_touch), "UNKNOWN"),
        ("contradictory_shared_endpoint", (left, closed_right, exact_overlap), "UNKNOWN"),
        ("contradictory_open_overlap", (left, Evidence(SOURCE, seam / 2, Q(1), Q(3), Q(4))), "UNKNOWN"),
    )
    controls = {}
    for name, records, expected in cases:
        row = decide(records)
        require(row["status"] == expected, f"coverage control mismatch {name}")
        controls[name] = row
    require(controls["partial_touch_only"]["exact_touch_atoms"] == [("1/2", "1/2")],
            "lost exact touch observation")
    require(controls["contradictory_shared_endpoint"]["inconsistent"], "lost boundary contradiction")
    require(controls["subgrid_hole"]["uncovered_atoms"] == [("1/2", str(seam + epsilon))],
            "lost exact uncovered interval")
    near_seam = seam + Q(1, 2**53)
    adjacent_binary_grid = Evidence(SOURCE, near_seam, Q(1), Q(1), Q(2))
    exact_grid = decide((left, adjacent_binary_grid))
    require(exact_grid["status"] == "UNKNOWN", "lost the exact adjacent-float gap")
    controls["adjacent_binary_grid_hole"] = exact_grid
    try:
        decide((left, Evidence(SOURCE, float(near_seam), Q(1), Q(1), Q(2))))
    except ValueError as exc:
        require(str(exc) == "time and gap enclosures require fractions", "unexpected input rejection")
    else:
        raise ValueError("binary64 input bypassed exact arithmetic requirement")
    require(len(endpoint_false_clear) == 6, "endpoint shortcut was not falsified")
    return {"fixture_status_counts": totals, "coverage_controls": controls,
            "endpoint_shortcut_false_clear_polynomials": endpoint_false_clear,
            "scope": "exact scalar witness evidence on a declared normalized interval"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-endpoints-only", action="store_true")
    args = parser.parse_args()
    args.out.write_bytes((json.dumps(run(), indent=2, sort_keys=True) + "\n").encode())
    if args.qualify_endpoints_only:
        raise SystemExit("positive endpoint shortcut rejected by exact interior gap controls")


if __name__ == "__main__":
    main()
