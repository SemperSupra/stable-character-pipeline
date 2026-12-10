"""Whole-interval signed gaps for the original authored plantar witness pairs."""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as Q
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import bpy


CHECKPOINT = "eaf520836f7d7c074a854ec18bfb9ec8fa06152d"
MOTION_BLOB = "9dd630fd7112a16317342203cb1749be0bf2dc38"
AUDITOR_BLOB = "b013966751634efdd82ee93b3af290b6bba129cf"
MODEL_SHA = "e19c81ee94d5e88524bdcdf0ce4ae8d08d5de4ab62b0bdb37a41d76fb239b5ee"
FRAMES = tuple(range(1, 6))


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_module(path, blob, name):
    payload = path.read_bytes()
    need(hashlib.sha1(f"blob {len(payload)}".encode() + bytes([0]) + payload).hexdigest() == blob,
         f"unexpected pinned source {name}")
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def read_exact(path):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == MODEL_SHA, "unexpected separately retained stored-key model")
    encoded = json.loads(raw)
    return {
        label: {key: [Q(v) for v in rows] if key == "weights"
                else [tuple(map(Q, row)) for row in rows] if key in ("base", "posed")
                else [list(map(Q, row)) for row in rows]
                for key, rows in obj.items()}
        for label, obj in encoded.items()
    }


def admit(models, metadata):
    need(set(models) == set(metadata) == {"skin_l", "shoe_l", "skin_r", "shoe_r"}, "incomplete stored object models")
    for label, state in models.items():
        count = len(metadata[label]["ids"])
        need(set(state) == {"base", "posed", "translations", "weights"}, f"incomplete key model {label}")
        need(len(state["translations"]) == 3 and all(len(axis) == len(FRAMES) for axis in state["translations"])
             and len(state["weights"]) == len(FRAMES), f"incomplete key sequence {label}")
        need(len(state["base"]) == len(state["posed"]) == count, f"incomplete vertex model {label}")
        for base, posed in zip(state["base"], state["posed"], strict=True):
            need(len(base) == len(posed) == 3 and base[:2] == posed[:2], f"shape changes XY {label}")
    for side in ("l", "r"):
        skin, shoe = models[f"skin_{side}"], models[f"shoe_{side}"]
        need(skin["translations"][:2] == shoe["translations"][:2], f"unproved relative XY trajectory {side}")


def describe(value):
    return "clear" if value > 0 else "overlap" if value < 0 else "touch"


def oriented_pairs(reference):
    bindings = {}
    for entry in reference["truth"]:
        side = entry["side"]
        pair = entry["skin_vertex"], entry["shoe_face"]
        need(bindings.setdefault(side, pair) == pair, f"witness index changes over time {side}")
    need(set(bindings) == {"l", "r"}, "missing side")
    return bindings


def heights(state, index):
    basis, pose = state["base"][index][2], state["posed"][index][2]
    return [basis + weight * (pose - basis) + offset
            for weight, offset in zip(state["weights"], state["translations"][2], strict=True)]


def side_knots(models, metadata, side, pair, auditor):
    vi, fi = pair
    skin, shoe = models[f"skin_{side}"], models[f"shoe_{side}"]
    face = metadata[f"shoe_{side}"]["faces"][fi]
    # Source has one exact common XY translation and identity linear transforms.
    # Shared XY cancels, leaving the constant local projected barycentric weights.
    _, bary = auditor.projected_gap(skin["base"][vi], [shoe["base"][i] for i in face])
    shoe_z = [heights(shoe, i) for i in face]
    gaps = [p - sum(w * z for w, z in zip(bary, plane, strict=True))
            for p, plane in zip(heights(skin, vi), zip(*shoe_z, strict=True), strict=True)]
    return face, bary, gaps


def events_for_curve(gaps):
    need(len(gaps) == len(FRAMES), "incomplete exact signed gap keys")
    intervals, events = [], []
    for i, (start, end) in enumerate(zip(gaps[:-1], gaps[1:], strict=True)):
        lo, hi = FRAMES[i:i + 2]
        include_right = i == len(gaps) - 2
        need(start != 0 or end != 0, "zero plateau is outside the isolated-event model")
        roots = []
        if start == 0:
            previous_sign = describe(gaps[i - 1]) if i else None
            next_sign = describe(end)
            kind = "boundary_touch" if previous_sign is None else "tangency" if previous_sign == next_sign else "crossing"
            roots.append((Q(lo), kind, previous_sign, next_sign))
        if start * end < 0:
            roots.append((Q(lo) - start / (end - start), "crossing", describe(start), describe(end)))
        if end == 0 and include_right:
            roots.append((Q(hi), "boundary_touch", describe(start), None))
        for frame, kind, before, after in roots:
            need(lo <= frame < hi or (include_right and frame == hi), "event outside its owned interval")
            events.append(dict(frame=str(frame), elapsed_seconds=str((frame - 1) / 24),
                               owner=[lo, hi], owner_includes_right=include_right, kind=kind,
                               before=before, after=after))
        intervals.append(dict(frames=[lo, hi], include_right=include_right, gap_at_left_m=str(start),
                              gap_slope_m_per_frame=str(end - start), gap_at_right_limit_m=str(end),
                              owned_zeros=[str(row[0]) for row in roots]))
    need(len({event["frame"] for event in events}) == len(events), "duplicate zero event")
    return intervals, events


