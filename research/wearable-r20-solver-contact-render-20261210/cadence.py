"""Measure fresh native sleeve states at equal nominal solver timesteps."""
from itertools import combinations
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import bpy


ROOT = Path(__file__).resolve().parent
CHECKPOINT = "b957b79c81eae3d7a00e633f43a7bc6a32eb7271"
R19_SUMMARY_SHA = "7cd7eb3cf30c59f0deeeae851319aa96284f64d3d75d61f9c1430ce74a944678"
R19_POSITIONS_SHA = "887df00d010a6f387c12334140d946453b78e238e2586a99e1a72dac94b4f6c4"
VERTICES = {"OriginalAnimatedBodyCylinder": 32, "OriginalClothSleeve": 64}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_pinned_json(path, expected, need):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == expected, f"source receipt digest {path.name}")
    return json.loads(raw)


def count_timestamps(states, period, need):
    for name in VERTICES:
        need(set(states[name]) == set(range(0, 285, period)), f"timestamp denominator {name}")
        need(all(len(state[0]) == VERTICES[name] for state in states[name].values()),
             f"vertex denominator {name}")


def main(label):
    clock = load_module("clock_cadence", ROOT / "clock_cadence.py")
    r18 = clock.r18
    need = r18.need
    need(bpy.app.version_string == "5.2.5 LTS" and bpy.app.build_hash.decode() == "5f2fd03c4701",
         "pinned Blender version and build")
    git_blobs = {
        "r19_clock": clock.git_blob(ROOT / "clock.py"),
        "r18_betweenframes": clock.git_blob(Path(r18.__file__)),
        "r11_anchor": clock.git_blob(r18.DRIVER),
    }
    need(git_blobs == dict(r19_clock="540776518d23f2fa35f780106eb65ad51773b6be",
                           r18_betweenframes=clock.R18_BLOB, r11_anchor=clock.R11_BLOB),
         "published source blob pins")
    old_summary = load_pinned_json(ROOT / "clock-final-summary.json", R19_SUMMARY_SHA, need)
    old_raw = load_pinned_json(ROOT / "clock-final-positions.json", R19_POSITIONS_SHA, need)
    driver = load_module("r11_original", r18.DRIVER)
    r3, git_blobs["r3_sleeve"] = driver.load_parent()

    configurations = {
        "24_q8": (1, 1.0, 8, False),
        "48_q4": (2, 0.5, 4, False),
        "96_q2": (4, 0.25, 2, False),
        "48_q8": (2, 0.5, 8, False),
        "96_q8": (4, 0.25, 8, False),
        "96_q2_reverse": (4, 0.25, 2, True),
    }
    controls = {24: "base", 48: "two_x", 96: "four_x"}
    native, details, diagnostics = {}, {}, {}
    for key, (factor, speed, quality, reverse) in configurations.items():
        native[key], details[key], diagnostics[key] = clock.clock_run(
            r3, factor, speed, reverse, quality=quality
        )
        count_timestamps(native[key], 4 // factor, need)
        detail = details[key]
        old = old_summary["cold_native_integer_controls"][controls[24 * factor]]
        reference_clock = old["clock"] | {"quality": quality}
        cache_before, cache_after = detail["cache_before"], detail["cache_after"]
        expected_frames = 1 + 71 * factor
        need(detail["clock"] == reference_clock, f"physical clock or fixture settings drift in {key}")
        need(json.loads(clock.json_bytes(detail["shape_events"])) == old["shape_events"]
             and detail["shape_curve_max_vs_unretimed_model_times"] == 0.0,
             f"body shape keys or sampled driver drift in {key}")
        expected_cache = {"baked": False, "disk_cache": False, "first": 1,
                          "last": expected_frames, "step": 1}
        for cache in (cache_before, cache_after):
            need(all(cache[field] == value for field, value in expected_cache.items()),
                 f"cache mode or extent drift in {key}")
        need(not cache_after["outdated"], f"native cache outdated in {key}")
        need(detail["solver_status_counts"] == {"SUCCESS": expected_frames - 1},
             f"native solver status census in {key}")
        model = detail["solver_units"]
        need(model["frame_time_sum"] == 71.0 and model["dt_float32"] == speed / quality
             and model["steps_per_advance_source_model"] == quality
             and model["steps_source_model"] == 71 * factor * quality,
             f"nominal source solver clock in {key}")

    prior = load_pinned_json(ROOT / "betweenframes-final.json", clock.PREVIOUS_SHA256, need)
    for name in VERTICES:
        expected = prior["objects"][name]["indexed_mesh"]["topology_sha256"]
        for key, states in native.items():
            topology = states[name][0][1]
            need(hashlib.sha256(repr(topology).encode()).hexdigest() == expected,
                 f"indexed topology differs from the original in {key}/{name}")

    retained = {}
    for fps, original_name in controls.items():
        key = f"r19_{fps}_q7"
        period = 96 // fps
        retained[key] = {}
        for name in VERTICES:
            topology = native["24_q8"][name][0][1]
            retained[key][name] = {
                int(tick): (points, topology)
                for tick, points in old_raw["positions"][original_name][name].items()
            }
        count_timestamps(retained[key], period, need)

    combined = native | retained
    pairs = {}
    comparisons = {}

    def compare(first, second, cohort="all", offset=None):
        ticks = sorted(set(combined[first][r18.CLOTH]) & set(combined[second][r18.CLOTH]))
        if offset is not None:
            ticks = [tick for tick in ticks if tick % 4 == offset]
        metrics = clock.compare_runs(combined[first], combined[second], ticks)
        need(metrics[r18.BODY]["maximum_m"] <= clock.BODY_TOL_M, f"evaluated body drift {first}/{second}")
        label = f"{first}_vs_{second}_{cohort}"
        pairs[label] = dict(first=first, second=second, quarter_ticks=ticks)
        comparisons[label] = metrics

    series = (
        ("24_q8", "48_q4", "96_q2"),
        ("24_q8", "48_q8", "96_q8"),
        ("r19_24_q7", "r19_48_q7", "r19_96_q7"),
    )
    for variants in series:
        for first, second in combinations(variants, 2):
            compare(first, second)
            if first.startswith(("48_", "r19_48_")):
                compare(first, second, "original_integers", 0)
                compare(first, second, "original_midpoints", 2)
    for first, second in zip(series[0], series[2], strict=True):
        compare(first, second)
    for first, second in zip(series[1][1:], series[2][1:], strict=True):
        compare(first, second)
    for first, second in zip(series[0][1:], series[1][1:], strict=True):
        compare(first, second)
    compare("96_q2", "96_q2_reverse")

    for name in VERTICES:
        for left, right in zip(native["96_q2"][name].values(),
                               native["96_q2_reverse"][name].values(), strict=True):
            need(r18.packed_positions(left[0]) == r18.packed_positions(right[0]),
                 f"fresh reverse-observation repeat changed {name}")
        original = r18.packed_positions(retained["r19_24_q7"][name][0][0])
        need(all(r18.packed_positions(states[name][0][0]) == original for states in native.values()),
             f"initial retained state changed {name}")

    raw = {
        "quarter_tick_mapping": "original_frame = 1 + quarter_tick / 4",
        "positions": {key: {name: {tick: state[0] for tick, state in states[name].items()}
                            for name in VERTICES}
                      for key, states in native.items()},
        "indexed_topology": {name: native["24_q8"][name][0][1] for name in VERTICES},
        "solver_diagnostics": diagnostics,
    }
    raw_bytes = clock.json_bytes(raw)
    (ROOT / f"{label}-positions.json").write_bytes(raw_bytes)
    summary = dict(
        checkpoint=CHECKPOINT, source_git_blobs=git_blobs,
        r19_summary_sha256=R19_SUMMARY_SHA, r19_positions_sha256=R19_POSITIONS_SHA,
        r18_receipt_sha256=clock.PREVIOUS_SHA256, blender=bpy.app.version_string,
        build_hash=bpy.app.build_hash.decode(), raw_positions_sha256=hashlib.sha256(raw_bytes).hexdigest(),
        tracks=details, pairs=pairs, comparisons=comparisons,
    )
    (ROOT / f"{label}-summary.json").write_bytes(clock.json_bytes(summary))
    print("R20_NATIVE_CADENCE", label)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) != 1:
        raise RuntimeError("Usage: -- OUTPUT_LABEL")
    main(args[0])
