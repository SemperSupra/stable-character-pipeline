"""Exact projected layer order and independent source support on synthetic triangles."""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as Q
from itertools import combinations, product
import json
from pathlib import Path


CHECKPOINT = "ddd1e210404a8c865dc4256d525d3b85b5f09b63"
SOURCE = "synthetic-layer-patch/v1"
BOX = (Q(-1, 2), Q(1, 2), Q(-1, 2), Q(1, 2))
DOWN, UP = ("down", Q(10)), ("up", Q(-10))
A_XY = ((-3, -2), (3, -2), (0, 4))
B_XY = ((-4, -3), (4, -3), (0, 3))
PARTIAL_XY = ((0, -2), (3, -2), (0, 3))


@dataclass(frozen=True)
class Face:
    name: str
    ids: tuple
    points: tuple
    error: Q

    @property
    def xy(self):
        return tuple(v[:2] for v in self.points)


@dataclass(frozen=True)
class Binding:
    source: str
    name: str
    ordered_ids: tuple


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def face(name, xy, ax=0, ay=0, intercept=0, error=0, ids=None):
    if ids is None:
        ids = (11, 12, 13) if name == "A" else (21, 22, 23)
    points = tuple((Q(x), Q(y), Q(ax*x + ay*y + intercept)) for x, y in xy)
    return Face(name, ids, points, Q(error))


def edges(points):
    return zip(points, points[1:] + points[:1], strict=True)


def sub(a, b):
    return a[0]-b[0], a[1]-b[1]


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def orient(a, b, p):
    return cross(sub(b, a), sub(p, a))


def line_at(a, b, t):
    return tuple(x+t*(y-x) for x, y in zip(a, b, strict=True))


def clip(vertices, triangle):
    for a, b in edges(triangle):
        out = []
        for p, q in edges(vertices):
            u, v = orient(a, b, p), orient(a, b, q)
            if (u < 0) != (v < 0):
                out.append(line_at(p, q, u / (u-v)))
            if v >= 0:
                out.append(q)
        vertices = tuple(dict.fromkeys(out))
    return vertices


def independent_intersection(polygons):
    # Enumerate original boundary intersections directly, without clipping any polygon.
    segments = [edge for polygon in polygons for edge in edges(polygon)]
    candidates = {point for polygon in polygons for point in polygon}
    for (a, b), (c, d) in combinations(segments, 2):
        ab, cd, ac = sub(b, a), sub(d, c), sub(c, a)
        det = cross(ab, cd)
        if det:
            t, u = cross(ac, cd)/det, cross(ac, ab)/det
            if 0 <= t <= 1 and 0 <= u <= 1:
                candidates.add(line_at(a, b, t))
    return {p for p in candidates if all(orient(a, b, p) >= 0 for a, b in segments)}


def hull(points):
    def chain(ordered):
        result = []
        for p in ordered:
            while len(result) > 1 and orient(*result[-2:], p) <= 0:
                result.pop()
            result.append(p)
        return result

    points = sorted(points)
    return points if len(points) < 2 else chain(points)[:-1] + chain(reversed(points))[:-1]


def area(vertices):
    return abs(sum(cross(a, b) for a, b in edges(vertices))) / 2


def z_plane(f, p):
    a, b, c = f.points
    dx, dy = sub(b, a)
    ex, ey = sub(c, a)
    dz, ez = b[2]-a[2], c[2]-a[2]
    px, py = sub(p, a)
    return a[2] + ((dy*ez-dz*ey)*(-px)+(dz*ex-dx*ez)*(-py)) / (dx*ey-dy*ex)


def z_barycentric(f, p):
    a, b, c = f.xy
    n = orient(a, b, c)
    weights = (orient(p, b, c)/n, orient(a, p, c)/n, orient(a, b, p)/n)
    return sum(w*v[2] for w, v in zip(weights, f.points, strict=True))


def interval(values, error=0):
    return min(values)-error, max(values)+error


def format_pair(values):
    return list(map(str, values)) if values is not None else None