def reject(callback, message):
    try:
        callback()
    except (ValueError, RuntimeError) as error:
        need(message in str(error), f"unexpected negative rejection: {error}")
        return dict(status="unknown", reason=str(error))
    raise ValueError(f"unsupported control was admitted: {message}")


def controls(motion, auditor, footwear, models, reference, bindings, right_mid_gap):
    metadata = reference["objects"]
    different_xy = deepcopy(models)
    different_xy["skin_l"]["translations"][0][2] += Q(1, 2)
    relative = reject(lambda: admit(different_xy, metadata), "unproved relative XY trajectory")
    vi, fi = bindings["l"]
    frame = Q(3)
    shifted = motion.ideal(different_xy["skin_l"], frame)[1][vi]
    shoe_world = motion.ideal(different_xy["shoe_l"], frame)[1]
    triangle = [shoe_world[i] for i in metadata["shoe_l"]["faces"][fi]]
    support = reject(lambda: auditor.projected_gap(shifted, triangle), "not interior")

    shape_xy = deepcopy(models)
    point = shape_xy["skin_l"]["posed"][vi]
    shape_xy["skin_l"]["posed"][vi] = (point[0] + Q(1, 8), point[1], point[2])
    shape = reject(lambda: admit(shape_xy, metadata), "shape changes XY")
    incomplete = deepcopy(models)
    incomplete["shoe_l"]["translations"][2].pop()
    missing = reject(lambda: admit(incomplete, metadata), "incomplete key sequence")

    # Alter one stored channel in memory only, retaining the original key pairs.
    # Lift the intermediate shoe Z enough to reverse the scalar plantar gap.
    obj = bpy.context.scene.objects["shoe_r"]
    curve = next(c for c in footwear.animation_curves(obj) if c.data_path == "location" and c.array_index == 2)
    keys = curve.keyframe_points
    authored = [(Q(k.co.x), Q(k.co.y)) for k in keys]
    first, last = keys[2], keys[3]
    left, right = authored[2][1], authored[3][1]
    first.interpolation = "BEZIER"
    first.handle_right_type = "FREE"
    last.handle_left_type = "FREE"
    first.handle_right = (3.25, float(left + (right - left) / 4 + Q(1, 64)))
    last.handle_left = (3.75, float(right - (right - left) / 4 + Q(1, 64)))
    curve.update()
    need([(Q(k.co.x), Q(k.co.y)) for k in keys] == authored, "nonlinear control changed stored endpoints")
    mid_z = Q(curve.evaluate(3.5))
    ideal_z = (left + right) / 2
    impostor_gap = right_mid_gap - (mid_z - ideal_z)
    need(right_mid_gap > 0 and impostor_gap < 0, "nonlinear endpoint-matched impostor did not reverse the gap")
    nonlinear = reject(lambda: motion.model(footwear, obj), "nonlinear Action interpolation")
    nonlinear.update(identical_stored_keys=True, measured_channel_frame="7/2",
                     ideal_plantar_gap_m=str(right_mid_gap), impostor_plantar_gap_m=str(impostor_gap))

    _, tangency = events_for_curve(list(map(Q, (1, 0, 1, 1, 1))))
    need(len(tangency) == 1 and tangency[0]["kind"] == "tangency" and tangency[0]["owner"] == [2, 3],
         "tangency knot ownership")
    _, endpoints = events_for_curve(list(map(Q, (0, 1, 1, 1, 0))))
    need([event["frame"] for event in endpoints] == ["1", "5"] and
         all(event["kind"] == "boundary_touch" for event in endpoints), "endpoint ownership controls")
    plateau = reject(lambda: events_for_curve(list(map(Q, (1, 0, 0, 1, 1)))), "zero plateau")
    return dict(relative_xy=relative, lost_projected_support=support, xy_shape=shape, missing_data=missing,
                endpoint_only_nonlinear=nonlinear, synthetic_tangency=tangency,
                synthetic_boundary_touches=endpoints, zero_plateau=plateau)


