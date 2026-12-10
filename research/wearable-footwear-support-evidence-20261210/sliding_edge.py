"""Exact sliding-witness support on two source-oriented outsole faces."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

from endpoint_identity import read_pose


CHECKPOINT = "781765a2f5f379e6a6b7dfecf3e48893d8284153"
MODEL_SHA = "e19c81ee94d5e88524bdcdf0ce4ae8d08d5de4ab62b0bdb37a41d76fb239b5ee"
SELECTED = (15, 18)
THICKNESS = Q(1, 128)


@dataclass(frozen=True)
class Face:
    index: int
    ids: tuple
    points: tuple


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path, expected):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == expected, f"source digest mismatch: {path.name}")
    return json.loads(raw)


def cross2(a, b):
    return a[0] * b[1] - a[1] * b[0]


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def interp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b, strict=True))


def orient(a, b, c):
    return cross2(sub(b[:2], a[:2]), sub(c[:2], a[:2]))


def barycentric(point, face):
    a, b, c = face.points
    px = (*point[:2], Q(0))
    den = orient(a, b, c)
    need(den > 0, "source face winding or XY degeneracy")
    return orient(px, b, c) / den, orient(a, px, c) / den, orient(a, b, px) / den


def plane_height(point, face):
    # Independent plane equation, which does not use projected barycentrics.
    a, b, c = face.points
    u, v = sub(b, a), sub(c, a)
    nx = u[1] * v[2] - u[2] * v[1]
    ny = u[2] * v[0] - u[0] * v[2]
    nz = cross2(u, v)
    return a[2] - (nx * (point[0] - a[0]) + ny * (point[1] - a[1])) / nz


def shared_vertices(faces):
    first, second = [dict(zip(face.ids, face.points, strict=True)) for face in faces]
    shared = sorted(first.keys() & second.keys())
    need(len(shared) == 2, "expected one shared source edge")
    need(all(first[key] == second[key] for key in shared), "inconsistent shared-edge coordinate")
    a, b = [first[key] for key in shared]
    opposite = [next(p for key, p in group.items() if key not in shared) for group in (first, second)]
    need(orient(a, b, opposite[0]) * orient(a, b, opposite[1]) < 0, "source faces do not meet on opposite sides")
    return shared, a, b


def load_faces(poses_path, model_path):
    poses, pose_digest = read_pose(poses_path)
    model = load(model_path, MODEL_SHA)
    metadata = poses["objects"]["shoe_l"]
    obj = model["shoe_l"]
    need(Q(obj["weights"][-1]) == 1, "unexpected final stored ToeFlex weight")
    faces = []
    for index in SELECTED:
        vertices = metadata["faces"][index]
        need(metadata["regions"][index] == "plantar", "expected source plantar face")
        points = tuple(tuple(map(Q, obj["posed"][vertex])) for vertex in vertices)
        need(orient(*points) > 0, "source face does not point toward +Z")
        faces.append(Face(index, tuple(metadata["ids"][v] for v in vertices), points))
    return faces, pose_digest


def closed_shell(faces):
    """Close the extracted two-face patch with a synthetic vertical backing."""
    points = {}
    top_edges = defaultdict(list)
    for face in faces:
        points.update(zip(face.ids, face.points, strict=True))
        for a, b in zip(face.ids, face.ids[1:] + face.ids[:1], strict=True):
            top_edges[tuple(sorted((a, b)))].append((a, b))
    keys = sorted(points)
    idx = {key: i for i, key in enumerate(keys)}
    top = [tuple(idx[key] for key in face.ids) for face in faces]
    offset = len(keys)
    shell_points = list(points[key] for key in keys)
    shell_points += [(x, y, z - THICKNESS) for x, y, z in shell_points[:]]
    triangles = top + [tuple(v + offset for v in face[::-1]) for face in top]
    boundary = [uses[0] for uses in top_edges.values() if len(uses) == 1]
    for a_id, b_id in boundary:
        a, b = idx[a_id], idx[b_id]
        triangles.extend(((b, a, a + offset), (b, a + offset, b + offset)))
    incidence = defaultdict(list)
    six_volume = Q(0)
    for face in triangles:
        for a, b in zip(face, face[1:] + face[:1], strict=True):
            incidence[tuple(sorted((a, b)))].append((a, b))
        a, b, c = [shell_points[i] for i in face]
        six_volume += a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * cross2(b, c)
    need(all(len(uses) == 2 and uses[0] == uses[1][::-1] for uses in incidence.values()),
         "shell is not closed with opposite directed edges")
    volume = six_volume / 6
    expected = THICKNESS * sum(orient(*face.points) / 2 for face in faces)
    need(volume == expected and volume > 0 and len(shell_points) - len(incidence) + len(triangles) == 2,
         "closed shell volume or Euler characteristic")
    return dict(vertices=len(shell_points), edges=len(incidence), triangles=len(triangles),
                backing_thickness_m=str(THICKNESS), volume_m3=str(volume), boundary_edges=0)


def clip(face, start, end):
    lo, hi = Q(0), Q(1)
    for left, right in zip(barycentric(start, face), barycentric(end, face), strict=True):
        slope = right - left
        if slope > 0:
            lo = max(lo, -left / slope)
        elif slope < 0:
            hi = min(hi, -left / slope)
        elif left < 0:
            return None
    return (lo, hi) if lo <= hi else None


def independent_support(face, start, end):
    """Recover a convex segment domain from exact boundary intersections."""
    direction = sub(end[:2], start[:2])
    candidates = {Q(0), Q(1)}
    points = face.points
    edges = list(zip(points, points[1:] + points[:1], strict=True))
    for a, b in edges:
        edge = sub(b[:2], a[:2])
        den = cross2(direction, edge)
        if den:
            delta = sub(a[:2], start[:2])
            t, u = cross2(delta, edge) / den, cross2(delta, direction) / den
            if 0 <= t <= 1 and 0 <= u <= 1:
                candidates.add(t)
    inside = [t for t in candidates if all(orient(a, b, interp(start, end, t)) >= 0 for a, b in edges)]
    return (min(inside), max(inside)) if inside else None


def cover(intervals):
    intervals = sorted(intervals, key=lambda row: row[0])
    need(len(intervals) == 2, "coverage requires two inhabited support faces")
    (lo_a, hi_a, first), (lo_b, hi_b, second) = intervals
    need(lo_a == 0 and hi_b == 1, "coverage gap at domain boundary")
    need(hi_a >= lo_b, "interior coverage gap")
    need(hi_a == lo_b and lo_a < hi_a < hi_b, "positive-measure overlap or degenerate handoff")
    return first, second, hi_a


def gap_at(face, start, end, t):
    p = interp(start, end, t)
    z = sum(w * point[2] for w, point in zip(barycentric(p, face), face.points, strict=True))
    need(z == plane_height(p, face), "independent plane height mismatch")
    return p[2] - z


def sign(gap):
    return "clear" if gap > 0 else "overlap" if gap < 0 else "touch"


def analyze(faces, start, end):
    edge, _, _ = shared_vertices(faces)
    candidates = []
    for face in faces:
        interval = clip(face, start, end)
        need(interval == independent_support(face, start, end), "independent boundary-intersection mismatch")
        if interval is not None:
            candidates.append((*interval, face))
    first, second, seam = cover(candidates)
    point = interp(start, end, seam)
    weights = [barycentric(point, face) for face in (first, second)]
    need(all(sum(w == 0 for w in row) == 1 and min(row) == 0 for row in weights),
         "handoff is not an interior point of the shared edge")
    need(gap_at(first, start, end, seam) == gap_at(second, start, end, seam),
         "inconsistent shared-edge gap")
    spans = [(Q(0), seam, first, False), (seam, Q(1), second, True)]
    gaps = [(gap_at(face, start, end, lo), gap_at(face, start, end, hi)) for lo, hi, face, _ in spans]
    rows = []
    contacts = []
    inclusive_count = 0
    for i, ((lo, hi, face, include_right), (left, right)) in enumerate(zip(spans, gaps, strict=True)):
        need(left != 0 or right != 0, "zero plateau outside isolated contact scope")
        if left == 0:
            before, after = sign(gaps[i - 1][0]) if i else None, sign(right)
            kind = "boundary_touch" if before is None else "tangency" if before == after else "crossing"
            contacts.append(dict(time=str(lo), kind=kind, owner=face.index, before=before, after=after))
        if left * right < 0:
            root = lo + (hi - lo) * abs(left) / (abs(left) + abs(right))
            need(lo < root < hi and gap_at(face, start, end, root) == 0, "invalid interior root")
            contacts.append(dict(time=str(root), kind="crossing", owner=face.index,
                                 before=sign(left), after=sign(right)))
        if right == 0 and include_right:
            contacts.append(dict(time=str(hi), kind="boundary_touch", owner=face.index,
                                 before=sign(left), after=None))
        inclusive_count += (left == 0) + (right == 0) + (left * right < 0)
        rows.append(dict(face=face.index, interval=list(map(str, (lo, hi))), right_owned=include_right,
                         role="closed_support", gap_endpoints_m=list(map(str, (left, right))),
                         gap_slope_m_per_normalized_time=str((right - left) / (hi - lo))))
    need(len({event["time"] for event in contacts}) == len(contacts), "double-owned contact")
    return dict(support=rows, shared_edge_ids=edge, handoff=dict(time=str(seam), owner=second.index,
                barycentric_on_faces=[list(map(str, row)) for row in weights], shared_gap_m=str(gaps[0][1])),
                contacts=contacts, inclusive_count=inclusive_count)


def make_path(faces, left_scale, right_scale, reverse=False):
    _, a, b = shared_vertices(faces)
    mid = interp(a, b, Q(1, 2))
    edge = sub(b[:2], a[:2])
    normal = (-edge[1], edge[0])
    _, second = faces
    target = next(p for p in second.points if p not in (a, b))
    direction = 1 if sum(x * y for x, y in zip(normal, sub(target[:2], mid[:2]), strict=True)) > 0 else -1
    step = tuple(Q(direction, 16) * x for x in normal)
    if reverse:
        step = tuple(-x for x in step)
    start = tuple(a - left_scale * b for a, b in zip(mid[:2], step, strict=True))
    end = tuple(a + right_scale * b for a, b in zip(mid[:2], step, strict=True))
    return start, end, Q(left_scale, left_scale + right_scale)


def outcomes(faces):
    # Scales choose exact handoff positions independently of interval clipping.
    designs = (
        ("seam_cross_half", 1, 1, False, "seam", "crossing", Q(1, 32)),
        ("seam_cross_early", 1, 2, False, "seam", "crossing", -Q(1, 32)),
        ("seam_cross_reverse", 2, 1, True, "seam", "crossing", Q(1, 32)),
        ("seam_tangency", 1, 1, False, "seam", "tangency", None),
        ("cross_before", 1, 2, False, "before", "crossing", Q(1, 32)),
        ("cross_after", 2, 1, False, "after", "crossing", Q(1, 32)),
        ("clear_across", 1, 1, False, "none", None, Q(1, 64)),
        ("overlap_across", 1, 1, True, "none", None, -Q(1, 64)),
        ("terminal_touch", 1, 1, False, "end", "boundary_touch", -Q(1, 32)),
    )
    rows = {}
    for name, a, b, reverse, target, kind, z_slope in designs:
        start, end, seam = make_path(faces, a, b, reverse)
        first, second = faces[::-1] if reverse else faces
        if z_slope is None:
            slopes = [plane_height(end, face) - plane_height(start, face) for face in (first, second)]
            need(slopes[0] != slopes[1], "the source faces do not form a noncoplanar hinge on this path")
            z_slope = sum(slopes) / 2
        expected = {"seam": seam, "before": seam / 2, "after": (seam + 1) / 2,
                    "end": Q(1), "none": None}[target]
        if expected is None:
            z0 = plane_height(interp(start, end, seam), first) + z_slope
            z1 = z0
        else:
            support = first if expected < seam else second
            z0 = plane_height(interp(start, end, expected), support) - z_slope * expected
            z1 = z0 + z_slope
        p0, p1 = (*start, z0), (*end, z1)
        result = analyze(faces, p0, p1)
        need(result["handoff"]["time"] == str(seam) and result["handoff"]["owner"] == second.index,
             f"handoff time or owner mismatch {name}")
        need(len(result["contacts"]) == (0 if expected is None else 1), f"isolated contact count {name}")
        if expected is not None:
            event, = result["contacts"]
            need(event["time"] == str(expected) and event["kind"] == kind and event["owner"] == support.index,
                 f"independent target event mismatch {name}")
        else:
            endpoint_signs = {sign(Q(v)) for row in result["support"] for v in row["gap_endpoints_m"]}
            need(endpoint_signs == ({"clear"} if z_slope > 0 else {"overlap"}), f"constant sign control {name}")
        rows[name] = dict(start_xyz=list(map(str, p0)), end_xyz=list(map(str, p1)), **result)
    return rows


def withheld(callback, reason):
    try:
        callback()
    except ValueError as error:
        need(reason in str(error), f"unexpected negative guard {error}")
        return dict(status="unknown", reason=str(error))
    raise ValueError(f"unsupported geometry was accepted: {reason}")


def negative_controls(faces):
    start, end, seam = make_path(faces, 1, 1)
    outside = interp(start, end, Q(-100))
    trace = (outside + (Q(0),), end + (Q(0),))
    outer = withheld(lambda: analyze(faces, *trace), "coverage gap at domain boundary")
    ledger = withheld(lambda: cover([(Q(0), seam, faces[0]), (seam + Q(1, 100), Q(1), faces[1])]),
                      "interior coverage gap")
    shared, _, _ = shared_vertices(faces)
    second = faces[1]
    altered = tuple((x, y, z + Q(1, 4096)) if key == shared[0] else (x, y, z)
                    for key, (x, y, z) in zip(second.ids, second.points, strict=True))
    broken = [faces[0], Face(second.index, second.ids, altered)]
    discontinuity = withheld(lambda: analyze(broken, start + (Q(0),), end + (Q(0),)),
                             "inconsistent shared-edge coordinate")
    return dict(outside_actual_support=outer, interior_ledger_gap=ledger, shared_ID_height_discontinuity=discontinuity)


def main(args):
    faces, pose_digest = load_faces(args.poses, args.model)
    shared, _, _ = shared_vertices(faces)
    shell = closed_shell(faces)
    rows = outcomes(faces)
    negative = negative_controls(faces)
    doubled = [name for name, row in rows.items() if row["inclusive_count"] != len(row["contacts"])]
    need(set(doubled) == {"seam_cross_half", "seam_cross_early", "seam_cross_reverse", "seam_tangency"},
         "unsafe ownership did not discriminate seam events")
    summary = dict(
        checkpoint=CHECKPOINT, model_sha256=MODEL_SHA, poses_sha256=pose_digest,
        source_pose="original shoe_l local stored ToeFlex=1 at authored frame 5",
        fixture="synthetic exact rational affine witness over frozen source-oriented outsole patch",
        source_faces=[dict(index=f.index, ids=f.ids, coordinates_m=[list(map(str, v)) for v in f.points]) for f in faces],
        shell=shell, shared_source_ids=shared, cases=rows, controls=negative,
        unsafe_both_faces_owned_seam=doubled, support_interval_comparisons=2 * len(rows),
        native_continuous_contact_status="unknown",
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False).encode() + bytes([10]))
    print(json.dumps({name: row["contacts"] for name, row in rows.items()}, sort_keys=True))
    if args.qualify_closed_face_counts:
        need(not doubled, "counting both geometrically closed faces double-counts seam contact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-closed-face-counts", action="store_true", help="Run the intended unsafe RED gate")
    main(parser.parse_args())
