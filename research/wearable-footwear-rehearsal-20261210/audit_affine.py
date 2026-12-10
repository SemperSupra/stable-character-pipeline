#!/usr/bin/env python3
"""Audit the affine CCD census and candidate IDs for the footwear rehearsal."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
from itertools import zip_longest
import json
import math
from pathlib import Path
import subprocess


PROBE_SHA = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
TOLERANCE = 1e-6
ITERATIONS = 2000
SIDES = ("l", "r")
# Source IDs authored by the frozen original footwear.py fixture at 589f218.
SOURCE_IDS = {
    "skin_l": list(range(1000, 1042)),
    "shoe_l": list(range(2000, 2037)),
    "skin_r": list(range(3000, 3042)),
    "shoe_r": list(range(4000, 4037)),
}
GROUPS = (
    ("skin_v-shoe_f", "vf", "skin", "vertices", "shoe", "faces"),
    ("shoe_v-skin_f", "vf", "shoe", "vertices", "skin", "faces"),
    ("ee", "ee", "skin", "edges", "shoe", "edges"),
)


def need(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Query:
    key: str
    group: str
    kind: str
    margin: float
    points: tuple

    def request(self):
        coords = " ".join(repr(float(axis)) for point in self.points for axis in point)
        return f"{self.key} {self.kind} {self.margin!r} {TOLERANCE!r} {ITERATIONS} {coords}"


def indexed(rows, key):
    return [(i,) for i in range(len(rows["ids"]))] if key == "vertices" else rows[key]


def queries(checkpoint, margins):
    objects = checkpoint["objects"]
    samples = checkpoint["samples"]
    for first, last in zip(samples, samples[1:]):
        lo, hi = first["tick"], last["tick"]
        for side in SIDES:
            for name, kind, a, ak, b, bk in GROUPS:
                left, right = f"{a}_{side}", f"{b}_{side}"
                left_ids, right_ids = indexed(objects[left], ak), indexed(objects[right], bk)
                for margin_id, margin in enumerate(margins):
                    group = f"{side}:{lo}-{hi}:{margin_id}:{name}"
                    for i, ids_a in enumerate(left_ids):
                        for j, ids_b in enumerate(right_ids):
                            points = tuple(
                                endpoint["world"][key][index]
                                for endpoint in (first, last)
                                for key, ids in ((left, ids_a), (right, ids_b))
                                for index in ids
                            )
                            yield Query(f"{group}:{i}:{j}", group, kind, margin, points)


def check_positions(checkpoint):
    objects = checkpoint["objects"]
    samples = checkpoint["samples"]
    need(set(objects) == {f"{part}_{side}" for side in SIDES for part in ("skin", "shoe")},
         "footwear surface census")
    need([s["tick"] for s in samples] == list(range(9)), "sample clock gaps or duplicate ticks")
    for record in samples:
        for field in ("local", "world"):
            need(set(record[field]) == set(objects), f"incomplete {field} surfaces at tick {record['tick']}")
            for name, points in record[field].items():
                need(len(points) == len(objects[name]["ids"]) and
                     all(len(p) == 3 and all(math.isfinite(x) for x in p) for p in points),
                     f"unusable {field} coordinates for {name} at tick {record['tick']}")


def check_component_receipts(args):
    poses_sha = digest(args.poses)
    candidate_sha = digest(args.candidate_ids)
    geometry = json.loads(args.geometry_receipt.read_bytes())
    filter_receipt = json.loads(args.broadphase_receipt.read_bytes())
    need(geometry["poses_sha256"] == poses_sha == filter_receipt["poses_sha256"],
         "component receipts refer to different evaluated pose bytes")
    need(geometry["status"] == "verified_sampled_projected_witnesses" and
         geometry["comparison_poses_sha256"] == poses_sha,
         "geometry receipt lacks a verified saved/reopened comparison")
    need(filter_receipt["candidate_ids_sha256"] == candidate_sha,
         "broad-phase receipt differs from the candidate-list bytes")
    need(filter_receipt["margins_m"] == args.margins, "broad-phase and affine margins differ")
    return dict(poses_sha256=poses_sha, candidates_sha256=candidate_sha,
                geometry_audit_sha256=digest(args.geometry_receipt),
                broadphase_receipt_sha256=digest(args.broadphase_receipt),
                sampled_witnesses=geometry["witness_count"],
                broadphase_groups=filter_receipt["candidate_groups"],
                broadphase_queries=filter_receipt["counts_total"]["queries"])


def check_custody(args, component_digests):
    """Recheck independent capture bytes and the original source cohort before CCD."""
    from audit_footwear import audit, json_bytes, load

    need(args.before.is_file(), "independently retained before-save file is missing")
    need(not args.before.samefile(args.poses), "before-save input aliases the reopened capture")
    before_sha = digest(args.before)
    checkpoint, poses_sha = load(args.poses)
    need(before_sha == poses_sha == component_digests["poses_sha256"],
         "independently retained before-save bytes differ from the reopened capture")
    need({name: obj["ids"] for name, obj in checkpoint["objects"].items()} == SOURCE_IDS,
         "declared source IDs differ from the frozen original fixture")
    need(all(sample.get("source_ids") == SOURCE_IDS for sample in checkpoint["samples"]),
         "evaluated source IDs differ from the frozen original fixture")

    receipt, audit_sha = load(args.geometry_receipt)
    need(audit_sha == component_digests["geometry_audit_sha256"], "geometry receipt changed during review")
    checked = audit(checkpoint)
    need(all(receipt.get(key) == value for key, value in checked.items()),
         "geometry receipt differs from the recomputed sampled audit")
    return dict(before_poses_sha256=before_sha,
                source_ids_sha256=hashlib.sha256(json_bytes(SOURCE_IDS)).hexdigest(),
                independently_recomputed_witnesses=checked["witness_count"])


def read_row(query, line):
    fields = line.rstrip("\n").split("\t")
    need(len(fields) == 8, f"invalid result field count for {query.key}")
    key, kind, nominal, padded, possible, toi, achieved, error = fields
    need((key, kind) == (query.key, query.kind), f"unexpected result at {query.key}")
    need(all(flag in ("0", "1") for flag in (nominal, padded, possible)),
         f"invalid result flags for {key}")
    nominal, padded, possible = [flag == "1" for flag in (nominal, padded, possible)]
    need(not nominal or padded, f"padded AABB shrank for {key}")
    need((possible and math.isfinite(float(toi)) and 0 <= float(toi) <= 1) or
         (not possible and toi == "inf"), f"invalid result time for {key}")
    achieved, error = float(achieved), float(error)
    need(math.isfinite(achieved) and achieved > 0 and math.isfinite(error) and error >= 0,
         f"nonfinite output tolerance or numerical error for {key}")
    return nominal, padded, possible, achieved > TOLERANCE




def witness_keys(checkpoint):
    touches = [t for t in checkpoint["truth"] if t["kind"] == "touch"]
    need(touches, "no sampled tangency witness")
    result = set()
    for touch in touches:
        side, tick = touch["side"], touch["tick"]
        for lo in (tick - 1, tick):
            if 0 <= lo < 8:
                result.add(f"{side}:{lo}-{lo+1}:0:skin_v-shoe_f:{touch['skin_vertex']}:{touch['shoe_face']}")
    return result


def compare(checkpoint, broad_ids, results, margins):
    counts = defaultdict(Counter)
    pending = set(broad_ids)
    expected_touches = witness_keys(checkpoint)
    observed_touches = set()
    first_omissions = []
    with results.open(encoding="ascii") as stream:
        for query, line in zip_longest(queries(checkpoint, margins), stream):
            need(query is not None and line is not None, "affine query/result census mismatch")
            nominal, padded, possible, above = read_row(query, line)
            from_cpu_filter = query.key in pending
            need(nominal == from_cpu_filter, f"CPU vs comparator nominal candidate mismatch at {query.key}")
            pending.discard(query.key)
            stats = counts[query.group]
            stats["queries"] += 1
            stats["nominal_candidates"] += nominal
            stats["padded_candidates"] += padded
            stats["possible"] += possible
            stats["possible_outside_nominal"] += possible and not nominal
            stats["possible_outside_padded"] += possible and not padded
            stats["above_target"] += above
            if possible and (not nominal or not padded) and len(first_omissions) < 12:
                first_omissions.append({"id": query.key, "nominal": nominal, "padded": padded,
                                        "above_target": above})
            if query.key in expected_touches:
                need(possible and nominal, f"sampled touch lost from affine consumer: {query.key}")
                observed_touches.add(query.key)
    need(not pending, "CPU filter returned out-of-census candidate IDs")
    need(observed_touches == expected_touches, "affine comparator omitted sampled touch witnesses")
    totals = Counter()
    for stats in counts.values():
        totals.update(stats)
    need(totals["nominal_candidates"] == len(broad_ids), "nominal candidate total disagrees with ID set")
    return dict(totals=totals, groups=counts, contact_witness_queries=sorted(observed_touches),
                conservative_possible_examples=first_omissions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--before", type=Path, help="independently retained before-save capture")
    parser.add_argument("--candidate-ids", type=Path, required=True)
    parser.add_argument("--geometry-receipt", type=Path, required=True)
    parser.add_argument("--broadphase-receipt", type=Path, required=True)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--margins", nargs="+", type=float, default=[0.0, 0.002])
    parser.add_argument("--qualify-nominal-pruning", action="store_true")
    args = parser.parse_args()
    need(args.margins[0] == 0.0 and all(math.isfinite(m) and m >= 0 for m in args.margins),
         "invalid margins")
    pose_bytes = args.poses.read_bytes()
    checkpoint = json.loads(pose_bytes)
    check_positions(checkpoint)
    component_digests = check_component_receipts(args)
    if args.before is not None:
        need(hashlib.sha256(pose_bytes).hexdigest() == component_digests["poses_sha256"],
             "reopened capture changed during review")
        component_digests.update(check_custody(args, component_digests))
    with args.candidate_ids.open(encoding="ascii") as stream:
        lines = [line.strip() for line in stream]
    broad_ids = set(lines)
    need(len(broad_ids) == len(lines) and "" not in broad_ids, "duplicate or blank CPU candidate ID")
    need(digest(args.probe) == PROBE_SHA, "unexpected public CCD executable")
    args.out.mkdir(parents=True, exist_ok=True)
    requests, results = args.out / "queries.txt", args.out / "results.tsv"
    with requests.open("w", encoding="ascii") as stream:
        for query in queries(checkpoint, args.margins):
            print(query.request(), file=stream)
    with requests.open("rb") as stream, results.open("wb") as output:
        subprocess.run([args.probe.resolve()], stdin=stream, stdout=output, check=True)
    evidence = compare(checkpoint, broad_ids, results, args.margins)
    need(len(evidence["groups"]) == component_digests["broadphase_groups"] and
         evidence["totals"]["queries"] == component_digests["broadphase_queries"],
         "affine and broad-phase denominators differ")
    need(len(checkpoint["truth"]) == component_digests["sampled_witnesses"],
         "affine input witness census differs from the independent geometry audit")
    evidence.update(**component_digests,
                    requests_sha256=digest(requests), results_sha256=digest(results), probe_sha256=PROBE_SHA,
                    margins_m=args.margins, tolerance_m=TOLERANCE, iteration_limit=ITERATIONS,
                    motion_model="affine comparator of indexed captured endpoints",
                    continuous_native_status="UNKNOWN")
    (args.out / "narrow-summary.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(json.dumps(evidence["totals"], sort_keys=True))
    if args.qualify_nominal_pruning:
        need(not evidence["totals"]["possible_outside_nominal"],
             "nominal candidate pruning would omit conservative possible replies")


if __name__ == "__main__":
    main()
