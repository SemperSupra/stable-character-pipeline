"""Exact vertical gap over axis-aligned XY rectangles on two frozen outsole faces."""
import argparse
from dataclasses import replace
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
from pathlib import Path

from sliding_edge import (barycentric, cross2, interp, load_faces, need, orient,
                          plane_height, shared_vertices, sub)


COMMIT = "94944802b2b0602d89b4142286b4cb91c27941be"
DEPENDENCIES = {
    "sliding_edge.py": "7625e8a8e5308363db6df5bf462bad7eacef5036",
    "endpoint_identity.py": "59876c998c810bb1c242984a6700aed5cff27a9e",
}
POINT_ERROR = PLANE_ERROR = Q(1, 1000000)


def edges(vertices):
    return zip(vertices, vertices[1:] + vertices[:1], strict=True)


def polygon_area(vertices):
    return abs(sum(cross2(a, b) for a, b in edges(vertices))) / 2


def halfplane_clip(rectangle, triangle):
    vertices = rectangle
    for a, b in edges(triangle):
        result = []
        for left, right in edges(vertices):
            l, r = orient(a, b, left), orient(a, b, right)
            if (l < 0) != (r < 0):
                result.append(interp(left, right, l / (l - r)))
            if r >= 0:
                result.append(right)
        vertices = tuple(dict.fromkeys(result))
    return vertices


def independent_vertices(rectangle, triangle):
    def contains(poly, point):
        return all(orient(a, b, point) >= 0 for a, b in edges(poly))

    candidates = {p for p in rectangle if contains(triangle, p)}
    candidates.update(p for p in triangle if contains(rectangle, p))
    for (a, b), (c, d) in product(edges(rectangle), edges(triangle)):
        ab, cd, ac = sub(b, a), sub(d, c), sub(c, a)
        det = cross2(ab, cd)
        if det:
            t, u = cross2(ac, cd) / det, cross2(ac, ab) / det
            if 0 <= t <= 1 and 0 <= u <= 1:
                candidates.add(interp(a, b, t))
    return candidates


def hull(points):
    def chain(ordered):
        result = []
        for p in ordered:
            while len(result) >= 2 and orient(*result[-2:], p) <= 0:
                result.pop()
            result.append(p)
        return result

    points = sorted(points)
    if len(points) < 2:
        return points
    return chain(points)[:-1] + chain(reversed(points))[:-1]


def label(interval):
    lo, hi = interval
    return "CLEAR" if lo > 0 else "OVERLAP" if hi < 0 else "UNKNOWN"


def evaluate(faces, center, half_width, half_height, height):
    need(half_width > 0 and half_height > 0, "positive rectangle extents required")
    x, y = center
    rect = ((x-half_width, y-half_height), (x+half_width, y-half_height),
            (x+half_width, y+half_height), (x-half_width, y+half_height))
    area = 4 * half_width * half_height
    # Opposite sides of the common edge exclude positive-area double counting.
    try:
        seam_ids, seam_a, seam_b = shared_vertices(faces)
        need(all(orient(*face.points) > 0 for face in faces), "invalid projected face")
        need(all(plane_height(p, faces[0]) == plane_height(p, faces[1])
                 for p in (seam_a, seam_b)), "seam plane heights disagree")
    except ValueError as exc:
        return {"status": "UNKNOWN", "reason": str(exc)}

    covered_area = Q(0)
    ranges, pieces = [], []
    seam_points = set()
    for face in faces:
        triangle = tuple(p[:2] for p in face.points)
        clipped = halfplane_clip(rect, triangle)
        checked = independent_vertices(rect, triangle)
        need(hull(clipped) == hull(checked), "clipping and independent intersection hull differ")
        if not checked:
            continue
        clipped_area = polygon_area(clipped)
        need(clipped_area == polygon_area(hull(checked)), "independent area differs")
        covered_area += clipped_area
        heights = tuple(plane_height(p, face) for p in clipped)
        independently = tuple(sum(w*q[2] for w, q in zip(barycentric(p, face), face.points, strict=True))
                              for p in checked)
        need((min(heights), max(heights)) == (min(independently), max(independently)),
             "independent affine extrema differ")
        seam_points.update(p for p in checked if orient(seam_a, seam_b, p) == 0)
        lower, upper = min(heights), max(heights)
        ranges.append((lower, upper))
        pieces.append(dict(face=face.index, area_m2=str(clipped_area),
                           clipped_vertices=len(clipped), independent_vertices=len(checked),
                           height_m=[str(lower), str(upper)]))
    need(all(plane_height(p, faces[0]) == plane_height(p, faces[1]) for p in seam_points),
         "clipped shared-edge heights disagree")
    need(0 <= covered_area <= area, "inconsistent coverage ledger")
    nominal = [f for f in faces if min(barycentric(center, f)) >= 0]
    error = POINT_ERROR + PLANE_ERROR

    def gap(low, high):
        return height - error - high, height + error - low

    result = dict(status="UNKNOWN", center_xy_m=list(map(str, center)),
                  half_width_m=str(half_width), half_height_m=str(half_height),
                  witness_z_m=str(height), coverage=str(covered_area / area),
                  full_support=covered_area == area, reachable_faces=pieces,
                  seam_ids=seam_ids, seam_points=len(seam_points))
    if len(nominal) == 1:
        estimates = tuple(plane_height(p, nominal[0]) for p in rect)
        naive = gap(min(estimates), max(estimates))
        result.update(nominal_face=nominal[0].index, nominal_status=label(naive),
                      nominal_interval_m=list(map(str, naive)))
    # Closed finite support means any missed point of a positive rectangle
    # has a relatively open neighborhood of positive area inside it.
    if covered_area != area:
        result["reason"] = "footprint extends outside the audited patch"
        return result
    interval = gap(min(low for low, _ in ranges), max(high for _, high in ranges))
    result.update(status=label(interval), gap_interval_m=list(map(str, interval)))
    return result


