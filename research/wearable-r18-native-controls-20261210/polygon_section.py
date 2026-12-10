"""Compare the R11 mean-radius circle with its evaluated native polygon section."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def subtract(a, b):
    return a[0] - b[0], a[1] - b[1]


def sides(polygon):
    pairs = [(point, subtract(polygon[(i + 1) % len(polygon)], point))
             for i, point in enumerate(polygon)]
    require(all(cross(direction, subtract(point, start)) > 0
                for i, (start, direction) in enumerate(pairs)
                for j, point in enumerate(polygon)
                if j not in {i, (i + 1) % len(polygon)}),
            "section must be strictly convex and counterclockwise")
    return pairs


def sign_state(value):
    return "penetration" if value < 0 else "boundary" if value == 0 else "clear"


def polygon_clip(a, b, pairs):
    lo, hi = Fraction(0), Fraction(1)
    on_side = False
    for start, direction in pairs:
        left = cross(direction, subtract(a, start))
        right = cross(direction, subtract(b, start))
        if left < 0 and right < 0:
            return "clear", None
        if left == right == 0:
            on_side = True
        if left < 0:
            lo = max(lo, Fraction(-left, right - left))
        if right < 0:
            hi = min(hi, Fraction(left, left - right))
        if lo > hi:
            return "clear", None
    if lo == hi or on_side:
        return "boundary", None
    return "penetration", (lo, hi)


def polygon_state(a, b, pairs):
    return polygon_clip(a, b, pairs)[0]


def maximum_squared_depth_upper_bound(a, b, interval, pairs, scale):
    endpoints = [tuple(left + fraction * (right - left) for left, right in zip(a, b))
                 for fraction in interval]
    return min(Fraction(max(cross(direction, subtract(point, start)) for point in endpoints) ** 2,
                        norm2(direction) * scale ** 2) for start, direction in pairs)


def norm2(a):
    return a[0] * a[0] + a[1] * a[1]


def edge_distance2(a, b):
    d = subtract(b, a)
    length2 = norm2(d)
    if not length2:
        return norm2(a)
    projection = -(a[0] * d[0] + a[1] * d[1])
    if projection <= 0:
        return norm2(a)
    if projection >= length2:
        return norm2(b)
    return Fraction(cross(a, b) ** 2, length2)


def controls():
    diamond = ((2, 0), (0, 2), (-2, 0), (0, -2))
    bound = sides(diamond)
    outcomes = (
        polygon_state((3, -1), (3, 1), bound),
        polygon_state((2, -1), (2, 1), bound),
        polygon_state((2, 0), (0, 2), bound),
        polygon_state((-3, 0), (3, 0), bound),
        polygon_state((1, 0), (1, 0), bound),
        polygon_state((-3, 3), (3, 3), bound),
        polygon_state((2, 2), (2, 2), bound),
    )
    require(outcomes == ("clear", "boundary", "boundary", "penetration",
                         "penetration", "clear", "clear"), "polygon controls failed")
    false_circle = [(Fraction(5, 4), Fraction(5, 4)),
                    (Fraction(3, 2), Fraction(5, 4))]
    require(edge_distance2(*false_circle) < 4 and polygon_state(*false_circle, bound) == "clear",
            "outer circle precision control failed")
    try:
        sides(tuple(reversed(diamond)))
    except ValueError:
        pass
    else:
        raise ValueError("wrong winding was accepted")


def exact_xy(points, radius):
    ratios = [float(v).as_integer_ratio() for point in points for v in point[:2]]
    radius_ratio = radius.as_integer_ratio()
    scale = max([denominator for _, denominator in ratios] + [radius_ratio[1]])
    integers = [numerator * (scale // denominator) for numerator, denominator in ratios]
    ring = list(zip(integers[::2], integers[1::2]))
    scaled_radius = radius_ratio[0] * (scale // radius_ratio[1])
    return ring, scaled_radius, scale


def compare_case(n, case):
    ids = {str(frame) for frame in range(1, 73)}
    frames = case["frames"]
    require(set(frames) == ids, "incomplete integer frame census")
    body_name = "OriginalAnimatedBodyCylinder"
    cloth_name = "OriginalClothSleeve"
    topology = case["topology"]
    body_faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    require(topology[body_name][1] == body_faces, "unexpected cylinder side topology")
    cloth_edges = {tuple(sorted(edge)) for edge in topology[cloth_name][0]}
    ring_edges = [tuple(edge) for edge in case["ring_edges"]]
    require(len(ring_edges) == len(set(ring_edges)) == 3 * n
            and set(ring_edges) <= cloth_edges, "unexpected cloth edge census")
    counts, examples = Counter(), {}
    circle_vertex_miss = polygon_still_inside = 0
    worst_circle_only_depth = 0.0
    max_polygon_depth_bound2 = Fraction(0)
    for frame in range(1, 73):
        body = frames[str(frame)][body_name]
        cloth = frames[str(frame)][cloth_name]
        require(len(body) == 2 * n and len(cloth) == 4 * n, "unexpected native vertex count")
        lower, upper = body[0][2], body[n][2]
        require(lower < upper and all(a[:2] == b[:2] and a[2] == lower and b[2] == upper
                               for a, b in zip(body[:n], body[n:])),
                "native body is not a vertical polygonal prism")
        require(all(lower < p[2] < upper for p in cloth), "cloth outside open cylinder height")
        radius = sum(math.hypot(*p[:2]) for p in body) / len(body)
        points, scaled_radius, scale = exact_xy(body[:n] + cloth, radius)
        bound = sides(points[:n])
        r2 = scaled_radius * scaled_radius
        for i, j in ring_edges:
            a, b = points[n + i], points[n + j]
            distance2 = edge_distance2(a, b)
            circle = sign_state(distance2 - r2)
            polygon, clipped_interval = polygon_clip(a, b, bound)
            label = f"{circle}/{polygon}"
            counts[label] += 1
            if circle != polygon:
                depth = (scaled_radius - math.sqrt(distance2)) / scale
                examples.setdefault(label, {"frame": frame, "edge": [i, j], "circle_depth_m": depth})
                if circle == "penetration" and polygon != "penetration":
                    worst_circle_only_depth = max(worst_circle_only_depth, depth)
            if circle == "penetration" and min(norm2(a), norm2(b)) >= r2:
                circle_vertex_miss += 1
                polygon_still_inside += polygon == "penetration"
                if clipped_interval is not None:
                    depth = maximum_squared_depth_upper_bound(a, b, clipped_interval, bound, scale)
                    max_polygon_depth_bound2 = max(max_polygon_depth_bound2, depth)
    require(sum(counts.values()) == 72 * 3 * n, "wrong sample denominator")
    return dict(n=n, collision=case["collision"], hidden=case["hidden"], circle_then_polygon=counts,
                circle_only_depth_max_m=worst_circle_only_depth, examples=examples,
                circle_edge_penetrations_with_clear_vertices=circle_vertex_miss,
                of_those_polygon_penetrations=polygon_still_inside,
                max_polygon_depth_upper_bound_m=math.sqrt(max_polygon_depth_bound2),
                polygon_depth_upper_bound_below_one_nanometre=max_polygon_depth_bound2 < Fraction(1, 10**18))


def main(inputs):
    controls()
    results = []
    for path in map(Path, inputs):
        raw = path.read_bytes()
        data = json.loads(raw)
        require(data["version"] == "5.2.5 LTS" and data["n"] in {16, 24}
                and len(data["cases"]) == 3, "unexpected public fixture receipt")
        require({(c["hidden"], c["collision"]) for c in data["cases"]}
                == {(False, True), (True, True), (True, False)}, "wrong fixture cases")
        results.append(dict(input_sha256=hashlib.sha256(raw).hexdigest(),
                            cases=[compare_case(data["n"], case) for case in data["cases"]]))
    print(json.dumps(results, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    require(len(sys.argv) > 1, "usage: polygon_section.py NATIVE_JSON [...]")
    main(sys.argv[1:])