def classify(a, b, bounds, witness_z, source, ray):
    x0, x1, y0, y1 = bounds
    rect = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    need(area(rect) > 0 and x0 < x1 and y0 < y1, "invalid rectangular footprint")
    for f in (a, b):
        if orient(*f.xy) <= 0 or f.error < 0 or len(set(f.ids)) != 3:
            return dict(source_face=None, ray_face=None, reason="invalid chart correspondence or projection")

    pieces, heights, full = {}, {}, {}
    total_area = area(rect)
    for f in (a, b):
        clipped = clip(rect, f.xy)
        checked = independent_intersection((rect, f.xy))
        need(hull(clipped) == hull(checked), "projected face clip disagrees with independent hull")
        need(area(clipped) == area(hull(checked)), "projected face area differs")
        pieces[f.name] = clipped
        full[f.name] = area(clipped) == total_area
        if clipped:
            heights[f.name] = interval([z_plane(f, p) for p in clipped], f.error)
            need(heights[f.name] == interval([z_barycentric(f, p) for p in checked], f.error),
                 "independent face height bounds differ")

    common = clip(pieces[a.name], b.xy)
    checked = independent_intersection((rect, a.xy, b.xy))
    need(hull(common) == hull(checked) and area(common) == area(hull(checked)), "common domain differs")
    union = area(pieces[a.name]) + area(pieces[b.name]) - area(common)
    need(0 <= union <= total_area, "invalid union area")
    order_bounds = None
    if common:
        order_bounds = interval([z_plane(b, p)-z_plane(a, p) for p in common], a.error+b.error)
        # Independent check uses barycentrics and all four independent error signs.
        explicit = [z_barycentric(b, p)+off_b-z_barycentric(a, p)-off_a
                    for p, off_a, off_b in product(checked, (-a.error, a.error), (-b.error, b.error))]
        need(order_bounds == interval(explicit), "independent common-point ordering extrema differ")
    result = dict(source_face=None, ray_face=None, nominal_center_face=None,
                  coverage=str(union/total_area), shared_area=str(area(common)/total_area),
                  common_vertices=len(common), face_vertices=sum(map(len, pieces.values())),
                  height_mm={k: format_pair(v) for k, v in heights.items()},
                  b_minus_a_mm=format_pair(order_bounds))

    named = {f.name: f for f in (a,b)}
    if source and source.source == SOURCE and source.name in named:
        f = named[source.name]
        if source.ordered_ids == f.ids and full[f.name]:
            result["source_face"] = f.name
            lo, hi = heights[f.name]
            result["source_gap_mm"] = format_pair((witness_z-hi, witness_z-lo))

    # Dangerous shortcut: an arbitrary face-ID winner at the center height.
    center = ((x0+x1)/2, (y0+y1)/2)
    covering = [f for f in (a,b) if min(orient(i,j,center) for i,j in edges(f.xy)) >= 0]
    if covering:
        winner = max(covering, key=lambda f: (z_plane(f, center), f.name))
        result["nominal_center_face"] = winner.name
        result["nominal_center_gap_mm"] = str(witness_z-z_plane(winner, center))

    if ray is None:
        result["ray_reason"] = "no admitted ray convention"
        return result
    direction, origin = ray
    if (direction not in ("down", "up") or
        any(not (origin > hi if direction == "down" else origin < lo)
            for lo,hi in heights.values())):
        result["ray_reason"] = "ray origin outside all height bounds unverified"
        return result
    result["ray_reason"] = "no single strictly frontmost face over the footprint"
    if order_bounds is None:
        candidate = next((f.name for f in (a,b) if full[f.name]), None)
    else:
        sign = 1 if order_bounds[0] > 0 else -1 if order_bounds[1] < 0 else 0
        if direction == "up":
            sign = -sign
        candidate = (b.name if sign > 0 else a.name) if sign else None
    if candidate is not None and full[candidate]:
        result["ray_face"] = candidate
        result["ray_reason"] = "certified common-point order with complete support"
        lo, hi = heights[candidate]
        result["ray_gap_mm"] = format_pair((witness_z-hi, witness_z-lo))
    return result


