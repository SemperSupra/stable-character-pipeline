"""Run the pinned original fixtures and deterministic uncertainty controls."""
from collections import Counter
from contextlib import redirect_stdout
from fractions import Fraction as Q
import hashlib
from io import StringIO
from itertools import product
import json
from pathlib import Path
from random import Random
from unittest.mock import patch

import contact
from uncertainty import classify_bounded


PINNED_SOURCE_SHA256 = "72542084af17c209cd0c390fadf603293eb96385d6e4481b2fff8d41123a3e58"
ZERO_COORD = ((Q(0), Q(0)), (Q(0), Q(0)))
ZERO_RAD = (Q(0), Q(0))


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def original_fixtures():
    pinned_classify = contact.classify
    captured = []

    def capture(v, w, r, s, depth=12, budget=4096):
        arguments = (v, w, r, s)
        limits = dict(depth=depth, budget=budget)
        result = pinned_classify(*arguments, **limits)
        captured.append((arguments, limits, result))
        return result

    output = StringIO()
    with patch.object(contact, "classify", capture), redirect_stdout(output):
        contact.main()
    rows = json.loads(output.getvalue())["rows"]
    need(len(captured) == len(rows) == 31, "pinned fixture census")
    return zip(rows, captured, strict=True)


def determinant(a, b):
    return a[0] * b[1] - a[1] * b[0]


def squared_distance(points):
    """Independent fixed-time exact oracle using barycentrics and projections."""
    if len(points) == 3:
        a, b, c = points
        ab = (b[0] - a[0], b[1] - a[1])
        ac = (c[0] - a[0], c[1] - a[1])
        area = determinant(ab, ac)
        if area:
            origin = (-a[0], -a[1])
            beta = determinant(origin, ac) / area
            gamma = determinant(ab, origin) / area
            if min(beta, gamma) >= 0 and beta + gamma <= 1:
                return Q(0)
    distance = min(x * x + y * y for x, y in points)
    for i, (x, y) in enumerate(points):
        b = points[(i + 1) % len(points)]
        dx, dy = b[0] - x, b[1] - y
        length_squared = dx * dx + dy * dy
        along = -x * dx - y * dy
        if 0 < along < length_squared:
            distance = min(distance, (x * dy - y * dx) ** 2 / length_squared)
    return distance


def interpolate(a, b, t):
    return (1 - t) * a + t * b


def gap_at(arguments, t):
    v, w, r, s = arguments
    points = [
        tuple(interpolate(x, y, t) for x, y in zip(a, b))
        for a, b in zip(v, w)
    ]
    return squared_distance(points) - interpolate(r, s, t) ** 2


def measurements(arguments, coordinate_error, radius_error, result):
    v, w, r, s = arguments
    rng = Random(65017)
    grid = (Q(-1), Q(-1, 2), Q(0), Q(1, 2), Q(1))
    perturbations = [(Q(0), Q(0))]
    perturbations += list(product((Q(-1), Q(1)), repeat=2))
    perturbations += [(None, None)] * 12
    times = {Q(i, 8) for i in range(9)}
    witness = None
    if result["status"] == "penetration":
        witness = Q(result["inner"]["witness_t"])
        times.add(witness)
    comparisons = 0
    sample_results = Counter()
    for coordinate_sign, radius_sign in perturbations:
        moved = []
        moved_radii = []
        for points, radius, errors, error in zip((v, w), (r, s), coordinate_error, radius_error):
            moved.append([
                tuple(value + bound * (rng.choice(grid) if coordinate_sign is None else coordinate_sign)
                      for value, bound in zip(point, errors))
                for point in points
            ])
            moved_radii.append(radius + error * (rng.choice(grid) if radius_sign is None else radius_sign))
        perturbed = (*moved, *moved_radii)
        gaps = {t: gap_at(perturbed, t) for t in sorted(times)}
        comparisons += len(gaps)
        smallest_gap = min(gaps.values())
        sample_results["penetration" if smallest_gap < 0 else "tangent" if smallest_gap == 0 else "positive"] += 1
        if result["status"] == "clear":
            need(smallest_gap > 0, "a perturbation contradicts robust clearance")
        if witness is not None:
            need(gaps[witness] < 0, "a perturbation contradicts the shared penetration witness")
    return {"perturbations": len(perturbations), "comparisons": comparisons, "sample_outcomes": sample_results}


