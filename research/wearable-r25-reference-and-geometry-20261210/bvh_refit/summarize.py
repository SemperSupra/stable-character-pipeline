"""Stage pinned R24 C++ kernels and independently verify the R25 result."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys


HERE = Path(__file__).resolve().parent
LAYOUTS = ("coherent", "tile_permutation", "primitive_permutation")
POLICIES = ("cartesian", "rebuild", "refit", "transition")
INTERVALS = ("0-1", "128-129", "140-141", "283-284")
SHAPES = {"sleeve_v-body_f": (64, 32), "body_v-sleeve_f": (32, 96), "ee": (160, 64)}
NATIVE_DIGEST = "972ab2c54b31e13c174aa1ed1d53ebb29080a490c3130dc4241ed00051f1a6d7"
TILES = 16


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage():
    source = (HERE / "swept_filter_r24.cpp").read_bytes()
    marker = b"\nint main(int argc, char** argv) {"
    need(source.count(marker) == 1, "unexpected public R24 entrypoint")
    core, entrypoint = source.split(marker)
    need(entrypoint.rstrip().endswith(b"}"), "malformed public R24 entrypoint")
    (HERE / "swept_filter_r24.inc").write_bytes(core + b"\n")


def converted_id(layout, frame, group, right):
    right_size = SHAPES[group][1]
    tile, local = divmod(right, right_size)
    if frame and layout == "tile_permutation":
        tile = int(f"{tile:04b}"[::-1], 2)
    if frame and layout == "primitive_permutation":
        tile ^= (5 * local + local // 16) % TILES
    return tile * right_size + local


def medians(rows):
    keys = tuple(rows[0])
    result = {key: statistics.median(row[key] for row in rows) for key in keys}
    total = [row["total"] for row in rows]
    return result | {"min": min(total), "max": max(total), "trials": len(rows)}


def verify(label):
    files = {suffix: HERE / f"{label}-{suffix}" for suffix in (
        "native-anchor.txt", "candidate-ids.txt", "controls.txt", "counts.tsv", "timing.tsv"
    )}
    need(digest(files["native-anchor.txt"]) == NATIVE_DIGEST, "native R24 ID anchor")
    groups = {}
    with files["counts.tsv"].open() as stream:
        for record in csv.DictReader(stream, delimiter="\t"):
            key = record.pop("key")
            need(key not in groups, f"duplicate group {key}")
            groups[key] = {name: int(value) for name, value in record.items()}
    keys = {f"{layout}:{interval}:{margin}:{group}"
            for layout in LAYOUTS for interval in INTERVALS for margin in range(3) for group in SHAPES}
    need(set(groups) == keys, "108 comparison groups")

    physical = defaultdict(set)
    stable_ids = defaultdict(set)
    with files["candidate-ids.txt"].open() as stream:
        for ident in stream:
            layout, interval, margin, group, left, right = ident.rstrip("\n").split(":")
            key = f"{layout}:{interval}:{margin}:{group}"
            left, right = int(left), int(right)
            n_left, n_right = SHAPES[group]
            need(key in keys and 0 <= left < TILES * n_left and 0 <= right < TILES * n_right,
                 f"primitive range {ident}")
            need((left, right) not in stable_ids[key], f"duplicate candidate {ident}")
            stable_ids[key].add((left, right))
            canonical = converted_id(layout, INTERVALS.index(interval), group, right)
            need(left // n_left == canonical // n_right, f"candidate crossed physical tiles {ident}")
            physical[key].add((left, canonical))

    total_counts = {}
    for layout in LAYOUTS:
        stages = defaultdict(list)
        for key in keys:
            condition, interval, margin, group = key.split(":")
            if condition != layout:
                continue
            row = groups[key]
            reference = f"coherent:{interval}:{margin}:{group}"
            frame = INTERVALS.index(interval)
            need(row["frame"] == frame and row["queries"] == TILES**2 * SHAPES[group][0] * SHAPES[group][1],
                 f"candidate denominator {key}")
            need(len(stable_ids[key]) == len(physical[key]) == row["hits"]
                 and physical[key] == physical[reference], f"physical ID parity {key}")
            if frame == 0:
                need(row == groups[reference], f"pre-transition count control {key}")
            for policy in POLICIES[1:]:
                need(row["hits"] <= row[f"{policy}_leaves"] <= row["queries"], f"primitive test bounds {key}")
            stages[interval].append(row)
            stages["sequence"].append(row)
        total_counts[layout] = {
            frame: {name: sum(row[name] for row in rows) for name in rows[0] if name != "frame"}
            for frame, rows in stages.items()
        }

    coherent = total_counts["coherent"]["sequence"]
    need((coherent["hits"], coherent["rebuild_nodes"], coherent["rebuild_leaves"]) == (51440, 624672, 129952),
         "published R24 sparse-grid control")
    for interval in INTERVALS[1:]:
        control = total_counts["primitive_permutation"][interval]
        need(control["refit_nodes"] > control["rebuild_nodes"]
             and control["refit_leaves"] > control["rebuild_leaves"], "adverse layout did not degrade refit")

    negative = {}
    for line in files["controls.txt"].read_text().splitlines():
        if "_stale_bounds_misses\t" in line:
            name, count = line.split("\t")
            negative[name] = int(count)
    need(set(negative) == {layout + "_stale_bounds_misses" for layout in LAYOUTS[1:]}
         and all(value > 0 for value in negative.values()), "stale negative controls")

    intervals = defaultdict(dict)
    sequences = defaultdict(dict)
    with files["timing.tsv"].open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            layout, policy = row["layout"], row["policy"]
            frame, sample = int(row["frame"]), int(row["sample"])
            need(layout in LAYOUTS and policy in POLICIES and 0 <= frame < 4 and 0 <= sample < 15,
                 "timing key")
            values = {key.removesuffix("_ns"): int(value) for key, value in row.items() if key.endswith("_ns")}
            interval_time = values.pop("interval")
            sequence_time = values.pop("sequence")
            need(all(v >= 0 for v in values.values()) and sum(values.values()) <= interval_time,
                 "timing stage reconciliation")
            key = (layout, policy, frame)
            need(sample not in intervals[key], "duplicate timing row")
            intervals[key][sample] = values | {"total": interval_time, "sequence": sequence_time}
            if frame == 0:
                sequences[layout, policy][sample] = {"total": sequence_time} | dict.fromkeys(values, 0)
            for name, value in values.items():
                sequences[layout, policy][sample][name] += value
            need(sequences[layout, policy][sample]["total"] == sequence_time, "sequence timestamp drift")

    timing = {}
    for layout in LAYOUTS:
        timing[layout] = {}
        for policy in POLICIES:
            seq = sequences[layout, policy]
            need(len(seq) == 15, f"sequence timing samples {layout}/{policy}")
            phases = {}
            for i, frame in enumerate(INTERVALS):
                samples = intervals[layout, policy, i]
                need(set(samples) == set(seq), f"interval timing samples {layout}/{policy}/{frame}")
                phases[frame] = medians([{k: v for k, v in row.items() if k != "sequence"}
                                        for row in samples.values()])
            for sample, row in seq.items():
                need(sum(intervals[layout, policy, i][sample]["total"] for i in range(4)) <= row["total"],
                     "sequence timing underflow")
            timing[layout][policy] = {"sequence": medians(list(seq.values()))} | phases

    receipt = {
        "candidate_groups": len(keys),
        "candidate_ids": sum(len(ids) for ids in stable_ids.values()),
        "potential_pairs": sum(row["queries"] for row in groups.values()),
        "sha256": {name: digest(path) for name, path in files.items()},
        "stale_negative_misses": negative,
        "work": total_counts,
        "timing_ns": timing,
    }
    output = HERE / f"{label}-summary.json"
    output.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    if sys.argv[1:] == ["stage"]:
        stage()
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify(sys.argv[2])
    else:
        raise SystemExit("usage: summarize.py stage | verify LABEL")
