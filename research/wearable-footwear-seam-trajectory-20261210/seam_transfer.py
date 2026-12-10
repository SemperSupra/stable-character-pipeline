"""Exact projected coverage and source-edge handoff for a translating sole chart."""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as Q
import json
from pathlib import Path

from layer_support import Face, edges, line_at, orient


CHECKPOINT = "89e230a6cc8c33a434cb166ef1212a0bcc379544"
DRIFT = (Q(1, 7), Q(-2, 9), Q(1, 11))


@dataclass(frozen=True)
class Case:
    name: str
    left: Face
    right: Face
    start: tuple
    end: tuple
    expected: str


def point(*values):
    return tuple(map(Q, values))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def chart(name, ids, points):
    return Face(name, ids, points, Q(0))


def clip_time(face, start, end):
    orientation = orient(*face.xy)
    if not orientation:
        raise ValueError("degenerate projected face")
    winding = 1 if orientation > 0 else -1
    lower, upper = Q(0), Q(1)
    for a, b in edges(face.xy):
        initial, final = (winding * orient(a, b, p) for p in (start, end))
        if initial < 0 and final < 0:
            return None
        if initial < 0:
            lower = max(lower, initial / (initial - final))
        if final < 0:
            upper = min(upper, initial / (initial - final))
    return (lower, upper) if lower <= upper else None


def gram_weights(face, p):
    def difference(u, v):
        return tuple(a - b for a, b in zip(u, v, strict=True))

    def dot(u, v):
        return sum(a * b for a, b in zip(u, v, strict=True))

    a, b, c = face.xy
    u, v, rhs = difference(b, a), difference(c, a), difference(p, a)
    uu, uv, vv, ur, vr = dot(u, u), dot(u, v), dot(v, v), dot(u, rhs), dot(v, rhs)
    denominator = uu * vv - uv * uv
    require(denominator > 0, "oracle requires a nondegenerate projected chart")
    beta, gamma = (vv * ur - uv * vr) / denominator, (uu * vr - uv * ur) / denominator
    return 1 - beta - gamma, beta, gamma


def oracle_window(face, start, end):
    # Compute roots from an independent Gram solve, then test points and open spans.
    knots = {Q(0), Q(1)}
    for initial, final in zip(gram_weights(face, start), gram_weights(face, end), strict=True):
        if initial != final:
            root = initial / (initial - final)
            if 0 < root < 1:
                knots.add(root)
    knots = sorted(knots)
    def support(t):
        return min(gram_weights(face, line_at(start, end, t))) >= 0

    intervals = [(t, t) for t in knots if support(t)]
    for a, b in zip(knots, knots[1:]):
        if support((a + b) / 2):
            require(support(a) and support(b), "a closed triangle lost a boundary")
            intervals.append((a, b))
    if not intervals:
        return None, knots
    return (min(a for a, _ in intervals), max(b for _, b in intervals)), knots


def oriented_weights(face, p):
    a, b, c = face.xy
    total = orient(a, b, c)
    return orient(b, c, p) / total, orient(c, a, p) / total, orient(a, b, p) / total


def weighted_point(face, weights, t):
    return tuple(
        sum(weight * p[axis] for weight, p in zip(weights, face.points, strict=True))
        + t * DRIFT[axis] for axis in range(3)
    )


def transfer(case):
    face_pair = (case.left, case.right)
    windows = {}
    checks = 0
    knots = set()
    for face in face_pair:
        clipped = clip_time(face, case.start, case.end)
        oracle, face_knots = oracle_window(face, case.start, case.end)
        require(clipped == oracle, f"{case.name}: independent window mismatch for {face.name}")
        windows[face.name] = clipped
        knots.update(face_knots)
        checks += 2 * len(face_knots) - 1

    ordered = sorted((*window, name) for name, window in windows.items() if window is not None)
    complete = bool(ordered) and ordered[0][0] == 0 and max(row[1] for row in ordered) == 1
    if len(ordered) == 2:
        complete = complete and ordered[0][1] >= ordered[1][0]

    split = sorted(knots)
    sample_times = split + [(a + b) / 2 for a, b in zip(split, split[1:])]
    # Independently check the union at all sign changes and in each open stratum.
    coverage = [
        any(min(gram_weights(f, line_at(case.start, case.end, t))) >= 0 for f in face_pair)
        for t in sample_times
    ]
    require(complete == all(coverage), f"{case.name}: independent coverage mismatch")
    checks += len(sample_times)
    if not complete:
        return "UNKNOWN_COVERAGE", windows, None, checks
    if len(ordered) == 1:
        return "SINGLE_FACE", windows, None, checks

    early_lo, early_hi, early_name = ordered[0]
    late_lo, late_hi, late_name = ordered[1]
    if early_hi > late_lo and early_lo < early_hi and late_lo < late_hi:
        return "UNKNOWN_OVERLAP", windows, None, checks
    if early_lo == early_hi or late_lo == late_hi:
        return "UNKNOWN_NO_TWO_SIDED_HANDOFF", windows, None, checks

    t = early_hi
    require(t == late_lo, f"{case.name}: expected a single meeting time")
    p = line_at(case.start, case.end, t)
    faces = {face.name: face for face in face_pair}
    ordered_faces = (faces[early_name], faces[late_name])
    weights = tuple(oriented_weights(face, p) for face in ordered_faces)
    for face, face_weights in zip(ordered_faces, weights, strict=True):
        require(face_weights == gram_weights(face, p), f"{case.name}: seam weight mismatch")
        require(min(face_weights) >= 0, f"{case.name}: event lies outside chart")

    weighted_ids = tuple({v: w for v, w in zip(f.ids, ws, strict=True) if w > 0}
                         for f, ws in zip(ordered_faces, weights, strict=True))
    world = tuple(weighted_point(f, ws, t) for f, ws in zip(ordered_faces, weights, strict=True))
    edge_points = tuple({v: q for v, q in zip(f.ids, f.points, strict=True) if v in wi}
                        for f, wi in zip(ordered_faces, weighted_ids, strict=True))
    event = {"time": t, "from": early_name, "to": late_name, "weights": weighted_ids,
             "world_mm": world, "position_only_joins": world[0] == world[1]}
    if any(len(wi) != 2 for wi in weighted_ids):
        return "UNKNOWN_EDGE_ENDPOINT", windows, event, checks + 2
    if weighted_ids[0].keys() != weighted_ids[1].keys():
        return "UNKNOWN_SOURCE_EDGE", windows, event, checks + 2
    if edge_points[0] != edge_points[1]:
        return "UNKNOWN_EDGE_GEOMETRY", windows, event, checks + 2
    require(weighted_ids[0] == weighted_ids[1], f"{case.name}: shared endpoint weights differ")
    require(world[0] == world[1], f"{case.name}: lifted positions differ on identical edge")
    return "HANDOFF", windows, event, checks + 2