def main():
    source = Path(contact.__file__).read_bytes()
    need(hashlib.sha256(source).hexdigest() == PINNED_SOURCE_SHA256, "pinned source hash")
    rows = []

    def record(label, arguments, errors, expected, group, limits=None):
        limits = {} if limits is None else limits
        result = classify_bounded(*arguments, *errors, **limits)
        need(result["status"] == expected, f"{label} expected {expected}, observed {result}")
        observations = measurements(arguments, *errors, result)
        rows.append(dict(label=label, group=group, expected=expected, observations=observations, **result))
        return result

    eps = Q(1, 10**12)
    small_errors = (((eps, eps), (eps, eps)), (eps, eps))
    for index, (row, captured) in enumerate(original_fixtures(), 1):
        arguments, limits, pinned_result = captured
        label = f"{index:02d}_{row['label']}"
        exact = record(label, arguments, (ZERO_COORD, ZERO_RAD), row["expected"], "original_zero", limits)
        need(exact["nominal"] == exact["outer"] == exact["inner"] == pinned_result, "zero-bound parity")
        expected = "unknown" if row["label"] == "degenerate_near_tangent" else row["expected"]
        record(label, arguments, small_errors, expected, "original_small", limits)

    r = Q(1, 10)
    e = Q(1, 100)
    micro = Q(1, 10**18)
    edge_errors = (((e, Q(0)), (e, Q(0))), (e, e))

    def vertical(x):
        return [(x, -Q(1, 20)), (x, Q(1, 20))]

    def vertical_control(label, x, expected, errors=edge_errors):
        edge = vertical(x)
        return record(label, (edge, edge, r, r), errors, expected, "new_control")

    for label, x, expected in (
        ("expanded_boundary_exact", r + 2 * e, "unknown"),
        ("expanded_boundary_outside", r + 2 * e + micro, "clear"),
        ("expanded_boundary_inside", r + 2 * e - micro, "unknown"),
        ("eroded_boundary_exact", r - 2 * e, "unknown"),
        ("eroded_boundary_inside", r - 2 * e - micro, "penetration"),
        ("eroded_boundary_outside", r - 2 * e + micro, "unknown"),
    ):
        result = vertical_control(label, x, expected)
        if label == "expanded_boundary_exact":
            need(result["outer"]["status"] == "unknown", label)
        if label == "eroded_boundary_exact":
            need(result["inner"]["status"] == "unknown", label)

    mixed_influences = {
        "both": edge_errors,
        "coordinate_only": (edge_errors[0], ZERO_RAD),
        "radius_only": (ZERO_COORD, edge_errors[1]),
    }
    for label, errors in mixed_influences.items():
        vertical_control(f"nominal_tangent_{label}", r, "unknown", errors)
        edge_e = errors[0][0][0]
        radius_e = errors[1][0]
        for sign, expected in ((-1, "penetration"), (1, "clear")):
            moved_edge = vertical(r + sign * edge_e)
            moved_radius = r - sign * radius_e
            need(
                contact.classify(moved_edge, moved_edge, moved_radius, moved_radius)["status"] == expected
                and sign * gap_at((moved_edge, moved_edge, moved_radius, moved_radius), Q(1, 2)) > 0,
                f"{label} exact stationary perturbation should be {expected}",
            )

    uneven = (((Q(1, 50), Q(1, 100)), (Q(1, 100), Q(1, 200))), (Q(1, 200), Q(1, 100)))
    record(
        "asymmetric_endpoint_errors_edge",
        (vertical(Q(7, 25)), vertical(Q(23, 100)), r, Q(3, 25)),
        uneven, "clear", "new_control",
    )
    start = vertical(-Q(1, 5)) + [(-Q(1, 4), Q(0))]
    end = [(Q(1, 5), -Q(1, 25)), (Q(1, 5), Q(3, 50)), (Q(21, 100), Q(1, 50))]
    record(
        "asymmetric_endpoint_errors_deforming_triangle",
        (start, end, r, Q(3, 25)), uneven, "penetration", "new_control",
    )

    transient_errors = (((Q(1, 2000), Q(1, 2000)),) * 2, (Q(1, 2000),) * 2)
    result = record(
        "subdivision_witness_between_sample_times",
        (vertical(-Q(5, 16)), vertical(Q(11, 16)), Q(1, 100), Q(1, 100)),
        transient_errors, "penetration", "new_control",
    )
    need(Q(result["inner"]["witness_t"]) == Q(5, 16), "interior subdivision witness")

    diagonal = [(Q(4, 5), Q(79, 100)), (Q(4, 5), Q(4, 5))]
    enlarged = (((Q(1, 50), Q(1, 50)),) * 2, (Q(1, 50),) * 2)
    result = record(
        "expanded_radius_above_normalized_domain",
        (diagonal, diagonal, Q(19, 20), Q(19, 20)),
        enlarged, "clear", "new_control",
    )
    need(Q(result["scale"]) == Q(101, 100), "exact common scale for large expanded radius")

    point = [(Q(0), Q(0))] * 2
    conservative = (((Q(3, 100), Q(3, 100)),) * 2, ZERO_RAD)
    result = record(
        "erosion_nonpositive",
        (point, point, Q(1, 20), Q(3, 50)),
        conservative, "unknown", "new_control",
    )
    need(result["inner"]["reason"] == "nonpositive_eroded_endpoint", "erosion must not clamp")

    v = [(Q(3, 25), -r), (Q(3, 25), r)]
    w = [(Q(3, 25), Q(1, 5)), (Q(3, 25), Q(2, 5))]
    result = record(
        "visit_budget_exhaustion", (v, w, r, r), small_errors, "unknown", "new_control",
        {"budget": 1},
    )
    need(result["outer"]["reason"] == "budget" and result["inner"]["reason"] == "budget", "budget reason")

    edge = vertical(r)
    valid = (edge, edge, r, r)
    invalid = (
        ("negative_coordinate_error", valid, (((-e, Q(0)), (e, e)), ZERO_RAD), {}),
        ("float_coordinate_error", valid, (((0.0, e), (e, e)), ZERO_RAD), {}),
        ("nan_radius_error", valid, (ZERO_COORD, (Q(0), float("nan"))), {}),
        ("negative_radius_error", valid, (ZERO_COORD, (Q(-1), Q(0))), {}),
        ("nonpositive_radius_interval", valid, (ZERO_COORD, (r, Q(0))), {}),
        ("malformed_endpoint_error", valid, (((e,), (e, e)), ZERO_RAD), {}),
        ("missing_radius_endpoint", valid, (ZERO_COORD, (e,)), {}),
        ("float_nominal_coordinate", ([(0.0, Q(0)), edge[1]], edge, r, r), (ZERO_COORD, ZERO_RAD), {}),
        ("zero_nominal_radius", (edge, edge, Q(0), r), (ZERO_COORD, ZERO_RAD), {}),
        ("invalid_visit_budget", valid, (ZERO_COORD, ZERO_RAD), {"budget": 0}),
    )
    rejected = []
    for label, arguments, errors, limits in invalid:
        try:
            classify_bounded(*arguments, *errors, **limits)
        except ValueError as exc:
            rejected.append({"label": label, "message": str(exc)})
        else:
            raise RuntimeError(f"unrejected input {label}")

    counts = {
        group: Counter(row["status"] for row in rows if row["group"] == group)
        for group in ("original_zero", "original_small", "new_control")
    }
    need(counts["original_zero"] == {"clear": 14, "penetration": 14, "unknown": 3}, "baseline census")
    need(counts["original_small"] == {"clear": 12, "penetration": 12, "unknown": 7}, "uncertainty census")
    need(counts["new_control"] == {"clear": 3, "penetration": 3, "unknown": 9}, "new control census")
    withheld = [
        row["label"] for row in rows
        if row["status"] == "unknown" and row["nominal"]["status"] != "unknown"
    ]
    print(json.dumps({
        "counts": counts,
        "pinned_source_sha256": PINNED_SOURCE_SHA256,
        "invalid_rejected": rejected,
        "perturbations": sum(row["observations"]["perturbations"] for row in rows),
        "exact_fixed_time_comparisons": sum(row["observations"]["comparisons"] for row in rows),
        "fixed_time_contradictions": 0,
        "explicit_opposing_perturbations": 2 * len(mixed_influences),
        "nominal_decisions_withheld": withheld,
        "rows": rows,
    }, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