def do_experiment(faces):
    seam_ids, a, b = shared_vertices(faces)
    x, y, z = interp(a, b, Q(1, 2))
    mm = Q(1, 1000)
    um = Q(1, 1000000)
    designs = (
        ("face15_clear", x, y-5*mm, 2*mm, 2*mm, z+30*um, "CLEAR", (15,)),
        ("face18_overlap", x, y+5*mm, 2*mm, 2*mm, z-30*um, "OVERLAP", (18,)),
        ("seam_false_clear", x, y-mm, 2*mm, 4*mm, z+10*um, "UNKNOWN", (15,18)),
        ("seam_clear", x, y-mm, 2*mm, 4*mm, z+80*um, "CLEAR", (15,18)),
        ("seam_overlap", x, y-mm, 2*mm, 4*mm, z-20*um, "OVERLAP", (15,18)),
        ("seam_from_face18", x, y+mm, 2*mm, 4*mm, z, "UNKNOWN", (15,18)),
        ("seam_boundary", x, y-2*mm, 2*mm, 2*mm, z+5*um, "CLEAR", (15,18)),
        ("boundary_exact_zero", x, y-2*mm, 2*mm, 2*mm, z+2*um, "UNKNOWN", (15,18)),
        ("outside_left", a[0]+mm/2, y-mm, 2*mm, 4*mm, z+80*um, "UNKNOWN", (15,18)),
        ("outside_far", x+Q(1,8), y, 2*mm, 2*mm, z, "UNKNOWN", ()),
        ("corner_only", b[0]+2*mm, y, 2*mm, 2*mm, z, "UNKNOWN", (15,18)),
    )
    cases = {}
    for name, cx, cy, dx, dy, height, expected, reachable in designs:
        row = evaluate(faces, (cx, cy), dx, dy, height)
        need(row["status"] == expected, f"{name}: wrong result")
        need(tuple(piece["face"] for piece in row["reachable_faces"]) == reachable,
             f"{name}: wrong reachable set")
        cases[name] = row
    withheld = [name for name, row in cases.items() if not row["full_support"]]
    need(withheld == ["outside_left", "outside_far", "corner_only"], "outside coverage")
    need(cases["seam_boundary"]["reachable_faces"][1]["area_m2"] == "0",
         "closed seam has zero-area reachable adjacent face")
    need(Q(cases["boundary_exact_zero"]["gap_interval_m"][0]) == 0, "closed zero band")
    false = cases["seam_false_clear"]
    lo, hi = map(Q, false["gap_interval_m"])
    need(false["nominal_status"] == "CLEAR" and lo < 0 < hi, "missing nominal false definite")
    inside, outside = cases["seam_clear"], cases["outside_left"]
    need(outside["nominal_status"] == "CLEAR" and
         inside["nominal_interval_m"] == outside["nominal_interval_m"] and
         inside["full_support"] and 0 < Q(outside["coverage"]) < 1,
         "lateral-only coverage discriminator failed")
    upper = (x, y+3*mm)
    weights = barycentric(upper, faces[1])
    need(min(weights) > 0, "counterexample point must be strictly inside the other face")
    actual_gap = z + 10*um - sum(w*q[2] for w, q in zip(weights, faces[1].points, strict=True))
    need(actual_gap < 0, "missing opposite sign with both error offsets zero")
    false["unperturbed_opposite_gap_m"] = str(actual_gap)

    second = faces[1]
    vertex = second.ids.index(seam_ids[0])
    points = list(second.points)
    px, py, pz = points[vertex]
    points[vertex] = (px, py, pz + um)
    bad = evaluate([faces[0], replace(second, points=tuple(points))], (x, y), mm, mm, z)
    need(bad == {"status": "UNKNOWN", "reason": "inconsistent shared-edge coordinate"},
         "inconsistent shared-edge refusal failed")
    return cases, bad


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-nominal", action="store_true")
    args = parser.parse_args()
    for file, pin in DEPENDENCIES.items():
        raw = Path(__file__).with_name(file).read_bytes()
        need(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == pin, f"source pin {file}")
    faces, poses_sha = load_faces(args.poses, args.model)
    cases, bad = do_experiment(faces)
    receipt = dict(checkpoint=COMMIT, dependency_blobs=DEPENDENCIES, poses_sha256=poses_sha,
                   model_sha256=hashlib.sha256(args.model.read_bytes()).hexdigest(),
                   point_error_m=str(POINT_ERROR), plane_error_m=str(PLANE_ERROR),
                   native_continuous_contact="UNKNOWN", cases=cases, conflicting_seam_control=bad)
    args.out.write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n", encoding="utf-8")
    print(f"{len(cases)} footprints, {sum(row['full_support'] for row in cases.values())} fully supported, "
          f"{sum(len(row['reachable_faces']) for row in cases.values())} independent face extrema")
    if args.qualify_nominal:
        raise SystemExit("rejected nominal-only clearance across the reachable seam and beyond audited support")


if __name__ == "__main__":
    main()
