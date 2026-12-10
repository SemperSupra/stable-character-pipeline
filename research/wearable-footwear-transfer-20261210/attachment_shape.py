#!/usr/bin/env python3
"""Measure a sampled attachment/shape cross term on the public left footwear pair."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import footwear as fixture

PIN = "94944802b2b0602d89b4142286b4cb91c27941be"
FIXTURE_SHA = "687e992a7d6f5538146d7b8a150a19113a449af679ac1609e66f3b6aac258645"
NAMES = ("skin_l", "shoe_l")
CASES = {"both": (True, True), "attachment_only": (True, False),
         "shape_only": (False, True)}
D_SCALE = (1/16, -1/16, 3/16)
FRAME = 4
TICKS = 8
TOL = 1e-7
ROOT = "left_affine_attachment"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(data, owner, prop, values):
    for frame, value in enumerate(values, FRAME):
        setattr(owner, prop, value)
        owner.keyframe_insert(data_path=prop, frame=frame)
    for curve in fixture.animation_curves(data):
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def author(spec, scale, shape):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = FRAME, FRAME + 1
    for name in NAMES:
        fixture.make_object(name, spec[name])
    scene.frame_set(FRAME)
    anchor = bpy.data.objects[NAMES[1]].location.copy()
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    root.location = anchor
    for name in NAMES:
        obj = bpy.data.objects[name]
        offset = obj.location - anchor
        obj.animation_data_clear()
        obj.parent = root
        obj.location = offset
        keys = obj.data.shape_keys
        keys.animation_data_clear()
        key(keys, keys.key_blocks["ToeFlex"], "value", (.5, 1. if shape else .5))
    key(root, root, "scale", ((1., 1., 1.),
                             tuple(1 + d for d in D_SCALE) if scale else (1., 1., 1.)))
    scene.frame_set(FRAME)


def animation_signature(data):
    curves = fixture.animation_curves(data)
    return [[curve.data_path, curve.array_index,
             [[*point.co, point.interpolation] for point in curve.keyframe_points]]
            for curve in curves]


def inspect(spec, moving_scale, moving_shape):
    scene = bpy.context.scene
    root = bpy.data.objects[ROOT]
    fixture.need(scene.render.fps == 24 and tuple(sorted(o.name for o in scene.objects))
                 == tuple(sorted((*NAMES, ROOT))), "scene census and frame rate")
    anchor = list(root.location)
    fixture.need(anchor == [-.0949999988079071 - 2/1024, 10/1024, 4/1024],
                 "original shoe root at frame 4")
    curves = {ROOT: animation_signature(root)}
    source = {}
    for name in NAMES:
        obj = bpy.data.objects[name]
        fixture.need(obj.parent == root and obj.animation_data is None
                     and obj.matrix_parent_inverse.is_identity,
                     "common attachment and constant child offset")
        keys = obj.data.shape_keys
        curves[name] = animation_signature(keys)
        source[name] = {
            "offset": list(obj.location),
            "basis": [list(point.co) for point in keys.key_blocks["Basis"].data],
            "toe": [list(point.co) for point in keys.key_blocks["ToeFlex"].data],
        }
    for name, signature in curves.items():
        expected = [("scale", i, 1., 1 + (d if moving_scale else 0))
                    for i, d in enumerate(D_SCALE)] if name == ROOT else [
                        ('key_blocks["ToeFlex"].value', 0, .5, 1. if moving_shape else .5)]
        fixture.need(signature == [[path, i, [[FRAME, a, "LINEAR"], [FRAME + 1, b, "LINEAR"]]]
                                   for path, i, a, b in expected], "explicit linear keys: " + name)
    samples = []
    for tick in range(TICKS + 1):
        scene.frame_set(FRAME + (tick == TICKS), subframe=0. if tick == TICKS else tick/TICKS)
        graph = bpy.context.evaluated_depsgraph_get()
        sample = {"tick": tick, "frame": scene.frame_current_final, "objects": {}}
        expected_t = tick/TICKS
        fixture.need(sample["frame"] == FRAME + expected_t, "evaluated subframe")
        scale = [1 + (d * expected_t if moving_scale else 0.) for d in D_SCALE]
        fixture.need(list(root.evaluated_get(graph).scale) == scale, "evaluated root scale")
        for name in NAMES:
            obj = bpy.data.objects[name].evaluated_get(graph)
            shape = obj.data.shape_keys.key_blocks["ToeFlex"].value
            fixture.need(shape == .5 + (.5*expected_t if moving_shape else 0.),
                         "evaluated shape mix")
            mesh = obj.to_mesh()
            try:
                ids = [point.value for point in mesh.attributes["original_point_id"].data]
                faces = [list(poly.vertices) for poly in mesh.polygons]
                fixture.need(ids == spec[name]["ids"] and len(set(ids)) == len(mesh.vertices)
                             and faces == [list(face) for face in spec[name]["faces"]],
                             "evaluated ordered source IDs and faces: " + name)
                sample["objects"][name] = {
                    "ids": ids, "faces": faces, "shape": shape,
                    "local": [list(v.co) for v in mesh.vertices],
                    "world": [list(obj.matrix_world @ v.co) for v in mesh.vertices],
                }
            finally:
                obj.to_mesh_clear()
        samples.append(sample)
    return dict(anchor=anchor, curves=curves, source=source, samples=samples)


def summarize(cases):
    peaks = {name: dict(local_residual_m=0., ideal_world_residual_m=0.,
                        measured_chord_m=0., analytic_chord_m=0.,
                        chord_model_residual_m=0.) for name in CASES}
    cross = {}
    peak_cross_residual = 0.
    peak_factorial_residual = 0.
    first_red = None
    both = cases["both"]
    for case, (moving_scale, moving_shape) in CASES.items():
        data = cases[case]
        fixture.need(data["anchor"] == both["anchor"] and data["source"] == both["source"],
                     "identical fixture start state")
        stats = peaks[case]
        for tick, sample in enumerate(data["samples"]):
            t = tick/TICKS
            for name in NAMES:
                row = sample["objects"][name]
                source = data["source"][name]
                start, end = [data["samples"][j]["objects"][name]["world"] for j in (0, TICKS)]
                for i, (basis, toe) in enumerate(zip(source["basis"], source["toe"])):
                    delta = [y - x for x, y in zip(basis, toe)]
                    local = [basis[k] + (.5 + (.5*t if moving_shape else 0.))*delta[k]
                             for k in range(3)]
                    world = [data["anchor"][k] + (1 + (t*D_SCALE[k] if moving_scale else 0.))
                             * (source["offset"][k] + local[k]) for k in range(3)]
                    chord = [row["world"][i][k] - ((1-t)*start[i][k] + t*end[i][k])
                             for k in range(3)]
                    theory = [-t*(1-t)*D_SCALE[k]*delta[k]/2
                              if moving_scale and moving_shape else 0. for k in range(3)]
                    vals = (math.dist(local, row["local"][i]),
                            math.dist(world, row["world"][i]),
                            math.hypot(*chord), math.hypot(*theory), math.dist(chord, theory))
                    for label, value in zip(stats, vals):
                        stats[label] = max(stats[label], value)
                    if case != "both":
                        continue
                    others = [cases[control]["samples"][tick]["objects"][name]["world"][i]
                              for control in ("attachment_only", "shape_only")]
                    fixture.need(start[i] == cases["attachment_only"]["samples"][0]["objects"][name]
                                 ["world"][i] == cases["shape_only"]["samples"][0]["objects"][name]
                                 ["world"][i], "identical evaluated initial state")
                    contrast = [row["world"][i][k] - others[0][k] - others[1][k] + start[i][k]
                                for k in range(3)]
                    expected = [t*t*D_SCALE[k]*delta[k]/2 for k in range(3)]
                    peak_factorial_residual = max(peak_factorial_residual, math.dist(contrast, expected))
                    contrast_end = [end[i][k] - cases["attachment_only"]["samples"][-1]
                                    ["objects"][name]["world"][i][k] - cases["shape_only"]["samples"][-1]
                                    ["objects"][name]["world"][i][k] + start[i][k] for k in range(3)]
                    peak_cross_residual = max(peak_cross_residual, math.dist(
                        chord, [contrast[k] - t*contrast_end[k] for k in range(3)]))
                    hit = dict(object=name, source_id=row["ids"][i], tick=tick,
                               frame=sample["frame"], measured_chord_xyz_m=chord,
                               analytic_chord_xyz_m=theory, measured_norm_m=vals[2],
                               analytic_norm_m=vals[3], measured_factorial_xyz_m=contrast)
                    if name not in cross or vals[2] > cross[name]["measured_norm_m"]:
                        cross[name] = hit
                    if first_red is None and vals[2] > TOL:
                        first_red = hit
    guards = [peaks[case][field] for case in CASES
              for field in ("local_residual_m", "ideal_world_residual_m", "chord_model_residual_m")]
    fixture.need(max(guards + [peak_factorial_residual, peak_cross_residual]) < TOL,
                 "authored-model residual guard")
    fixture.need(first_red and peaks["both"]["measured_chord_m"] > 100*TOL,
                 "zero-cross-term hypothesis must fail")
    return dict(peaks=peaks, worst_by_object=cross, first_zero_cross_term_red=first_red,
                control_guard_m=TOL, peak_factorial_model_residual_m=peak_factorial_residual,
                peak_chord_vs_isolated_controls_residual_m=peak_cross_residual,
                indexed_readbacks=sum(len(sample["objects"][name]["ids"]) for case in cases.values()
                                      for sample in case["samples"] for name in NAMES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=("write", "reopen"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    fixture.need(sha(Path(fixture.__file__)) == FIXTURE_SHA, "public fixture bytes")
    fixture.need(bpy.app.build_hash.decode() == fixture.BUILD
                 and tuple(bpy.app.version) == (5, 2, 5), "pinned Blender build")
    out = args.out_dir.resolve(strict=True)
    spec = {name: fixture.mesh_spec(name) for name in NAMES}
    cases, files = {}, {}
    for case, conditions in CASES.items():
        path = out / (case + ".blend")
        if args.phase == "write":
            fixture.need(not path.exists(), "fresh output: " + str(path))
            author(spec, *conditions)
            cases[case] = inspect(spec, *conditions)
            bpy.context.scene.frame_set(FRAME)
            bpy.context.preferences.filepaths.save_version = 0
            fixture.need(bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False)
                         == {"FINISHED"}, "save " + case)
        else:
            fixture.need(bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
                         == {"FINISHED"}, "reopen " + case)
            cases[case] = inspect(spec, *conditions)
        files[case] = sha(path)
    record = dict(public_pin=PIN, fixture_sha256=FIXTURE_SHA, build=bpy.app.build_hash.decode(),
                  model="sampled authored linear local shape mix and common linear diagonal scale",
                  blend_sha256=files, cases=cases, summary=summarize(cases))
    out_json = out / (args.phase + ".json")
    fixture.write_json(out_json, record)
    if args.phase == "reopen":
        fixture.need(out_json.read_bytes() == (out / "write.json").read_bytes(),
                     "independent process reopened receipt parity")
    print(json.dumps(record["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
