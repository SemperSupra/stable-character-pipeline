"""Fresh integer-only promotion from R18 playback to R19 clock experiments."""
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from bpy_extras.anim_utils import animdata_get_channelbag_for_assigned_slot




ROOT = Path(__file__).resolve().parent
spec_r18 = importlib.util.spec_from_file_location("betweenframes_r18", ROOT / "betweenframes_r18.py")
r18 = importlib.util.module_from_spec(spec_r18)
spec_r18.loader.exec_module(r18)
R18_BLOB = "9cb6ea760fa0bbf2968c9f13c9c9720111b926a6"
R11_BLOB = "270492a3e65e09878630c0e019624e3874294b16"
PREVIOUS_SHA256 = "98ad4afe940dfa493f13379b51226d6824aba1d2bb20e3fa768ef5f276b58627"
MODEL_QUARTERS = range(285)
SHARED = list(range(0, 285, 4))
OFF_KEYS = [tick for tick in MODEL_QUARTERS if tick % 4]
BODY_TOL_M = 1e-7


class FixtureReady(Exception):
    """Stop the public fixture driver immediately before its first frame advance."""


class StagingScene:
    def frame_set(self, frame):
        r18.need(frame == 1, "unexpected first advancement in original fixture")
        raise FixtureReady


def git_blob(path):
    raw = path.read_bytes()
    return hashlib.sha1(f"blob {len(raw)}".encode() + bytes([0]) + raw).hexdigest()


def source_fixture(r3):
    original_fresh = r3.fresh

    def staged_fresh():
        original_fresh()
        return StagingScene()

    r3.fresh = staged_fresh
    try:
        r3.run(16, .14, True)
    except FixtureReady:
        return bpy.context.scene, bpy.data.objects[r18.BODY], bpy.data.objects[r18.CLOTH]
    finally:
        r3.fresh = original_fresh
    raise RuntimeError("original fixture never reached its frame loop")


def body_curve(body):
    animation = body.data.shape_keys.animation_data
    channelbag = animdata_get_channelbag_for_assigned_slot(animation)
    return channelbag.fcurves.find('key_blocks["ExpandedBody"].value')


def retime(curve, factor):
    def xmap(pair):
        return 1 + factor * (pair[0] - 1), pair[1]

    keys = curve.keyframe_points
    saved = [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right)) for k in keys]
    for key, (point, left, right) in zip(keys, saved, strict=True):
        key.handle_left_type = "FREE"
        key.handle_right_type = "FREE"
        key.co = xmap(point)
        key.handle_left = xmap(left)
        key.handle_right = xmap(right)
    curve.update()


def cache_info(cache):
    return dict(info=cache.info, baked=cache.is_baked, outdated=cache.is_outdated,
                disk_cache=cache.use_disk_cache, step=cache.frame_step,
                first=cache.frame_start, last=cache.frame_end)


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def solver_loop_model(speed, quality, advances):
    # Source semantics for a consecutive untimed-cache tick with frame mapping 1:1.
    dt = f32(f32(1 / quality) * speed)
    step = 0.0
    count = 0
    while step < speed:
        step = f32(step + dt)
        count += 1
        r18.need(count <= quality + 2, "unexpected float32 step model")
    return dict(frame_time=speed, dt_float32=dt, steps_per_advance_source_model=count,
                frame_time_sum=advances * speed, steps_source_model=advances * count)


