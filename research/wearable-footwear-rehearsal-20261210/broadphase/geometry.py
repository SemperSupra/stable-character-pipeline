"""Stage pinned R24 kernels and independently enumerate indexed footwear candidates."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys


HERE = Path(__file__).resolve().parent
SIDES = ("l", "r")
KEYS = tuple(f"{part}_{side}" for side in SIDES for part in ("skin", "shoe"))
MARGINS = (0., .002)
GROUPS = ("skin_v-shoe_f", "shoe_v-skin_f", "ee")
MODES = ("cartesian", "bvh_build", "bvh_refit")
POSES, TRIALS, BATCHES = 9, 15, 4
CHECKPOINT = "8ce1a98d280a7fda407ea833f575e7e8fbf4fa52"


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def read_geometry(path):
    raw = path.read_bytes()
    source_digest = hashlib.sha256(raw).hexdigest()
    pin = os.environ.get("FOOTWEAR_GEOMETRY_SHA256")
    need(pin is None or pin == source_digest, "source geometry digest does not match pin")
    geometry = json.loads(raw)
    objects, samples = geometry["objects"], geometry["samples"]
    need(set(objects) == set(KEYS), "expected exactly left/right skin and shoe")
    need([row["tick"] for row in samples] == list(range(POSES))
         and all(type(row["tick"]) is int and "phase" in row for row in samples),
         "expected ordered evaluated ticks 0 through 8")
    for name in KEYS:
        mesh = objects[name]
        ids = mesh["ids"]
        need(isinstance(ids, list) and ids and all(type(pid) in (int, str) for pid in ids)
             and len(ids) == len(set(ids)) and "regions" in mesh, f"invalid stable IDs or regions {name}")
        for primitive, arity in (("faces", 3), ("edges", 2)):
            collection = mesh[primitive]
            need(collection and all(len(item) == arity and len(set(item)) == arity
                                    and all(type(i) is int and 0 <= i < len(ids) for i in item)
                                    for item in collection), f"invalid indexed {primitive} {name}")
            need(len({tuple(sorted(item)) for item in collection}) == len(collection),
                 f"duplicate indexed {primitive} {name}")
    for row in samples:
        expected = {name: objects[name]["ids"] for name in KEYS}
        need(row["source_ids"] == expected, f"evaluated stable source IDs tick {row['tick']}")
        for field in ("world", "local"):
            need(set(row[field]) == set(KEYS), f"indexed positions missing at tick {row['tick']} / {field}")
            for name in KEYS:
                points = row[field][name]
                need(len(points) == len(objects[name]["ids"]) and all(
                    len(point) == 3 and all(type(v) in (int, float) and math.isfinite(v) for v in point)
                    for point in points
                ), f"coordinate census tick {row['tick']} / {field} / {name}")
    return objects, samples, source_digest


def stage(path, label):
    source = (HERE / "swept_filter_r24.cpp").read_bytes()
    marker = b"\nint main(int argc, char** argv) {"
    need(source.count(marker) == 1, "pinned R24 entrypoint")
    core, entry = source.split(marker)
    need(entry.rstrip().endswith(b"}"), "R24 source contour")
    (HERE / "swept_filter_r24.inc").write_bytes(core + b"\n")
    objects, samples, _ = read_geometry(path)
    with (HERE / f"{label}-input.txt").open("w") as stream:
        for side in SIDES:
            print(side, file=stream)
            for part in ("skin", "shoe"):
                obj = objects[f"{part}_{side}"]
                print(len(obj["ids"]), len(obj["faces"]), len(obj["edges"]), file=stream)
                for primitive in obj["faces"] + obj["edges"]:
                    print(*primitive, file=stream)
            for row in samples:
                print(row["tick"], file=stream)
                for part in ("skin", "shoe"):
                    for point in row["world"][f"{part}_{side}"]:
                        print(*(repr(float(v)) for v in point), file=stream)


def bounds(samples, name, tick, indices):
    begin, end = (samples[tick + offset]["world"][name] for offset in range(2))
    result = []
    for primitive in indices:
        points = [pose[index] for pose in (begin, end) for index in primitive]
        axes = tuple(zip(*points, strict=True))
        result.append((tuple(min(v) for v in axes), tuple(max(v) for v in axes)))
    return result


def pad(boxes, margin):
    return [(low, tuple(math.nextafter(v + margin, math.inf) for v in high)) for low, high in boxes]


def cartesian(first, second, margin):
    result = set()
    padded_right = pad(second, margin)
    for i, (alo, ahi) in enumerate(pad(first, margin)):
        for j, (blo, bhi) in enumerate(padded_right):
            if (ahi[0] >= blo[0] and bhi[0] >= alo[0]
                    and ahi[1] >= blo[1] and bhi[1] >= alo[1]
                    and ahi[2] >= blo[2] and bhi[2] >= alo[2]):
                result.add((i, j))
    return result


def audit(source, label):
    objects, samples, source_digest = read_geometry(source)
    artifacts = {suffix: HERE / f"{label}-{suffix}" for suffix in (
        "input.txt", "candidate-ids.tsv", "counts.tsv", "controls.txt", "timing.tsv"
    )}
    census = {}
    for row in table(artifacts["counts.tsv"]):
        key = row.pop("key")
        need(key not in census, f"duplicate census group {key}")
        census[key] = {field: int(value) for field, value in row.items()}
    keys = [f"{side}:{tick}-{tick + 1}:{mid}:{group}"
            for side in SIDES for tick in range(POSES - 1) for group in GROUPS for mid in range(len(MARGINS))]
    need(list(census) == keys, "stable exhaustive group order or census")
    decoded = defaultdict(list)
    for line in artifacts["candidate-ids.tsv"].read_text().splitlines():
        key, left, right = line.rsplit(":", 2)
        pair = int(left), int(right)
        need(key in census and (not decoded[key] or decoded[key][-1] < pair), f"unordered or duplicated ID {line}")
        decoded[key].append(pair)
    by_side = defaultdict(Counter)
    for side in SIDES:
        sk, sh = f"skin_{side}", f"shoe_{side}"
        sv = [(i,) for i in range(len(objects[sk]["ids"]))]
        hv = [(i,) for i in range(len(objects[sh]["ids"]))]
        pairings = (((sk, sv), (sh, objects[sh]["faces"])),
                    ((sh, hv), (sk, objects[sk]["faces"])),
                    ((sk, objects[sk]["edges"]), (sh, objects[sh]["edges"])))
        for tick in range(POSES - 1):
            for group, ((left, li), (right, ri)) in zip(GROUPS, pairings, strict=True):
                a, b = bounds(samples, left, tick, li), bounds(samples, right, tick, ri)
                for mid, margin in enumerate(MARGINS):
                    key = f"{side}:{tick}-{tick + 1}:{mid}:{group}"
                    stats = census[key]
                    exact = cartesian(a, b, margin)
                    need(stats["queries"] == len(a) * len(b) and stats["left"] == len(a) and stats["right"] == len(b),
                         f"Cartesian denominator {key}")
                    need(set(decoded[key]) == exact and len(exact) == stats["hits"], f"candidate IDs {key}")
                    for field in ("refit_leaves", "rebuild_leaves", "stale_leaves"):
                        need(0 <= stats[field] <= stats["queries"], f"primitive test ceiling {key}")
                    need(0 <= stats["stale_missing"] <= len(exact) and (tick != 0 or not stats["stale_missing"]),
                         f"stale negative bounds {key}")
                    by_side[side].update({k: v for k, v in stats.items() if k not in ("left", "right")})
    controls = artifacts["controls.txt"].read_text().splitlines()
    need(len(controls) >= 27 and controls[0] == "touch_zero_margin\tretained"
         and controls[24] == "refit_moved_primitive_tangency\tretained", "R24 analytic controls")
    stale_rows, stale_totals = {}, {}
    for line in controls[25:]:
        kind = line.split("\t")[0]
        if kind == "stale":
            _, key, count, candidate = line.split("\t")
            need(key not in stale_rows and count.isdigit(), f"duplicate stale group {key}")
            stale_rows[key] = int(count)
            candidate_key, left, right = candidate.rsplit(":", 2)
            need(key == candidate_key and (int(left), int(right)) in decoded[key], f"stale witness ID {candidate}")
        elif kind == "stale_total":
            _, side, count = line.split("\t")
            need(side not in stale_totals, f"duplicate stale side {side}")
            stale_totals[side] = int(count)
        else:
            raise RuntimeError(f"unknown control {line}")
    need(stale_rows == {key: stats["stale_missing"] for key,stats in census.items() if stats["stale_missing"]}
         and stale_totals == {s: by_side[s]["stale_missing"] for s in SIDES}, "stale control census")

    timings = defaultdict(dict)
    for row in table(artifacts["timing.tsv"]):
        mode, trial, batches = row["strategy"], int(row["trial"]), int(row["batches"])
        need(mode in MODES and trial not in timings[mode] and batches == BATCHES, "timing row")
        values = {k.removesuffix("_ns"): int(v) for k,v in row.items() if k.endswith("_ns")}
        need(all(v >= 0 for v in values.values()) and sum(v for k,v in values.items() if k != "total")
             <= values["total"], "timing stages")
        timings[mode][trial] = {k: v / batches / 1000 for k,v in values.items()}
    timing = {}
    for mode in MODES:
        records = timings[mode]
        need(set(records) == set(range(TRIALS)), "timing trial census")
        times = list(records.values())
        timing[mode] = {k: statistics.median(v[k] for v in times) for k in times[0]} | {
            "total_min": min(v["total"] for v in times), "total_max": max(v["total"] for v in times)}
    checksums = {name: digest(path) for name, path in artifacts.items()}
    summary = {
        "source_checkpoint": CHECKPOINT,
        "poses_sha256": source_digest,
        "candidate_ids_sha256": checksums["candidate-ids.tsv"],
        "primitive_counts": {k: {"vertices": len(obj["ids"]), "faces": len(obj["faces"]), "edges": len(obj["edges"])}
                             for k,obj in objects.items()},
        "ticks": [s["tick"] for s in samples],
        "phases": [s["phase"] for s in samples],
        "margins_m": MARGINS,
        "candidate_groups": len(keys),
        "counts_by_side": by_side,
        "counts_total": {k: sum(side[k] for side in by_side.values()) for k in by_side[SIDES[0]]},
        "timing_us_per_two_side_sequence": timing,
        "trials_per_strategy": TRIALS,
        "batches_per_trial": BATCHES,
        "sha256": checksums,
    }
    out = HERE / f"{label}-summary.json"
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("stage", "audit"):
        raise SystemExit("usage: geometry.py stage|audit GEOMETRY_JSON OUTPUT_LABEL")
    operation, path, label = sys.argv[1:]
    (stage if operation == "stage" else audit)(Path(path), label)
