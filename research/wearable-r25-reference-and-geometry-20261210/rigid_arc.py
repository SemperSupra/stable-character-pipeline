"""Evaluate indexed Blender geometry on bounded rigid circular paths, then run R20 CCD."""
import argparse
from collections import Counter
import csv
from fractions import Fraction as Q
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

import bpy
from bpy_extras.anim_utils import animdata_get_channelbag_for_assigned_slot


PROBE_HASH = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
TIGHT_INCLUSION = "ad973f2f7c8c1eedede754cd8b57e474fbed6d20"
RADIUS = Q(1, 2)
PI_UPPER = Q(22, 7)
UNIT = (Q(1), Q(1))
ZERO = (Q(0), Q(0))
ROUNDING = Q(1, 2**22)
TOLERANCE = Q(1, 2**20)
STEPS = 8
CASES = (
    ("cross", Q(7, 16), "hit", ""),
    ("tangent", Q(1, 2), "tangent", ""),
    ("clear", Q(9, 16), "clear", ""),
    ("close_clear", Q(65, 128), "clear", ""),
    ("missing_curvature", Q(7, 16), "hit", "curvature bound"),
    ("missing_endpoint_error", Q(1, 2), "tangent", "endpoint error bound"),
)


def need(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def minus(a):
    return -a[1], -a[0]


def mul(a, b):
    products = [x * y for x in a for y in b]
    return min(products), max(products)


def scale(a, k):
    return mul(a, (k, k))


def sqrt_interval(a):
    # Bound a dyadic square root by exact integer comparisons.
    unit = 2**80
    need(a[0] >= 0, "negative radicand")
    edges = [math.isqrt(int(x * unit**2)) for x in a]
    bounds = Q(edges[0], unit), Q(edges[1] + 1, unit)
    need(bounds[0]**2 <= a[0] <= a[1] <= bounds[1]**2, "square root enclosure")
    return bounds


def trig_intervals():
    # Three exact half-angle enclosures from cos(pi/2)=0 give pi/16.
    cos_base, sin_base = ZERO, UNIT
    for _ in range(3):
        sin_base = sqrt_interval(scale(add(UNIT, minus(cos_base)), Q(1, 2)))
        cos_base = sqrt_interval(scale(add(UNIT, cos_base), Q(1, 2)))
    positive = [(UNIT, ZERO)]
    for _ in range(4):
        cos_old, sin_old = positive[-1]
        positive.append((add(mul(cos_old, cos_base), minus(mul(sin_old, sin_base))),
                         add(mul(sin_old, cos_base), mul(cos_old, sin_base))))
    return [(positive[abs(k)][0], positive[abs(k)][1] if k >= 0 else minus(positive[abs(k)][1]))
            for k in range(-4, 5)]


TRIG = trig_intervals()


def build_object(name, vertices, edges=(), faces=()):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, edges, faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def snapshot(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        topology = (
            tuple(vertex.index for vertex in mesh.vertices),
            tuple(tuple(edge.vertices) for edge in mesh.edges),
            tuple(tuple(face.vertices) for face in mesh.polygons),
        )
        local = [tuple(vertex.co) for vertex in mesh.vertices]
        points = [tuple(evaluated.matrix_world @ vertex.co) for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()
    need(all(math.isfinite(x) and struct.unpack("<f", struct.pack("<f", x))[0] == x
             for xyz in points for x in xyz), "evaluated storage not finite binary32")
    return points, topology, local


def geometry(kind, height):
    moving_y = (Q(0),) if kind == "vf" else (-Q(1, 2), Q(1, 2))
    moving_coords = [(0., float(y), -float(RADIUS)) for y in moving_y]
    stationary = [(-2., -2., 0.), (2., -2., 0.), (0., 2., 0.)] if kind == "vf" else [(-2., 0., 0.), (2., 0., 0.)]
    moving = build_object("arc", moving_coords, edges=((0, 1),) if kind == "ee" else ())
    fixed = build_object("plane_feature", stationary, edges=((0, 1),) if kind == "ee" else (),
                         faces=((0, 1, 2),) if kind == "vf" else ())
    moving.location.z = float(height)
    moving.rotation_mode = "XYZ"
    for frame, angle in ((1, math.pi / 4), (STEPS + 1, -math.pi / 4)):
        moving.rotation_euler.y = angle
        moving.keyframe_insert(data_path="rotation_euler", index=1, frame=frame)
    curve = animdata_get_channelbag_for_assigned_slot(moving.animation_data).fcurves.find("rotation_euler", index=1)
    for key in curve.keyframe_points:
        key.interpolation = "LINEAR"
    curve.update()

    recorder = []
    observed_errors = []
    base_topology = None
    for sample, (cos_bound, sin_bound) in enumerate(TRIG):
        scene = bpy.context.scene
        scene.frame_set(sample + 1)
        bpy.context.view_layer.update()
        need(scene.frame_subframe == 0. and scene.frame_current_final == sample + 1,
             "expected integer Blender clock")
        arc, arc_topology, arc_local = snapshot(moving)
        plane, plane_topology, plane_local = snapshot(fixed)
        signature = (arc_topology, plane_topology)
        if base_topology is None:
            base_topology = signature
        need(signature == base_topology and arc_local == moving_coords and plane_local == stationary,
             "evaluated topology or named vertex correspondence changed")
        need(arc_topology[0] == tuple(range(len(moving_coords)))
             and plane_topology[0] == tuple(range(len(stationary))), "unexpected source vertex indices")
        need(plane == stationary, "stationary vertex error must be exact zero")
        x = scale(sin_bound, RADIUS)
        z = add((height, height), scale(cos_bound, -RADIUS))
        for point, y in zip(arc, moving_y, strict=True):
            for actual, (lo, hi) in zip(point, (x, (y, y), z), strict=True):
                value = Q.from_float(actual)
                observed_errors.append(max(abs(value - lo), abs(value - hi)))
        recorder.append((arc, plane))

    max_error = max(observed_errors)
    need(max_error <= ROUNDING, f"endpoint readback outside rounding bound {kind} {height} {float(max_error)}")
    bpy.data.objects.remove(moving, do_unlink=True)
    bpy.data.objects.remove(fixed, do_unlink=True)
    return recorder, dict(vertex_samples=sum(len(a) + len(b) for a, b in recorder),
                          moving_coordinates_checked=len(observed_errors),
                          max_endpoint_error_upper=float(max_error), topology=base_topology,
                          authored_frame_keys=[1, STEPS + 1], interpolation="LINEAR",
                          guarded_endpoint_error=str(ROUNDING))


def signed_gap(height, sample):
    c = TRIG[sample][0]
    return add((height, height), scale(c, -RADIUS))


def reference(height, first, last):
    # The XY projections overlap for every arc phase: |x| <= R = 1/2,
    # within the stationary face section [-1,1] at y=0 and the static EE [-2,2].
    # Cos increases toward frame 5 and decreases afterward.
    near = min(max(STEPS // 2, first), last)
    far = first if abs(first - STEPS // 2) > abs(last - STEPS // 2) else last
    minimum = signed_gap(height, near)
    maximum = signed_gap(height, far)
    if minimum[0] > 0 or maximum[1] < 0:
        return "clear"
    if minimum[1] < 0 and maximum[0] > 0:
        return "hit"
    if minimum == ZERO or maximum == ZERO:
        return "tangent"
    raise RuntimeError("analytic reference enclosure did not separate the sign")


def up(value):
    binary = float(value)
    if Q.from_float(binary) < value:
        binary = math.nextafter(binary, math.inf)
    need(Q.from_float(binary) >= value, "rounded solver margin below exact bound")
    return binary


def broad_axis_separation(a, b, margin):
    return any(max(min(xs) - max(ys), min(ys) - max(xs)) > margin
               for xs, ys in zip(zip(*a), zip(*b), strict=True))


def execute(probe, out, label, qualify_chord=False):
    probe = probe.resolve()
    out.mkdir(parents=True, exist_ok=True)
    need(hashlib.sha256(probe.read_bytes()).hexdigest() == PROBE_HASH, "unexpected pinned probe executable")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = STEPS
    scene.render.fps_base = 1.
    need((scene.render.frame_map_old, scene.render.frame_map_new) == (100, 100), "unexpected time remapping")
    scene.frame_start, scene.frame_end = (1, STEPS + 1)
    packets = []
    requests = []
    tests = []
    observations = []
    for kind in ("vf", "ee"):
        for name, height, expected, missing in CASES:
            samples, observation = geometry(kind, height)
            observations.append(dict(kind=kind, case=name, height=str(height), poses=len(samples),
                                     points=samples, **observation))
            analytic = reference(height, 0, STEPS)
            need(analytic == expected, f"analytic control classification {kind} {name}")
            if missing:
                tests.append(dict(kind=kind, case=name, method="bounded", pieces=0, expected=analytic,
                                  withheld=missing, status="unknown", queries=[]))
                continue

            for method, n in (("chord", 1), *(("bounded", pieces) for pieces in (1, 2, 4, 8))):
                delta = Q(1, n)
                # The rigid arc second derivative has norm R*(pi/2)^2 per normalized time.
                # Chord interpolation error is <= h^2 sup norm of that derivative / 8.
                curvature = RADIUS * (PI_UPPER / 2)**2 * delta**2 / 8
                margin = up(curvature + ROUNDING) if method == "bounded" else 0.
                test = dict(kind=kind, case=name, method=method, pieces=n, expected=analytic, queries=[])
                tests.append(test)
                for i in range(n):
                    first, last = i * (STEPS // n), (i + 1) * (STEPS // n)
                    a0, b0 = samples[first]
                    a1, b1 = samples[last]
                    exact_a, exact_b = (
                        [tuple(map(Q.from_float, point)) for point in part] for part in (a0 + a1, b0 + b1)
                    )
                    separated = broad_axis_separation(exact_a, exact_b, Q.from_float(margin))
                    segment_truth = reference(height, first, last)
                    if method == "bounded" and segment_truth != "clear":
                        need(not separated, "independent inflated swept hull excluded true contact")
                    ident = f"{kind}:{name}:{method}:{n}:{i}"
                    coordinates = " ".join(repr(x) for vertex in (a0 + b0 + a1 + b1) for x in vertex)
                    requests.append(f"{ident} {kind} {margin!r} {float(TOLERANCE)!r} 50000 {coordinates}")
                    packet = dict(id=ident, analytic=segment_truth, frames=(first + 1, last + 1),
                                  exact_axis_separation=separated, curvature_bound=str(curvature),
                                  margin=margin, endpoint_bound=str(ROUNDING))
                    packets.append(packet)
                    test["queries"].append(packet)

    raw_requests = (chr(10).join(requests) + chr(10)).encode()
    raw_results = subprocess.run([probe], input=raw_requests, stdout=subprocess.PIPE, check=True).stdout
    (out / f"{label}-requests.txt").write_bytes(raw_requests)
    (out / f"{label}-results.tsv").write_bytes(raw_results)
    counts = Counter()
    for packet, row in zip(packets, csv.reader(io.StringIO(raw_results.decode()), delimiter=chr(9)), strict=True):
        ident, kind, aabb, pad, possible, toi, achieved, error = row
        need(ident == packet["id"] and kind == ident.split(":")[0], "pinned query/result pairing")
        need(all(value in ("0", "1") for value in (aabb, pad, possible)), "unexpected result flags")
        candidate, padded, maybe = [value == "1" for value in (aabb, pad, possible)]
        need(not candidate or padded, "numerical candidate padding contracted")
        need(candidate or packet["exact_axis_separation"], "broad phase rejected a possible exact candidate")
        need((maybe and 0 <= float(toi) <= 1) or (not maybe and toi == "inf"), "unexpected result time")
        achieved, error = float(achieved), float(error)
        need(math.isfinite(achieved) and achieved > 0 and math.isfinite(error) and error >= 0, "invalid library numeric field")
        clear = packet["exact_axis_separation"] or not maybe and achieved <= float(TOLERANCE)
        packet.update(candidate=candidate, possible=maybe, achieved=achieved,
                      numerical_error=error, output_time=None if not maybe else float(toi), clear=clear)
        counts["library_calls"] += 1
        counts["swept_candidates"] += candidate
        counts["possible"] += maybe
        counts["above_target"] += achieved > float(TOLERANCE)
        is_bounded = ident.split(":")[2] == "bounded"
        if is_bounded and packet["analytic"] != "clear":
            need(not clear, "bounded subinterval incorrectly cleared actual contact")
            counts["bounded_true_contact_subintervals_retained"] += 1

    by_mode = {name: Counter() for name in ("chord", "bounded", "withheld")}
    for test in tests:
        group = test["method"]
        if not test["queries"]:
            group = "withheld"
        else:
            test["status"] = "clear" if all(query["clear"] for query in test["queries"]) else "unknown"
        stats = by_mode[group]
        stats["treatments"] += 1
        stats[test["status"]] += 1
        stats["analytic_" + test["expected"]] += 1
        if test["status"] == "clear" and test["expected"] != "clear":
            stats["false_clear"] += 1

    need(by_mode["chord"]["false_clear"] == 4 and by_mode["bounded"]["false_clear"] == 0,
         "unexpected chord vs bounded discrimination")
    need(by_mode["withheld"]["unknown"] == 4, "incomplete proof did not withhold all four treatments")
    for kind in ("vf", "ee"):
        relevant = {test["pieces"]: test["status"] for test in tests
                    if test["kind"] == kind and test["case"] == "close_clear" and test["method"] == "bounded"}
        need(relevant[1] == "unknown" and relevant[8] == "clear", "finer bounds did not recover near clearance")

    summary = dict(blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
                   probe_sha256=PROBE_HASH, tight_inclusion_commit=TIGHT_INCLUSION,
                   sampled_duration_s=(scene.frame_end - scene.frame_start) / scene.render.fps,
                   blender_sampling="evaluated world geometry at integer frames 1 through 9, 8 fps",
                   truth_model="ideal rigid circular motion of original indexed primitives",
                   radius_m=str(RADIUS), angular_speed_rad_s="pi/2", pi_upper=str(PI_UPPER),
                   fixed_geometry_endpoint_error_m=0, moving_endpoint_guard_m=str(ROUNDING),
                   target_tolerance_m=str(TOLERANCE), counts=counts, by_mode=by_mode,
                   requests_sha256=hashlib.sha256(raw_requests).hexdigest(),
                   results_sha256=hashlib.sha256(raw_results).hexdigest(),
                   native_cloth_continuous_status="unknown", observations=observations, tests=tests)
    (out / f"{label}-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + chr(10))
    print(json.dumps(dict(counts=counts, by_mode=by_mode), sort_keys=True))
    if qualify_chord:
        need(not by_mode["chord"]["false_clear"], "unexpanded affine chord falsely cleared analytic circular contact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", type=Path, required=True, help="Verified R20 Tight Inclusion executable")
    parser.add_argument("--out", type=Path, required=True, help="Directory for requests and receipts")
    parser.add_argument("--label", default="arc", help="Output filename prefix")
    parser.add_argument("--qualify-chord", action="store_true", help="Require the intentionally unsafe chord to pass")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    execute(args.probe, args.out, args.label, args.qualify_chord)