def clock_run(r3, factor, speed, reverse_observation=False):
    scene, body, cloth = source_fixture(r3)
    curve = body_curve(body)
    starting_values = [(float(key.co.x), float(key.co.y)) for key in curve.keyframe_points]
    r18.need(starting_values == [(1., 0.), (36., 1.), (72., 0.)], "original R11 collider events")
    scene.render.fps *= factor
    scene.frame_end = 1 + factor * (r18.FRAMES[-1] - 1)
    modifier = cloth.modifiers["ClothSolver"]
    cache = modifier.point_cache
    cache.frame_end = scene.frame_end
    modifier.settings.time_scale = speed
    modeling_clock = dict(
        fps=scene.render.fps, fps_base=scene.render.fps_base,
        frame_mapping=[scene.render.frame_map_old, scene.render.frame_map_new],
        first=scene.frame_start, last=scene.frame_end,
        quality=modifier.settings.quality, time_scale=modifier.settings.time_scale,
        condition=dict(mass=modifier.settings.mass, tension=modifier.settings.tension_stiffness,
                       compression=modifier.settings.compression_stiffness,
                       shear=modifier.settings.shear_stiffness,
                       bending=modifier.settings.bending_stiffness,
                       pin_group=modifier.settings.vertex_group_mass,
                       collision=modifier.collision_settings.use_collision,
                       collision_distance=modifier.collision_settings.distance_min,
                       collision_quality=modifier.collision_settings.collision_quality),
    )
    modeling_clock["duration_s_at_render_clock"] = (
        (scene.frame_end - scene.frame_start) * scene.render.fps_base / scene.render.fps
    )
    r18.need(modeling_clock["frame_mapping"] == [100, 100], "unaligned frame map")
    r18.need(modeling_clock["quality"] == 7 and modeling_clock["time_scale"] == speed, "solver settings readback")
    before = cache_info(cache)
    r18.need(not before["baked"] and not before["disk_cache"] and (not before["info"] or before["info"].startswith("0 frames")),
             f"fixture cache not fresh {before}")

    original_curve = [curve.evaluate(1 + tick / factor) for tick in range(scene.frame_end)]
    unretimed_peak_at_high_clock = curve.evaluate(1 + factor * (36 - 1))
    if factor != 1:
        retime(curve, factor)
        body.data.shape_keys.animation_data.action.update_tag()
        body.data.shape_keys.update_tag()

    tracks = {name: {} for name in r18.OBJECTS}
    shapes = {}
    diagnostics = {}
    activation = []
    order = reversed(r18.OBJECTS) if reverse_observation else r18.OBJECTS
    objects = [bpy.data.objects[name] for name in order]
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        r18.need(scene.frame_subframe == 0.0 and scene.frame_current_final == frame,
                 f"noninteger advancing clock {frame}")
        quarter_tick = (4 // factor) * (frame - 1)
        for obj in objects:
            positions, topology = r18.snapshot(obj)
            shapes.setdefault(obj.name, topology)
            r18.need(topology == shapes[obj.name], f"indexed topology changed {obj.name} at {frame}")
            tracks[obj.name][quarter_tick] = positions
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph_body = body.evaluated_get(depsgraph)
        activation.append(float(depsgraph_body.data.shape_keys.key_blocks["ExpandedBody"].value))
        solver = cloth.evaluated_get(depsgraph).modifiers["ClothSolver"].solver_result
        if solver is not None:
            diagnostics[quarter_tick] = dict(
                status=sorted(solver.status), max_error=solver.max_error,
                max_iterations=solver.max_iterations, min_iterations=solver.min_iterations,
            )
    after = cache_info(cache)
    r18.need(after["info"].startswith(f"{scene.frame_end} frames") and not after["baked"],
             f"fresh live cache is incomplete {after}")
    r18.need(set(diagnostics) == set(tracks[r18.CLOTH]) - {0}, "missing evaluated solver tick receipts")
    snapshots = {
        name: {key: (positions, shapes[name]) for key, positions in tracks[name].items()}
        for name in r18.OBJECTS
    }
    details = dict(
        clock=modeling_clock, solver_units=solver_loop_model(speed, modifier.settings.quality, scene.frame_end - 1),
        cache_before=before, cache_after=after,
        solver_diagnostic_ticks=len(diagnostics),
        solver_status_counts=Counter("+".join(v["status"]) for v in diagnostics.values()),
        max_solver_reported_error=max(v["max_error"] for v in diagnostics.values()),
        max_solver_reported_iterations=max(v["max_iterations"] for v in diagnostics.values()),
        shape_curve_max_vs_unretimed_model_times=max(abs(a - b) for a, b in zip(original_curve, activation, strict=True)),
        shape_events=dict(source=starting_values, executed=[tuple(key.co) for key in curve.keyframe_points],
                          actual_values=[activation[(frame - 1) * factor] for frame in (1, 36, 72)],
                          value_if_unretimed_at_mapped_peak=unretimed_peak_at_high_clock),
    )
    return snapshots, details, diagnostics


def r18_model_ticks(samples):
    return {
        name: {round(4 * (frame + subframe - 1)): state
               for (frame, subframe), state in samples[name].items()}
        for name in r18.OBJECTS
    }


def affine_baseline(samples):
    tracks = {name: {} for name in r18.OBJECTS}
    for name in r18.OBJECTS:
        for tick in MODEL_QUARTERS:
            lo, offset = divmod(tick, 4)
            first, topology = samples[name][4 * lo]
            if not offset:
                tracks[name][tick] = (first, topology)
                continue
            last = samples[name][4 * (lo + 1)][0]
            line = [tuple(a + (offset / 4) * (b - a) for a, b in zip(v, w))
                    for v, w in zip(first, last, strict=True)]
            tracks[name][tick] = (line, topology)
    return tracks


def comparison(a, b, ticks):
    outcomes = []
    for tick in ticks:
        a_positions, a_topology = a[tick]
        b_positions, b_topology = b[tick]
        r18.need(a_topology == b_topology, f"indexed topology mismatch at model quarter {tick}")
        outcomes.append((tick, [math.dist(x, y) for x, y in zip(a_positions, b_positions, strict=True)]))
    worst_tick, peak_row = max(outcomes, key=lambda outcome: max(outcome[1]))
    count = sum(len(row) for _, row in outcomes)
    return dict(
        samples=len(ticks), vertex_comparisons=count, changed_samples=sum(any(row) for _, row in outcomes),
        maximum_m=max(peak_row), worst_model_quarter=worst_tick,
        worst_original_frame=1 + worst_tick / 4,
        rms_m=math.sqrt(sum(sum(d * d for d in row) for _, row in outcomes) / count),
        mean_of_sample_maxima_m=sum(max(row) for _, row in outcomes) / len(ticks),
    )


def compare_runs(a, b, ticks):
    return {name: comparison(a[name], b[name], ticks) for name in r18.OBJECTS}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + chr(10)).encode()


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    label = args[0] if args else "clock"
    strict_negative = len(args) == 2 and args[1] == "qualify-fps-only"
    r18.need(git_blob(Path(r18.__file__)) == R18_BLOB and git_blob(r18.DRIVER) == R11_BLOB, "source pin")
    previous = (ROOT / "betweenframes-final.json").read_bytes()
    r18.need(hashlib.sha256(previous).hexdigest() == PREVIOUS_SHA256, "R18 receipt pin")

    spec = importlib.util.spec_from_file_location("r11_original", r18.DRIVER)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    r3, r3_blob = driver.load_parent()
    original, source_receipt = r18.live_run(driver, r3, ())
    playback, freeze = r18.bake_and_read()
    original_log = (ROOT / "original-verified.log").read_text()
    original_output = original_log.split("R11_NATIVE_ANATOMY_GARMENT_RECEIPT_BEGIN", 1)[1].splitlines()[1]
    pinned_metrics = next(case for case in json.loads(original_output)["cases"] if case["hidden"] and case["collision"])
    r18.need(pinned_metrics == source_receipt, "pinned driver integer receipt changed")
    old_receipt = json.loads(previous)
    for name in r18.OBJECTS:
        old_hash = old_receipt["objects"][name]["schedules"]["integer_only"]["integer_comparison"]["positions_sha256"]
        r18.need(r18.digest(original[name], [(frame, 0.) for frame in r18.FRAMES]) == old_hash,
                 "R18 integer position digest changed")

    configurations = {
        "base": (1, 1., False),
        "two_x": (2, .5, False),
        "four_x": (4, .25, False),
        "four_x_repeat_reverse_reads": (4, .25, True),
        "fps_only_negative": (4, 1., False),
    }
    tracks = {"original": r18_model_ticks(original), "frozen_playback": r18_model_ticks(playback)}
    tracks["base_affine"] = affine_baseline(tracks["original"])
    details = {}
    diagnostics = {}
    for key, (factor, speed, reverse_reads) in configurations.items():
        tracks[key], details[key], diagnostics[key] = clock_run(r3, factor, speed, reverse_reads)

    midpoint_ticks = list(range(2, 285, 4))
    comparisons = dict(
        base_vs_original=compare_runs(tracks["base"], tracks["original"], SHARED),
        playback_vs_original_integers=compare_runs(tracks["frozen_playback"], tracks["original"], SHARED),
        four_repeat=compare_runs(tracks["four_x"], tracks["four_x_repeat_reverse_reads"], list(MODEL_QUARTERS)),
        four_vs_base_integers=compare_runs(tracks["four_x"], tracks["base"], SHARED),
        four_vs_frozen_off_keys=compare_runs(tracks["four_x"], tracks["frozen_playback"], OFF_KEYS),
        four_vs_affine_off_keys=compare_runs(tracks["four_x"], tracks["base_affine"], OFF_KEYS),
        four_vs_two_at_shared_base=compare_runs(tracks["four_x"], tracks["two_x"], SHARED),
        four_vs_two_at_midpoints=compare_runs(tracks["four_x"], tracks["two_x"], midpoint_ticks),
        fps_only_vs_four=compare_runs(tracks["fps_only_negative"], tracks["four_x"], list(MODEL_QUARTERS)),
        two_vs_base_integers=compare_runs(tracks["two_x"], tracks["base"], SHARED),
        two_vs_frozen_midpoints=compare_runs(tracks["two_x"], tracks["frozen_playback"], midpoint_ticks),
    )
    comparisons["four_vs_frozen_by_offset"] = {
        str(quarter / 4): compare_runs(
            tracks["four_x"], tracks["frozen_playback"], [tick for tick in OFF_KEYS if tick % 4 == quarter]
        )
        for quarter in (1, 2, 3)
    }
    raw = {
        "quarter_tick_mapping": "original_frame = 1 + quarter_tick / 4",
        "positions": {run: {name: {tick: s[0] for tick, s in samples.items()}
                            for name, samples in group.items()}
                      for run, group in tracks.items()},
        "solver_diagnostics": diagnostics,
    }
    raw_bytes = json_bytes(raw)
    (ROOT / (label + "-positions.json")).write_bytes(raw_bytes)
    result = dict(
        source_r18_git_blob=R18_BLOB, source_r11_git_blob=R11_BLOB, source_r3_git_blob=r3_blob,
        pinned_r18_receipt_sha256=PREVIOUS_SHA256,
        blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
        cold_native_integer_controls=details, freeze=freeze,
        raw_positions_sha256=hashlib.sha256(raw_bytes).hexdigest(),
        comparisons=comparisons,
    )
    (ROOT / (label + "-summary.json")).write_bytes(json_bytes(result))
    print("R19_HIGHER_CLOCK_RECEIPT", label)

    base = details["base"]
    for key, detail in details.items():
        r18.need(detail["clock"]["duration_s_at_render_clock"] == base["clock"]["duration_s_at_render_clock"],
                 f"duration changed in {key}")
        r18.need(detail["clock"]["condition"] == base["clock"]["condition"], f"material changed in {key}")
        r18.need(detail["shape_events"]["actual_values"] == [0., 1., 0.], f"collider event failed in {key}")
        r18.need(set(detail["solver_status_counts"]) == {"SUCCESS"}, f"solver-reported failure in {key}")
        if key != "fps_only_negative":
            r18.need(detail["solver_units"]["frame_time_sum"] == base["solver_units"]["frame_time_sum"],
                     f"internal clock mismatch {key}")
    for tag in ("base_vs_original", "playback_vs_original_integers", "four_repeat"):
        r18.need(all(metric["maximum_m"] == 0. for metric in comparisons[tag].values()), f"control mismatch: {tag}")
    for tag in ("four_vs_base_integers", "four_vs_frozen_off_keys", "two_vs_frozen_midpoints"):
        r18.need(comparisons[tag][r18.BODY]["maximum_m"] <= BODY_TOL_M, f"body retiming mismatch: {tag}")
    wrong = details["fps_only_negative"]
    r18.need(wrong["solver_units"]["frame_time_sum"] == 4 * base["solver_units"]["frame_time_sum"]
             and wrong["shape_events"]["value_if_unretimed_at_mapped_peak"] == 0.
             and comparisons["fps_only_vs_four"][r18.CLOTH]["maximum_m"] > 0,
             "expected FPS-only and key-retiming negatives did not discriminate")
    if strict_negative:
        r18.need(wrong["solver_units"]["frame_time_sum"] == base["solver_units"]["frame_time_sum"],
                 "FPS-only control fails matched internal solver duration")


if __name__ == "__main__":
    main()
