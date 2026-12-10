#!/usr/bin/env python3
"""R18 native one-coupon membrane/bending discrimination."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics
import sys

PATH = Path(__file__).resolve().parent
PARENT = "d9ca34a99f48439dc70bff4aaa0cc6f66bfaaa48"
CHECKPOINT = "349c948ca518607024e07851ae6459be3775014b"
BLOBS = {
    "coupon.py": "81b891ae25d61068afca8ad6f563786e24a615e0",
    "coupon_directional.py": "4df5a38581e4e3cb1594a3c5255deb935e85725e",
    "screen.py": "7ce72b04fa1088b698ed7bcbc81fbbe8815486b9",
}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


for filename, expected in BLOBS.items():
    data = (PATH / filename).read_bytes()
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    need(blob == expected, f"source blob mismatch: {filename}")

sys.path.insert(0, str(PATH))
import bpy
import coupon_directional as source

NX, NZ = 7, 9
FRAMES = 240
TAIL = 30
K = 0.085
STEP = 0.20
LOADS = {"zero": (0., 0., 0.), "axial": (0., 0., -4.),
         "oblique": (0., .3, -4.), "mirror": (0., -.3, -4.)}
SETTINGS = {
    "baseline": (1., 1.), "membrane-": (1. - STEP, 1.), "membrane+": (1. + STEP, 1.),
    "bend-": (1., 1. - STEP), "bend+": (1., 1. + STEP),
}


def mean_row(points, j):
    return [statistics.mean(p[axis] for p in points[NX*j:NX*(j+1)]) for axis in (1, 2)]


def run(setting, load, repeat, clamp_rows=2):
    membrane, bend = SETTINGS[setting]
    source.geometry_controls(NX, NZ, "alternating")
    verts, faces, top_row = source.fixture(NX, NZ, "alternating")
    pins = list(range(NX * (NZ - clamp_rows), NX * NZ))
    need(pins[-NX:] == top_row, "coupon support")
    gravity = LOADS[load]
    scene = source.c.fresh(gravity, FRAMES)
    need(math.dist(scene.gravity, gravity) < 1e-6 and scene.use_gravity, "gravity readback")
    obj = source.c.mesh_object("NativeR18Coupon", verts, faces)
    edges = source.c.structural_edges(faces)
    need(len(verts) == 63 and len(faces) == 96 and len(edges) == 158, "mesh census")
    vertical = [(a, b) for a, b in edges if b - a == NX and a < pins[0]]
    rest = math.fsum(math.dist(verts[a], verts[b]) for a, b in vertical)
    group = obj.vertex_groups.new(name="ExactTopClamp")
    group.add(pins, 1., "REPLACE")

    mod = source.c.cloth(obj, 10, False, 0., False, FRAMES)
    cloth = mod.settings
    cloth.vertex_group_mass = group.name
    cloth.mass = source.mass(NX, NZ, "inverse_axial")
    cloth.air_damping = 5.
    targets = {"tension_stiffness": 15*K*membrane, "compression_stiffness": 15*K*membrane,
               "shear_stiffness": 5*K*membrane, "bending_stiffness": .3*K*bend,
               "mass": source.mass(NX, NZ, "inverse_axial"), "air_damping": 5.}
    for key, value in targets.items():
        setattr(cloth, key, value)
    native = {key: getattr(cloth, key) for key in targets}
    need(all(abs(native[key] - value) < 1e-6 for key, value in targets.items())
         and cloth.vertex_group_mass == group.name, "native settings readback")
    need(cloth.quality == 10 and cloth.effector_weights.gravity == 1
         and not mod.collision_settings.use_self_collision, "native solver controls")

    tail, max_pin, max_displacement = [], 0., 0.
    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        points = source.c.eval_points(obj)
        max_pin = max(max_pin, *(math.dist(points[i], verts[i]) for i in pins))
        max_displacement = max(max_displacement, *(math.dist(x, y) for x, y in zip(points, verts)))
        if frame == 1:
            need(max_displacement < 1e-6, "nonrest start")
        if frame > FRAMES - 2*TAIL:
            edge = math.fsum(math.dist(points[a], points[b]) for a, b in vertical) / rest - 1
            yh, zh = mean_row(points, NZ - clamp_rows)
            yl, zl = mean_row(points, NZ - clamp_rows - 1)
            angle = math.atan2(yl - yh, zh - zl)
            projected = source.response(points, verts, NX, NZ)[0]
            tail.append([frame, edge, angle, projected])

    need(max_pin <= 1e-5, "pin drift")
    need(len(tail) == 2*TAIL, "tail frame census")
    if load == "zero":
        need(max_displacement < 1e-5, "zero-load rest")
    return dict(setting=setting, load=load, repeat=repeat, rows_clamped=clamp_rows,
                native=native, bending_model=cloth.bending_model, max_pin_m=max_pin,
                max_displacement_m=max_displacement, tail=tail)


def hypot_singular(rows):
    (a, b), (c, d) = rows
    p, q = math.hypot(a + d, c - b), math.hypot(a - d, c + b)
    largest = (p + q) / 2
    smallest = abs(a*d - b*c) / largest if largest else 0.
    return [largest, smallest]


def readings(cases):
    index = {}
    for case in cases:
        key = case["setting"], case["load"]
        index.setdefault(key, []).append(case["tail"])
    out = {}
    for pair, data in index.items():
        pool = list(itertools.chain.from_iterable(tail[-TAIL:] for tail in data))
        summary = []
        for field in (1, 2, 3):
            center = statistics.mean(row[field] for row in pool)
            repeats = [statistics.mean(row[field] for row in tail[-TAIL:]) for tail in data]
            all_tail = [row[field] for tail in data for row in tail]
            summary.append(dict(center=center, repeat_span=max(repeats) - min(repeats),
                                observed_envelope=max(abs(value - center) for value in all_tail),
                                prior_to_final_shift=max(abs(statistics.mean(row[field] for row in tail[:TAIL])
                                                             - statistics.mean(row[field] for row in tail[TAIL:]))
                                                         for tail in data)))
        out[pair] = summary
    return out


def evaluate(cases):
    stats = readings(cases)
    gauges = (("axial", 0), ("oblique", 1))
    refs = [(stats["baseline", load][field]["center"] - stats["baseline", "zero"][field]["center"])
            for load, field in gauges]
    need(all(ref > 0 for ref in refs), "excitation sign")
    matrix, bound, unscaled = [], [], []
    for (load, field), reference in zip(gauges, refs):
        row, error, raw = [], [], []
        for parameter in ("membrane", "bend"):
            plus, minus = [stats[parameter + sign, load][field] for sign in ("+", "-")]
            slope = (plus["center"] - minus["center"]) / (2*STEP)
            raw.append(slope)
            row.append(slope / reference)
            error.append((plus["observed_envelope"] + minus["observed_envelope"])
                         / (2*STEP*reference))
        matrix.append(row)
        bound.append(error)
        unscaled.append(raw)
    singular = hypot_singular(matrix)
    envelope = math.hypot(*itertools.chain.from_iterable(bound))
    repeat_axial = hypot_singular([matrix[0], matrix[0]])
    mirror = stats["baseline", "mirror"][1]["center"]
    forward = stats["baseline", "oblique"][1]["center"]
    mirror_error = abs(forward + mirror)
    mirror_limit = (stats["baseline", "oblique"][1]["observed_envelope"]
                    + stats["baseline", "mirror"][1]["observed_envelope"] + 1e-7)
    need(mirror < 0 and mirror_error <= mirror_limit, "opposite load direction control")
    return dict(baseline_deltas=refs, normalized_jacobian=matrix, raw_jacobian=unscaled,
                singular_values=singular, entrywise_observed_envelope=bound,
                frobenius_envelope=envelope, sigma_min_over_envelope=singular[-1]/envelope
                if envelope else None, discrimination=singular[-1] > envelope,
                repeated_axial_negative_singular_values=repeat_axial, mirror_angle_rad=mirror,
                mirror_error_rad=mirror_error, mirror_limit_rad=mirror_limit,
                case_statistics={f"{setting}/{load}": values for (setting, load), values in stats.items()})


def main():
    need(bpy.app.version_string.startswith("5.2.5"), "pinned native version")
    cases = []
    for repeat in (1, 2):
        schedule = [("baseline", "zero"), *itertools.product(SETTINGS, ("axial", "oblique"))]
        if repeat == 2:
            schedule.reverse()
        for setting, load in schedule:
            cases.append(run(setting, load, repeat))
    cases.append(run("baseline", "mirror", 1))
    need(len(cases) == 23, "treatment census")
    evidence = evaluate(cases)
    old_support = run("baseline", "oblique", 1, clamp_rows=1)
    output = dict(blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
                  coupon_parent=PARENT, preceding_checkpoint=CHECKPOINT, source_blobs=BLOBS,
                  nx=NX, nz=NZ, frames=FRAMES, last_frames_per_window=TAIL, step=STEP, fixed_k=K,
                  cases=cases, result=evidence, one_row_oblique_control=old_support)
    (PATH / "receipt.json").write_text(json.dumps(output, sort_keys=True, indent=2, allow_nan=False) + "\n")
    del evidence["case_statistics"]
    print(json.dumps(evidence, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
