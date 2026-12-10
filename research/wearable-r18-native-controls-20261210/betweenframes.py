"""Compare evaluated public R11 cylinder/sleeve geometry at integer and subframes."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys

import bpy


ROOT = Path(__file__).resolve().parent
DRIVER = ROOT / "research/garment-r11-native-body-anchor-20261210/native_body_anchor.py"
BODY = "OriginalAnimatedBodyCylinder"
CLOTH = "OriginalClothSleeve"
OBJECTS = (BODY, CLOTH)
FRAMES = range(1, 73)
QUARTERS = (.25, .5, .75)


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def snapshot(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        coords = [tuple(evaluated.matrix_world @ vertex.co) for vertex in mesh.vertices]
        edges = [tuple(edge.vertices) for edge in mesh.edges]
        faces = [tuple(face.vertices) for face in mesh.polygons]
    finally:
        evaluated.to_mesh_clear()
    need(all(math.isfinite(x) for vertex in coords for x in vertex), "nonfinite world-space coordinate")
    topology = (len(coords), edges, faces)
    return coords, topology


def sample_scene(snapshots, frame, subframe):
    scene = bpy.context.scene
    scene.frame_set(frame, subframe=subframe)
    bpy.context.view_layer.update()
    need(
        scene.frame_current == frame
        and scene.frame_subframe == subframe
        and scene.frame_current_final == frame + subframe,
        f"unexpected scene clock {(scene.frame_current, scene.frame_subframe, scene.frame_current_final)}",
    )
    for name in OBJECTS:
        snapshots[name][frame, subframe] = snapshot(bpy.data.objects[name])


def live_run(driver, r3, offsets):
    samples = {name: {} for name in OBJECTS}
    source_sampled = r3.sampled

    def sampled(obj):
        scene = bpy.context.scene
        frame = scene.frame_current
        need(scene.frame_subframe == 0.0 and scene.frame_current_final == frame, "source integer clock changed")
        state = snapshot(obj)
        samples[obj.name][frame, 0.0] = state
        if obj.name == BODY and frame < FRAMES[-1]:
            for offset in offsets:
                sample_scene(samples, frame, offset)
        return state[0]

    try:
        r3.sampled = sampled
        metrics = driver.test_case(r3, 16, True, True)
    finally:
        r3.sampled = source_sampled
    return samples, metrics


def bake_and_read():
    cloth = bpy.data.objects[CLOTH]
    cache = cloth.modifiers["ClothSolver"].point_cache
    prior = dict(is_baked=cache.is_baked, info=cache.info, step=cache.frame_step)
    with bpy.context.temp_override(object=cloth, active_object=cloth, point_cache=cache):
        outcome = bpy.ops.ptcache.bake_from_cache()
    need(outcome == {"FINISHED"} and cache.is_baked, f"cache freeze failed {outcome}, {cache.info}")
    baked = dict(is_baked=cache.is_baked, info=cache.info, step=cache.frame_step)
    samples = {name: {} for name in OBJECTS}
    for frame in FRAMES:
        sample_scene(samples, frame, 0.0)
        if frame < FRAMES[-1]:
            for offset in QUARTERS:
                sample_scene(samples, frame, offset)
    return samples, {"before_bake": prior, "after_bake": baked, "after_read_still_baked": cache.is_baked}


def packed_positions(coords):
    return b"".join(struct.pack("<ddd", *point) for point in coords)


def digest(samples, keys):
    hash_state = hashlib.sha256()
    for key in keys:
        hash_state.update(struct.pack("<id", *key))
        hash_state.update(packed_positions(samples[key][0]))
    return hash_state.hexdigest()


def distance(a, b):
    return [math.dist(x, y) for x, y in zip(a, b, strict=True)]


def compare(baseline, candidate, keys):
    matched = list(keys)
    residuals = [distance(baseline[key][0], candidate[key][0]) for key in matched]
    return {
        "samples": len(matched),
        "discrepant_samples": sum(any(row) for row in residuals),
        "vertex_comparisons": sum(map(len, residuals)),
        "first_discrepant_time": next((key for key, row in zip(matched, residuals) if any(row)), None),
        "differing_vertex_positions": sum(sum(delta != 0.0 for delta in row) for row in residuals),
        "max_residual_m": max(map(max, residuals)),
        "positions_sha256": digest(candidate, matched),
    }


def interpolation(samples, baseline):
    by_offset = {offset: [] for offset in QUARTERS}
    intervals = set()
    for (frame, offset), (positions, _) in samples.items():
        if offset == 0.0:
            continue
        lo = baseline[frame, 0.0][0]
        hi = baseline[frame + 1, 0.0][0]
        affine = [
            tuple(a + offset * (b - a) for a, b in zip(left, right))
            for left, right in zip(lo, hi, strict=True)
        ]
        errors = distance(positions, affine)
        by_offset[offset].append({
            "frame": frame,
            "subframe": offset,
            "vertex_samples": len(errors),
            "sum_squared_residual_m2": sum(x * x for x in errors),
            "max_affine_residual_m": max(errors),
            "max_from_left_m": max(distance(positions, lo)),
            "max_from_right_m": max(distance(positions, hi)),
            "max_endpoint_motion_m": max(distance(lo, hi)),
        })
        intervals.add(frame)
    rows = [row for offset_rows in by_offset.values() for row in offset_rows]
    if not rows:
        return None
    worst = max(rows, key=lambda row: row["max_affine_residual_m"])
    return {
        "intervals": len(intervals),
        "samples": len(rows),
        "vertex_samples": sum(row["vertex_samples"] for row in rows),
        "max_affine_residual_m": worst["max_affine_residual_m"],
        "rms_affine_residual_m": math.sqrt(
            sum(row["sum_squared_residual_m2"] for row in rows) / sum(row["vertex_samples"] for row in rows)
        ),
        "max_from_left_m": max(row["max_from_left_m"] for row in rows),
        "worst_sample_time": (worst["frame"], worst["subframe"]),
        "distinct_from_both_endpoints": sum(
            row["max_from_left_m"] > 0.0 and row["max_from_right_m"] > 0.0 for row in rows
        ),
        "max_affine_by_subframe_m": {
            offset: max(row["max_affine_residual_m"] for row in samples_at_offset)
            for offset, samples_at_offset in by_offset.items() if samples_at_offset
        },
        "max_from_right_m": max(row["max_from_right_m"] for row in rows),
        "stale_left_despite_moving_endpoints": sum(
            row["max_from_left_m"] == 0.0 and row["max_endpoint_motion_m"] > 0.0 for row in rows
        ),
        "numerically_equal_to_affine_at_1e_8": sum(row["max_affine_residual_m"] <= 1e-8 for row in rows),
        "by_offset": by_offset,
    }


def run():
    spec = importlib.util.spec_from_file_location("r11_original", DRIVER)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    r3, r3_blob = driver.load_parent()
    original_log = (ROOT / "original-first.log").read_text()
    original_json = original_log.split("R11_NATIVE_ANATOMY_GARMENT_RECEIPT_BEGIN", 1)[1].splitlines()[1]
    frozen_integer, baseline_metrics = live_run(driver, r3, ())
    baked_samples, bake_status = bake_and_read()
    full_samples, full_metrics = live_run(driver, r3, QUARTERS)
    half_samples, half_metrics = live_run(driver, r3, (.5,))
    original_case = next(
        case for case in json.loads(original_json)["cases"] if case["hidden"] and case["collision"]
    )
    schedules = {
        "integer_only": frozen_integer,
        "live_quarters": full_samples,
        "live_half_only": half_samples,
        "baked_quarters": baked_samples,
    }
    result = {
        "source_r3_git_blob": r3_blob,
        "driver_sha256": hashlib.sha256(DRIVER.read_bytes()).hexdigest(),
        "blender": bpy.app.version_string,
        "build_hash": bpy.app.build_hash.decode(),
        "bake_status": bake_status,
        "source_metrics_identical": {
            "integer_only": baseline_metrics == original_case,
            "live_quarters": full_metrics == original_case,
            "live_half_only": half_metrics == original_case,
        },
        "source_integer_metrics": {
            "integer_only": baseline_metrics,
            "live_quarters": full_metrics,
            "live_half_only": half_metrics,
        },
        "objects": {},
    }
    integers = [(frame, 0.0) for frame in FRAMES]
    halves = [(frame, .5) for frame in FRAMES[:-1]]
    all_quarters = [(frame, offset) for frame in FRAMES[:-1] for offset in QUARTERS]
    for name in OBJECTS:
        reference = frozen_integer[name]
        topology = reference[1, 0.0][1]
        result["objects"][name] = {
            "indexed_mesh": dict(
                vertices=topology[0], edges=len(topology[1]), faces=len(topology[2]),
                topology_sha256=hashlib.sha256(repr(topology).encode()).hexdigest(),
            ),
            "schedules": {
                label: dict(
                    topology_disagreements=sum(state[1] != topology for state in group[name].values()),
                    total_evaluated_samples=len(group[name]),
                    integer_comparison=compare(reference, group[name], integers),
                    interpolation_against_frozen_integers=interpolation(group[name], reference),
                    interpolation_against_own_integers=interpolation(group[name], group[name]),
                )
                for label, group in schedules.items()
            },
            "monotone_half_schedule_comparison": compare(full_samples[name], half_samples[name], halves),
            "live_baked_quarter_comparison": compare(full_samples[name], baked_samples[name], all_quarters),
        }

    result["observed_gate"] = {
        label: all(
            item["schedules"][label]["topology_disagreements"] == 0
            and item["schedules"][label]["integer_comparison"]["max_residual_m"] == 0
            for item in result["objects"].values()
        )
        for label in schedules
    }
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    target = ROOT / args[0] if args else ROOT / "betweenframes.json"
    target.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10))
    print(f"R18_BETWEENFRAMES_RECEIPT {target}")

    need(result["source_metrics_identical"]["integer_only"], "integer-only instrumentation changed source receipt")
    need(result["observed_gate"]["baked_quarters"], "baked playback changed integer coordinates or topology")
    need(
        all(
            item["topology_disagreements"] == 0
            for obj in result["objects"].values() for item in obj["schedules"].values()
        ),
        "indexed topology changed",
    )
    need(
        all(result["objects"][BODY]["schedules"][label]["integer_comparison"]["max_residual_m"] == 0
            for label in schedules)
        and result["objects"][BODY]["live_baked_quarter_comparison"]["max_residual_m"] == 0,
        "moving body reference changed across schedules",
    )
    need(
        result["objects"][BODY]["schedules"]["baked_quarters"]["interpolation_against_own_integers"]["max_from_left_m"] > 0,
        "body animation did not discriminate frozen time",
    )
    need(
        not result["observed_gate"]["live_quarters"]
        and not result["observed_gate"]["live_half_only"]
        and result["objects"][CLOTH]["monotone_half_schedule_comparison"]["max_residual_m"] > 0,
        "live probes failed to expose sleeve schedule dependence",
    )


if __name__ == "__main__":
    run()
