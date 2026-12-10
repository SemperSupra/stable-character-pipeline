#!/usr/bin/env python3
"""Compare endpoint-matched interpolation schedules in evaluated public footwear."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attachment_shape as motion

fixture = motion.fixture
PIN = "89e230a6cc8c33a434cb166ef1212a0bcc379544"
MOTION_SHA = "0e60fd31fc65157b808f6b9f82cbf3adddd2ef3cf5c6f9a909676eda1497650f"
SKIN, SHOE = motion.NAMES
FRAME = motion.FRAME
TICKS = 32
SHAPE_TOLERANCE = 2e-6
WORLD_TOLERANCE = 1e-7
CASES = {
    "linear": (.75, None),
    "equivalent_bezier": (.75, (.5 + .25 / 3, .5 + .5 / 3)),
    "overshooting_bezier": (.75, (1., 1.)),
    "constant": (.5, None),
    "hidden_excursion": (.5, (.875, .875)),
}


def json_bytes(record):
    return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def author(spec, end, handles):
    motion.author(spec, False, False)
    keys = bpy.data.objects[SHOE].data.shape_keys
    curve, = fixture.animation_curves(keys)
    first, last = curve.keyframe_points
    last.co.y = end
    if handles is not None:
        first.interpolation = last.interpolation = "BEZIER"
        first.handle_right_type = last.handle_left_type = "FREE"
        first.handle_right = (FRAME + 1 / 3, handles[0])
        last.handle_left = (FRAME + 2 / 3, handles[1])
    curve.update()
    bpy.context.scene.frame_set(FRAME)


def cubic(a, b, c, d, u):
    v = 1. - u
    return a*v**3 + 3*b*v*v*u + 3*c*v*u*u + d*u**3


def expected_mix(tick, end, handles):
    # The declared ideal cubic has 1/3 and 2/3 normalized time controls,
    # so Bernstein's affine precision makes its time coordinate equal u.
    u = tick / TICKS
    if handles is None:
        return .5 + (end - .5) * u
    return cubic(.5, *handles, end, u)


def signature(obj, end, handles):
    curve, = fixture.animation_curves(obj.data.shape_keys)
    first, last = curve.keyframe_points
    fixture.need(curve.data_path == 'key_blocks["ToeFlex"].value' and curve.array_index == 0
                 and not curve.modifiers, "exact unmodified shape curve")
    fixture.need(tuple(first.co) == (FRAME, .5) and tuple(last.co) == (FRAME + 1, end),
                 "identical endpoint keys for this comparison")
    result = {"keys": [list(first.co), list(last.co)], "interpolation": first.interpolation}
    if handles is None:
        fixture.need(first.interpolation == last.interpolation == "LINEAR", "linear control")
    else:
        fixture.need(first.interpolation == last.interpolation == "BEZIER"
                     and first.handle_right_type == last.handle_left_type == "FREE",
                     "explicit free Bezier handles")
        got = (list(first.handle_right), list(last.handle_left))
        wanted = ((FRAME + 1 / 3, handles[0]), (FRAME + 2 / 3, handles[1]))
        fixture.need(max(math.dist(a, b) for a, b in zip(got, wanted)) < 3e-7,
                     "exact declared controls within stored float precision")
        result["handles"] = got
    return result


def inspect(spec, end, handles):
    scene = bpy.context.scene
    root = bpy.data.objects[motion.ROOT]
    objects = {name: bpy.data.objects[name] for name in motion.NAMES}
    fixture.need(scene.render.fps == 24 and tuple(sorted(o.name for o in scene.objects))
                 == tuple(sorted((*motion.NAMES, motion.ROOT))), "scene census and frame rate")
    anchor = list(root.location)
    fixture.need(anchor == [-.0949999988079071 - 2/1024, 10/1024, 4/1024],
                 "original left shoe root")
    fixture.need(motion.animation_signature(root) == [
        ["scale", i, [[FRAME, 1., "LINEAR"], [FRAME + 1, 1., "LINEAR"]]]
        for i in range(3)
    ], "frozen attachment curve")
    signatures = {SKIN: signature(objects[SKIN], .5, None),
                  SHOE: signature(objects[SHOE], end, handles)}
    source = {}
    for name, obj in objects.items():
        fixture.need(obj.parent == root and obj.animation_data is None
                     and obj.matrix_parent_inverse.is_identity,
                     "common attachment and constant child offset")
        keys = obj.data.shape_keys.key_blocks
        source[name] = dict(offset=list(obj.location),
                            basis=[list(point.co) for point in keys["Basis"].data],
                            toe=[list(point.co) for point in keys["ToeFlex"].data])
    samples = []
    for tick in range(TICKS + 1):
        scene.frame_set(FRAME + (tick == TICKS), subframe=0. if tick == TICKS else tick/TICKS)
        graph = bpy.context.evaluated_depsgraph_get()
        fixture.need(scene.frame_current_final == FRAME + tick / TICKS, "exact sample time")
        fixture.need(list(root.evaluated_get(graph).scale) == [1., 1., 1.],
                     "identity scale at sample")
        row = dict(tick=tick, frame=scene.frame_current_final, objects={})
        for name, obj in objects.items():
            evaluated = obj.evaluated_get(graph)
            mix = evaluated.data.shape_keys.key_blocks["ToeFlex"].value
            reference_mix = expected_mix(tick, end, handles) if name == SHOE else .5
            fixture.need(abs(mix - reference_mix) < SHAPE_TOLERANCE, "ideal cubic mix oracle")
            mesh = evaluated.to_mesh()
            try:
                ids = [point.value for point in mesh.attributes["original_point_id"].data]
                faces = [tuple(poly.vertices) for poly in mesh.polygons]
                fixture.need(ids == spec[name]["ids"] and len(set(ids)) == len(mesh.vertices)
                             and faces == spec[name]["faces"], "evaluated IDs and topology: " + name)
                world = [list(evaluated.matrix_world @ vertex.co) for vertex in mesh.vertices]
            finally:
                evaluated.to_mesh_clear()
            authored = source[name]
            expected_world = [
                [anchor[k] + authored["offset"][k] + basis[k]
                 + reference_mix * (toe[k] - basis[k]) for k in range(3)]
                for basis, toe in zip(authored["basis"], authored["toe"])
            ]
            max_error = max(math.dist(a, b) for a, b in zip(expected_world, world))
            fixture.need(max_error < WORLD_TOLERANCE, "ideal cubic world position oracle")
            row["objects"][name] = dict(world_m=world, mix=mix, ideal_mix=reference_mix,
                                        max_world_residual_m=max_error)
        samples.append(row)
    return dict(curves=signatures, source=source, samples=samples)


def compare(cases, candidate, baseline, ids):
    left, right = cases[candidate]["samples"], cases[baseline]["samples"]
    fixture.need(cases[candidate]["source"] == cases[baseline]["source"], "same authored geometry")
    fixture.need(all(a["objects"][SKIN] == b["objects"][SKIN] for a, b in zip(left, right)),
                 "stationary skin control matches exactly")
    fixture.need(all(left[i]["objects"][SHOE] == right[i]["objects"][SHOE] for i in (0, TICKS)),
                 "readback shows exact endpoint parity")
    observations = []
    for a, b in zip(left, right):
        positions_a, positions_b = [row["objects"][SHOE]["world_m"] for row in (a, b)]
        for source_id, u, v in zip(ids, positions_a, positions_b):
            observations.append(dict(frame=a["frame"], source_id=source_id,
                                     departure_xyz_m=[x-y for x, y in zip(u, v)],
                                     departure_norm_m=math.dist(u, v)))
    return dict(peak=max(observations, key=lambda row: row["departure_norm_m"]),
                first_over_guard=next((row for row in observations
                                       if row["departure_norm_m"] > WORLD_TOLERANCE), None))


def summarize(cases, spec):
    controls = {
        name: compare(cases, name, control, spec[SHOE]["ids"])
        for name, control in (("equivalent_bezier", "linear"),
                              ("overshooting_bezier", "linear"),
                              ("hidden_excursion", "constant"))
    }
    fixture.need(controls["equivalent_bezier"]["first_over_guard"] is None,
                 "equivalent Bernstein handles retain sampled world path")
    for name in ("overshooting_bezier", "hidden_excursion"):
        fixture.need(controls[name]["peak"]["departure_norm_m"] > 1e-4,
                     "matched endpoints must conceal a measured departure")
    over = cases["overshooting_bezier"]["samples"]
    peak = max(over, key=lambda row: row["objects"][SHOE]["mix"])
    peak_mix = peak["objects"][SHOE]["mix"]
    fixture.need(peak_mix > CASES["overshooting_bezier"][0], "actual endpoint-range overshoot")
    numbers = [obj for case in cases.values() for row in case["samples"]
               for obj in row["objects"].values()]
    return dict(comparisons=controls, overshoot_peak_mix=peak_mix, overshoot_peak_frame=peak["frame"],
                max_shape_residual=max(abs(row["mix"] - row["ideal_mix"]) for row in numbers),
                max_world_residual_m=max(row["max_world_residual_m"] for row in numbers),
                ordered_vertex_reads=sum(len(row["world_m"]) for row in numbers),
                world_guard_m=WORLD_TOLERANCE, shape_guard=SHAPE_TOLERANCE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=("write", "reopen", "negative"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    fixture.need(motion.sha(Path(motion.__file__)) == MOTION_SHA
                 and motion.sha(Path(fixture.__file__)) == motion.FIXTURE_SHA,
                 "pinned source parents")
    fixture.need(tuple(bpy.app.version) == (5, 2, 5)
                 and bpy.app.build_hash.decode() == fixture.BUILD, "pinned Blender version")
    out = args.out_dir.resolve(strict=True)
    spec = {name: fixture.mesh_spec(name) for name in motion.NAMES}
    cases, files = {}, {}
    for name, (end, handles) in CASES.items():
        path = out / (name + ".blend")
        if args.phase == "write":
            fixture.need(not path.exists(), "fresh output: " + str(path))
            author(spec, end, handles)
        else:
            fixture.need(bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
                         == {"FINISHED"}, "reopen " + name)
        cases[name] = inspect(spec, end, handles)
        if args.phase == "write":
            bpy.context.scene.frame_set(FRAME)
            bpy.context.preferences.filepaths.save_version = 0
            fixture.need(bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False)
                         == {"FINISHED"}, "save " + name)
        files[name] = motion.sha(path)
    record = dict(public_pin=PIN, source_sha256=MOTION_SHA, fixture_sha256=motion.FIXTURE_SHA,
                  blender_build=fixture.BUILD, blend_sha256=files, cases=cases,
                  summary=summarize(cases, spec))
    payload = json_bytes(record)
    (out / (args.phase + ".json")).write_bytes(payload)
    if args.phase != "write":
        fixture.need(payload == (out / "write.json").read_bytes(),
                     "independent process reopened receipt parity")
    print(json.dumps(record["summary"], sort_keys=True))
    print("numeric_sha256=" + hashlib.sha256(json_bytes(
        {key: value for key, value in record.items() if key != "blend_sha256"}
    )).hexdigest())
    if args.phase == "negative":
        fixture.need(record["summary"]["comparisons"]["hidden_excursion"]["first_over_guard"] is None,
                     "intentional RED: endpoint equality does not imply trajectory equality")


if __name__ == "__main__":
    main()
