#!/usr/bin/env python3
"""Sample fixed material and fixed-XY support witnesses on one public shoe face."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attachment_shape as motion

fixture = motion.fixture
PIN = "ddd1e210404a8c865dc4256d525d3b85b5f09b63"
MOTION_SHA = "0e60fd31fc65157b808f6b9f82cbf3adddd2ef3cf5c6f9a909676eda1497650f"
CASES = {**motion.CASES, "frozen_both": (False, False)}
SHOE = "shoe_l"
FACE = 21
MATERIAL = (1/2, 1/4, 1/4)
EDGE = (1/1024, 1/2, 1/2 - 1/1024)
ON_FACE_GUARD = 1e-8
IDENTITY_GUARD = 1e-6


def mix(vertices, weights):
    return [math.fsum(w * v[k] for w, v in zip(weights, vertices)) for k in range(3)]


def subtract(a, b):
    return [x-y for x, y in zip(a, b)]


def dot(a, b):
    return math.fsum(x*y for x, y in zip(a, b))


def area_vector(vertices):
    a, b = [subtract(v, vertices[0]) for v in vertices[1:]]
    return [a[i]*b[j] - a[j]*b[i] for i, j in ((1, 2), (2, 0), (0, 1))]


def sample_witnesses(record, face, scaling):
    source_ids = []
    triangles = []
    for sample in record["samples"]:
        geometry = sample["objects"][SHOE]
        fixture.need(geometry["faces"][FACE] == face, "declared support face ordering")
        source_ids.append([geometry["ids"][i] for i in face])
        triangles.append([geometry["world"][i] for i in face])
    fixture.need(all(ids == [2015, 2019, 2018] for ids in source_ids),
                 "support triangle original IDs")
    probe = mix(triangles[0], MATERIAL)[:2]
    edge_probe = mix(triangles[0], EDGE)[:2]
    rows = []
    for sample, triangle, ids in zip(record["samples"], triangles, source_ids):
        t = sample["tick"]/motion.TICKS
        bary = fixture.barycentric(probe, triangle)
        edge_bary = fixture.barycentric(edge_probe, triangle)
        fixture.need(min(bary) > .05, "main probe must stay inside fixed chart")
        material = mix(triangle, MATERIAL)
        spatial = mix(triangle, bary)
        fixture.need(math.dist(spatial[:2], probe) < 1e-14, "vertical reprojection closure")
        normal = area_vector(triangle)
        fixture.need(normal[2] > 1e-4, "upward nondegenerate projected support")
        unit = [v/math.hypot(*normal) for v in normal]
        relative = subtract(material, spatial)
        normal_component = dot(relative, unit)
        tangential = [d - normal_component*n for d, n in zip(relative, unit)]
        fixture.need(abs(normal_component) < 1e-14, "same-plane tangent separation")
        expected_xy = [t * d * (probe[k] - record["anchor"][k]) if scaling else 0.
                       for k, d in enumerate(motion.D_SCALE[:2])]
        inverse_xy = [record["anchor"][k] + (probe[k] - record["anchor"][k])
                      / (1. + (t*d if scaling else 0.))
                      for k, d in enumerate(motion.D_SCALE[:2])]
        reference_bary = fixture.barycentric(inverse_xy, triangles[0])
        xy_error = math.dist(expected_xy, relative[:2])
        bary_error = math.dist(reference_bary, bary)
        fixture.need(xy_error < 5e-8 and bary_error < 5e-6, "affine XY independent check")
        rows.append(dict(tick=sample["tick"], frame=sample["frame"], ids=ids,
                         evaluated_toe_mix=sample["objects"][SHOE]["shape"],
                         world_triangle_m=triangle, material_m=material, reprojection_m=spatial,
                         reprojection_weights=bary, tangential_m=tangential,
                         separation_m=math.hypot(*tangential), normal_residual_m=normal_component,
                         reference_xy_residual_m=xy_error, reference_bary_residual=bary_error,
                         edge_weights=edge_bary, edge_status=(
                             "SUPPORTED" if min(edge_bary) > ON_FACE_GUARD
                             else "UNKNOWN_OUTSIDE_OR_BOUNDARY")))
    return dict(prescribed_probe_xy_m=probe, edge_probe_xy_m=edge_probe, samples=rows)


def summarize(cases):
    for case in cases.values():
        for key in ("prescribed_probe_xy_m", "edge_probe_xy_m"):
            fixture.need(case[key] == cases["both"][key], "common probes across controls")
    both = cases["both"]["samples"]
    first_false = next(row for row in both if row["separation_m"] > IDENTITY_GUARD)
    first_unknown = next(row for row in both if row["edge_status"] != "SUPPORTED")
    fixture.need(both[0]["edge_status"] == "SUPPORTED" and first_false["tick"] > 0
                 and first_unknown["tick"] > 0, "observed adverse controls")
    peaks = {}
    for case, (scale, shape) in CASES.items():
        rows = cases[case]["samples"]
        peak = max(rows, key=lambda row: row["separation_m"])
        fixture.need((peak["separation_m"] > 1e-3) if scale
                     else (peak["separation_m"] < 1e-12), "frozen scale control")
        fixture.need(all(row["edge_status"] == "SUPPORTED" for row in rows) == (not scale),
                     "frozen scale retains near-edge support")
        peaks[case] = dict(tick=peak["tick"], separation_m=peak["separation_m"],
                           tangential_m=peak["tangential_m"],
                           min_main_weight=min(min(row["reprojection_weights"]) for row in rows),
                           max_normal_residual_m=max(abs(row["normal_residual_m"]) for row in rows),
                           max_reference_xy_residual_m=max(row["reference_xy_residual_m"]
                                                           for row in rows),
                           max_reference_bary_residual=max(row["reference_bary_residual"]
                                                           for row in rows))
    z_deformation = abs(both[-1]["reprojection_m"][2]
                        - cases["attachment_only"]["samples"][-1]["reprojection_m"][2])
    fixture.need(z_deformation > 1e-4, "shape genuinely changed the reprojected surface")
    first_false = {key: first_false[key] for key in
                   ("tick", "frame", "ids", "reprojection_weights", "separation_m")}
    first_unknown = {key: first_unknown[key] for key in
                     ("tick", "frame", "ids", "edge_weights", "edge_status")}
    return dict(peaks=peaks, first_false_identity=first_false, first_edge_unknown=first_unknown,
                both_vs_attachment_only_final_support_height_m=z_deformation,
                identity_guard_m=IDENTITY_GUARD, chart_weight_guard=ON_FACE_GUARD)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=("write", "reopen"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    fixture.need(motion.sha(Path(motion.__file__)) == MOTION_SHA
                 and motion.sha(Path(fixture.__file__)) == motion.FIXTURE_SHA,
                 "pinned public parents")
    fixture.need(tuple(bpy.app.version) == (5, 2, 5)
                 and bpy.app.build_hash.decode() == fixture.BUILD, "pinned Blender version")
    out = args.out_dir.resolve(strict=True)
    spec = {name: fixture.mesh_spec(name) for name in motion.NAMES}
    face = list(spec[SHOE]["faces"][FACE])
    fixture.need(spec[SHOE]["regions"][FACE] == "plantar", "authored plantar triangle")
    cases, files = {}, {}
    for case, conditions in CASES.items():
        path = out / (case + ".blend")
        if args.phase == "write":
            fixture.need(not path.exists(), "fresh output: " + str(path))
            motion.author(spec, *conditions)
        else:
            fixture.need(bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
                         == {"FINISHED"}, "reopen " + case)
        native = motion.inspect(spec, *conditions)
        cases[case] = sample_witnesses(native, face, conditions[0])
        if args.phase == "write":
            bpy.context.scene.frame_set(motion.FRAME)
            bpy.context.preferences.filepaths.save_version = 0
            fixture.need(bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False)
                         == {"FINISHED"}, "save " + case)
        files[case] = motion.sha(path)
    record = dict(public_pin=PIN, source_sha256=MOTION_SHA, fixture_sha256=motion.FIXTURE_SHA,
                  blender_build=fixture.BUILD, face=FACE, ordered_face_indices=face,
                  frozen_material_weights=MATERIAL, edge_start_weights=EDGE,
                  blend_sha256=files, cases=cases, summary=summarize(cases))
    out_json = out / (args.phase + ".json")
    fixture.write_json(out_json, record)
    if args.phase == "reopen":
        fixture.need(out_json.read_bytes() == (out / "write.json").read_bytes(),
                     "independent reopen receipt parity")
    print(json.dumps(record["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