def fixtures():
    low, high, heel, toe = point(0, 0, 0), point(0, 2, 2), point(-2, 1, -2), point(2, 1, 5)
    left = chart("A", ("sole:201", "sole:202", "sole:203"), (low, high, heel))
    right = chart("B", ("sole:202", "sole:201", "sole:204"), (high, low, toe))
    start, end = point(Q(-1, 2), 1), point(1, 1)
    base = Case("genuine_folded_indexed_seam", left, right, start, end, "HANDOFF")

    def shift(face, axis, distance):
        return replace(face, points=tuple(tuple(value + (distance if i == axis else 0)
                                                 for i, value in enumerate(p)) for p in face.points))

    renamed = replace(right, ids=("copy:202", "copy:201", "copy:204"))
    swapped = replace(right, ids=("sole:201", "sole:202", "sole:204"))
    torn = replace(right, points=(point(0, 2, 3), point(0, 0, -1), toe))
    reverse_right = replace(right, ids=right.ids[::-1], points=right.points[::-1])
    flat_low_left = replace(left, points=(low, high, point(-2, 0, -2)))
    flat_low_right = replace(right, points=(high, low, point(2, 0, 5)))

    return (
        base,
        replace(base, name="reverse_probe_and_winding", right=reverse_right, start=end, end=start),
        replace(base, name="unequal_edge_weights", start=point(Q(-1, 2), Q(1, 4)),
                end=point(1, 1)),
        replace(base, name="coincident_distinct_ids", right=renamed, expected="UNKNOWN_SOURCE_EDGE"),
        replace(base, name="coincident_swapped_ids", right=swapped, expected="UNKNOWN_EDGE_GEOMETRY"),
        replace(base, name="coincident_midpoint_with_torn_edge", right=torn,
                expected="UNKNOWN_EDGE_GEOMETRY"),
        replace(base, name="projected_join_with_vertical_step", right=shift(right, 2, Q(1, 4)),
                expected="UNKNOWN_EDGE_GEOMETRY"),
        replace(base, name="disconnected_projected_support", right=shift(right, 0, Q(1, 4)),
                expected="UNKNOWN_COVERAGE"),
        replace(base, name="overlapping_projection", right=shift(right, 0, Q(-1, 4)),
                expected="UNKNOWN_OVERLAP"),
        replace(base, name="along_shared_seam", start=point(0, Q(1, 4)), end=point(0, Q(7, 4)),
                expected="UNKNOWN_OVERLAP"),
        replace(base, name="start_on_seam", start=point(0, 1), expected="UNKNOWN_NO_TWO_SIDED_HANDOFF"),
        replace(base, name="vertex_only_bridge", left=flat_low_left, right=flat_low_right,
                start=point(Q(-1, 2), 0), end=point(1, 0), expected="UNKNOWN_EDGE_ENDPOINT"),
        replace(base, name="within_one_face", end=point(Q(-1, 4), 1), expected="SINGLE_FACE"),
    )


def report():
    rows = []
    for case in fixtures():
        result, windows, event, checks = transfer(case)
        require(result == case.expected, f"{case.name}: got {result}, expected {case.expected}")
        rows.append({"case": case.name, "result": result, "closed_windows": windows, "event": event,
                     "complete_projected_coverage": result != "UNKNOWN_COVERAGE",
                     "independent_evaluations": checks})
    counts = Counter(row["result"] for row in rows)
    first_false = next(row["case"] for row in rows if row["event"]
                       and row["event"]["position_only_joins"] and row["result"] != "HANDOFF")
    require(first_false == "coincident_distinct_ids", "position-only negative control changed")
    return {"checkpoint": CHECKPOINT, "units": "mm with normalized time in [0,1]",
            "scope": "exact public affine probe over two triangles with common translation",
            "results": rows, "counts": dict(counts), "first_position_only_false_handoff": first_false,
            "independent_evaluations": sum(row["independent_evaluations"] for row in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-position-only", action="store_true")
    args = parser.parse_args()
    evidence = report()
    args.out.write_bytes((json.dumps(evidence, indent=2, sort_keys=True, default=str) + "\n").encode())
    if args.qualify_position_only:
        print("rejected position-only handoff: " + evidence["first_position_only_false_handoff"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
