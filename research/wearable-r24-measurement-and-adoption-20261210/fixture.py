"""Stage exact R20-indexed R19 endpoint coordinates and verify the result IDs."""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import sys


HERE = Path(__file__).resolve().parent
RAW = Path(os.environ.get("R24_RAW", "/tmp/scp-r19-native-b.FrrPUXwR/clock-third-positions.json"))
R20 = Path(os.environ.get("R24_R20", "/tmp/scp-r20-tight-inclusion.etO96cRJ"))
R20_RESULTS_SHA = "d389b4f3eec534bd13b9b24bc48c7d42b0b78b764949b8f3236c2bce95565323"
R20_SUMMARY_SHA = "235cb6f9ae85e8f3eed2a74d12a0a8fb70e01db86ef89cd61c485c74361bc4e8"
GROUPS = ("sleeve_v-body_f", "body_v-sleeve_f", "ee")


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def pinned(path, sha):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == sha, f"source digest {path}")
    return raw


def contract():
    spec = importlib.util.spec_from_file_location("public_r20", HERE / "evaluate_r20.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def stage():
    mod = contract()
    poses = json.loads(pinned(RAW, mod.R19_SHA256))["positions"]["four_x"]
    body, sleeve = (poses[name] for name in ("OriginalAnimatedBodyCylinder", "OriginalClothSleeve"))
    with (HERE / "fixture.txt").open("w") as out:
        print(len(mod.INTERVALS), len(mod.MARGINS), file=out)
        print(*mod.MARGINS, file=out)
        for rings in (2, 4):
            triangles, edges = mod.topology(rings)
            print(rings * 16, len(triangles), len(edges), file=out)
            for primitive in triangles + edges:
                print(*primitive, file=out)
        for begin, end in mod.INTERVALS:
            print(begin, end, file=out)
            for poses in (body, sleeve):
                start, finish = poses[str(begin)], poses[str(end)]
                for first, last in zip(start, finish, strict=True):
                    print(*map(repr, first + last), file=out)


def verify(label):
    mod = contract()
    summary = json.loads(pinned(R20 / "final-summary.json", R20_SUMMARY_SHA))
    authentic = pinned(R20 / "final-results.tsv", R20_RESULTS_SHA)
    expected_ids = set()
    denominators = {}
    for line in authentic.decode().splitlines():
        ident, _, candidate, *_ = line.split("\t")
        if not ident.startswith("native:"):
            continue
        key = ident.rsplit(":", 2)[0]
        denominators[key] = denominators.get(key, 0) + 1
        need(candidate in {"0", "1"}, f"R20 candidate flag {ident}")
        if candidate == "1":
            need(ident not in expected_ids, f"duplicate R20 id {ident}")
            expected_ids.add(ident)

    actual = (HERE / f"{label}-candidate-ids.txt").read_text().splitlines()
    need(len(actual) == len(set(actual)) and set(actual) == expected_ids, "candidate IDs versus authentic R20")
    counts = {}
    with (HERE / f"{label}-counts.tsv").open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            key = row["key"]
            counts[key] = {field: int(value) for field, value in row.items() if field != "key"}
            stats = counts[key]
            if stats["tiles"] == 1:
                need(stats["queries"] == denominators[key], f"Cartesian denominator {key}")
                need(stats["hits"] == summary["counts"][key]["candidate"], f"candidate count {key}")
            need(0 <= stats["refit_leaves"] <= stats["queries"]
                 and 0 <= stats["build_leaves"] <= stats["queries"], f"leaf census {key}")

    expected_keys = {f"native:{a}-{b}:{mi}:{group}"
                     for a, b in mod.INTERVALS for mi in range(len(mod.MARGINS)) for group in GROUPS}
    need(set(denominators) == expected_keys, "36 original native comparison groups")
    timings = {}
    with (HERE / f"{label}-timing.tsv").open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            timings.setdefault((int(row["tiles"]), row["strategy"]), []).append(
                {field.removesuffix("_ns"): int(value) / int(row["batches"]) / 1000
                 for field, value in row.items() if field.endswith("_ns")}
            )
    present = {stats["tiles"] for stats in counts.values()}
    need(len(counts) == 36 * len(present), "comparison group census")
    result = {
        "native_candidate_ids": len(actual),
        "native_queries": sum(denominators.values()),
        "native_groups": len(expected_keys),
        "candidate_ids_sha256": hashlib.sha256(
            (HERE / f"{label}-candidate-ids.txt").read_bytes()
        ).hexdigest(),
        "counts": {},
        "timing_us_per_four_intervals": {},
    }
    for tiles in sorted(present):
        rows = [stats for stats in counts.values() if stats["tiles"] == tiles]
        result["counts"][tiles] = {field: sum(row[field] for row in rows)
                                   for field in rows[0] if field != "tiles"}
        result["timing_us_per_four_intervals"][tiles] = {}
        for strategy in ("cartesian", "bvh_build", "bvh_refit"):
            samples = timings[tiles, strategy]
            need(len(samples) >= 11, f"timing sample denominator {tiles}/{strategy}")
            stages = {name: statistics.median(sample[name] for sample in samples) for name in samples[0]}
            total = [sample["total"] for sample in samples]
            stages.update(total_min=min(total), total_max=max(total), samples=len(samples))
            result["timing_us_per_four_intervals"][tiles][strategy] = stages

    for key in ("native_queries", "native_candidate_ids"):
        reference = {"native_queries": "queries", "native_candidate_ids": "candidate"}[key]
        need(result[key] == summary["counts"]["native_all"][reference], f"R20 aggregate {key}")
    path = HERE / f"{label}-summary.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(path)


if __name__ == "__main__":
    if sys.argv[1:] == ["stage"]:
        stage()
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify(sys.argv[2])
    else:
        raise SystemExit("usage: fixture.py stage | verify LABEL")