def analyze(args):
    sys.dont_write_bytecode = True
    motion = load_module(args.motion.resolve(), MOTION_BLOB, "pinned_motion")
    auditor = load_module(args.auditor.resolve(), AUDITOR_BLOB, "pinned_footwear_auditor")
    reopened, poses_sha = auditor.load(args.poses)
    independent = auditor.audit(reopened)

    # Reopen the original source scene and independently check the contract on
    # every stored Action/shape curve. The bare model JSON has endpoints only.
    footwear, reference = motion.load_reference(args.scene, args.poses)
    need(motion.sha(args.poses) == poses_sha, "evaluated receipt changed during scene validation")
    scene = bpy.context.scene
    need((scene.render.fps, scene.render.fps_base, scene.render.frame_map_old, scene.render.frame_map_new)
         == (24, 1., 100, 100), "unexpected source clock")
    metadata = reference["objects"]
    stored = read_exact(args.model)
    fresh = {name: motion.model(footwear, scene.objects[name]) for name in metadata}
    need(fresh == stored, "reopened source keys differ from independently retained model")
    admit(stored, metadata)
    bindings = oriented_pairs(reference)
    results, samples = {}, []
    unsafe_dupes = []
    for side, pair in bindings.items():
        face, bary, gaps = side_knots(stored, metadata, side, pair, auditor)
        intervals, events = events_for_curve(gaps)
        results[side] = dict(skin_vertex=pair[0], shoe_face=pair[1], shoe_face_vertices=face,
                             barycentric=list(map(str, bary)), key_gap_m=list(map(str, gaps)),
                             intervals=intervals, zero_events=events)
        for i in range(1, len(FRAMES) - 1):
            if gaps[i] == 0:
                unsafe_dupes.append(dict(side=side, frame=FRAMES[i], falsely_counted_in=2, correct_count=1))
        for observed in (row for row in independent["witnesses"] if row["side"] == side):
            t = 1 + Q(observed["tick"], 2)
            segment = min(3, int(t) - 1)
            lv, rv = gaps[segment:segment + 2]
            gap = lv + (rv - lv) * (t - FRAMES[segment])
            ideal_point = motion.ideal(stored[f"skin_{side}"], t)[1][pair[0]]
            ideal_shoe = motion.ideal(stored[f"shoe_{side}"], t)[1]
            pointwise_gap, pointwise_bary = auditor.projected_gap(ideal_point, [ideal_shoe[i] for i in face])
            need(gap == pointwise_gap and bary == pointwise_bary, "exact authored function failed pointwise replay")
            need(describe(gap) == observed["kind"] and gap == Q(observed["signed_gap_m"]),
                 "authored gap differs from independently evaluated sampled witness")
            samples.append(dict(side=side, frame=str(t), gap_m=str(gap), observed_kind=observed["kind"]))

    need(len(samples) == 18 and len(unsafe_dupes) == 2, "sample or unsafe ownership census")
    need({row["frame"] for row in results["l"]["zero_events"]} == {"2", "7/2"}
         and {row["frame"] for row in results["r"]["zero_events"]} == {"3/2", "4"},
         "unexpected original zero events")
    right_mid = next(Q(row["gap_m"]) for row in samples if row["side"] == "r" and row["frame"] == "7/2")
    counterexample = controls(motion, auditor, footwear, stored, reference, bindings, right_mid)
    need(all(e["kind"] == "crossing" for row in results.values() for e in row["zero_events"]),
         "authentic gap curves differ from expected crossing cohort")

    report = dict(checkpoint=CHECKPOINT, motion_blob=MOTION_BLOB, auditor_blob=AUDITOR_BLOB,
                  model_sha256=MODEL_SHA, poses_sha256=poses_sha, blend_sha256=motion.sha(args.scene),
                  blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
                  fixed_xy_vertices_checked=sum(len(state["base"]) for state in stored.values()),
                  shared_xy_key_comparisons=2 * 2 * len(FRAMES), authored_intervals=8,
                  interval_owner="left-closed/right-open, final right endpoint included",
                  authored_witnesses=results, independently_checked_samples=samples,
                  sampled_label_counts=Counter(row["observed_kind"] for row in samples),
                  unsafe_duplicate_endpoint_events=unsafe_dupes, controls=counterexample,
                  native_between_measured_observations_status="unknown", native_cloth_status="unknown")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json.dumps(report, indent=2, sort_keys=True, allow_nan=False).encode() + bytes([10]))
    print(json.dumps({side: results[side]["zero_events"] for side in results}, sort_keys=True))
    if args.qualify_endpoint_only:
        need(not unsafe_dupes and counterexample["endpoint_only_nonlinear"]["status"] != "unknown",
             "endpoint-only qualification admits a nonlinear gap reversal and double-counts interior knots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--motion", type=Path, required=True)
    parser.add_argument("--auditor", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-endpoint-only", action="store_true", help="Run the intended unsafe RED gate")
    analyze(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