def experiment():
    a = face("A", A_XY, intercept=0)
    binding = Binding(SOURCE, "A", a.ids)
    upper = face("B", B_XY, intercept=2)
    tilt_a = face("A", A_XY, ax=4, ay=1)
    tilt_b = face("B", B_XY, ax=4, ay=1, intercept=1)
    cross_b = face("B", B_XY, ax=1, ay=1)
    with_uncertainty = replace(a, error=Q(1,4))
    left = (Q(-1,2), Q(-1,4), Q(-1,8), Q(1,8))
    right = (Q(1,4), Q(1,2), Q(-1,8), Q(1,8))
    seam = (Q(0), Q(1,2), Q(0), Q(1,2))
    seam_box = (Q(1,2), Q(3,2), Q(1,2), Q(3,2))
    seam_a = face("A", ((0,0),(2,0),(0,2)), ids=(101,102,103))
    seam_b = face("B", ((2,0),(2,2),(0,2)), ids=(102,104,103))
    designs = (
        ("down_source_diverge",a,upper,BOX,binding,DOWN,"A","B"),
        ("same_geometry_declared_upper",a,upper,BOX,Binding(SOURCE,"B",upper.ids),DOWN,"B","B"),
        ("same_geometry_no_binding",a,upper,BOX,None,DOWN,None,"B"),
        ("up_reverses_front",a,upper,BOX,binding,UP,"A","A"),
        ("geometry_only",a,upper,BOX,None,None,None,None),
        ("stale_ordered_ids",a,upper,BOX,replace(binding,ordered_ids=a.ids[::-1]),DOWN,None,"B"),
        ("stale_source_ref",a,upper,BOX,replace(binding,source="other"),DOWN,None,"B"),
        ("unverified_ray_origin",a,upper,BOX,binding,("down",Q(1)),"A",None),
        ("parallel_overlapping_marginals",tilt_a,tilt_b,BOX,binding,DOWN,"A","B"),
        ("exact_coincident_tie",a,face("B",B_XY),BOX,binding,DOWN,"A",None),
        ("two_error_ambiguity",with_uncertainty,face("B",B_XY,intercept=Q(3,8),error=Q(1,4)),
         BOX,binding,DOWN,"A",None),
        ("crossover",a,cross_b,BOX,binding,DOWN,"A",None),
        ("one_side_of_crossing_left",a,cross_b,left,binding,DOWN,"A","A"),
        ("one_side_of_crossing_right",a,cross_b,right,binding,DOWN,"A","B"),
        ("boundary_tie",a,cross_b,seam,binding,DOWN,"A",None),
        ("partial_competitor_behind",a,face("B",PARTIAL_XY,intercept=-2),BOX,binding,DOWN,"A","A"),
        ("partial_competitor_ahead",a,face("B",PARTIAL_XY,intercept=2),BOX,binding,DOWN,"A",None),
        ("declared_partial_support",a,face("B",PARTIAL_XY,intercept=2),BOX,Binding(SOURCE,"B",(21,22,23)),
         DOWN,None,None),
        ("shared_indexed_seam",seam_a,seam_b,seam_box,Binding(SOURCE,"A",seam_a.ids),DOWN,None,None),
        ("lost_projected_support",a,upper,(Q(9),Q(10),Q(9),Q(10)),binding,DOWN,None,None),
        ("degenerate_competitor",a,face("B",((0,0),(1,0),(2,0))),BOX,binding,DOWN,None,None),
    )
    out = {}
    for name, f, g, region, assoc, ray, source_answer, ray_answer in designs:
        row = classify(f,g,region,Q(1,2),assoc,ray)
        need((row["source_face"],row["ray_face"]) == (source_answer,ray_answer), f"unexpected {name}")
        out[name] = row
    contrast = out["down_source_diverge"]
    need(contrast["source_gap_mm"] == ["1/2","1/2"] and contrast["ray_gap_mm"] == ["-3/2","-3/2"],
         "heuristic must reverse the signed gap for the declared source")
    alternate = out["same_geometry_declared_upper"]
    absent = out["same_geometry_no_binding"]
    need(alternate["source_gap_mm"] == contrast["ray_gap_mm"] and
         absent["source_face"] is None and
         alternate["ray_face"] == absent["ray_face"] == contrast["ray_face"] and
         alternate["b_minus_a_mm"] == absent["b_minus_a_mm"] == contrast["b_minus_a_mm"],
         "identical geometry must admit distinct verified bindings without inferring one")
    tilt = out["parallel_overlapping_marginals"]
    need(Q(tilt["height_mm"]["B"][0]) < Q(tilt["height_mm"]["A"][1]) and tilt["b_minus_a_mm"] == ["1","1"],
         "common-point separation must survive overlapping marginal ranges")
    uncertainty = out["two_error_ambiguity"]
    need(uncertainty["b_minus_a_mm"] == ["-1/8","7/8"] and Q(3,8)-Q(1,4)>0,
         "max-only error should falsely qualify ordering")
    seam_row = out["shared_indexed_seam"]
    need(seam_row["coverage"] == "1" and seam_row["shared_area"] == "0" and
         seam_row["common_vertices"] == 2 and seam_row["b_minus_a_mm"] == ["0","0"],
         "closed seam is covered with shared height but no single face")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-center-as-source", action="store_true")
    args = parser.parse_args()
    cases = experiment()
    result = dict(checkpoint=CHECKPOINT, source=SOURCE, units="mm", native_continuous_status="UNKNOWN",
                  cases=cases, counts=dict(cases=len(cases), source=dict(Counter(
                      row["source_face"] or "UNKNOWN" for row in cases.values())),
                      ray=dict(Counter(row["ray_face"] or "UNKNOWN" for row in cases.values())),
                      face_vertices=sum(row.get("face_vertices",0) for row in cases.values()),
                      common_vertices=sum(row.get("common_vertices",0) for row in cases.values())))
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(json.dumps(result["counts"],sort_keys=True))
    if args.qualify_center_as_source:
        raise SystemExit("rejected: highest center face reverses the signed gap for the declared source")


if __name__ == "__main__":
    main()
