"""Compare complete uniform coverage with budgeted subdivision of the pinned R25 arc."""
import argparse
from collections import Counter
import csv
from fractions import Fraction as Q
import hashlib
import heapq
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys

import bpy


R25_CHECKPOINT = "b8e0c49949eb809a5ac73f153b9f6278c6198279"
R25_BLOB = "6638752fee76a030d679f6810d7a8ba257114e0c"
PROBE_HASH = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
ADAPTIVE_BUDGETS = (0, 1, 8, 11, 15)


def need(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def load_r25(path):
    raw = path.read_bytes()
    blob = hashlib.sha1(f"blob {len(raw)}".encode() + bytes([0]) + raw).hexdigest()
    need(blob == R25_BLOB, "unexpected R25 source blob")
    spec = importlib.util.spec_from_file_location("r25_rigid_arc", path)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    need(source.PROBE_HASH == PROBE_HASH and source.STEPS == 8, "unexpected R25 probe or sampling grid")
    return source


def certify(source, probe, kind, height, samples, first, last, key):
    dt = Q(last - first, source.STEPS)
    curvature = source.RADIUS * (source.PI_UPPER / 2)**2 * dt**2 / 8
    margin = source.up(curvature + source.ROUNDING)
    a0, b0 = samples[first]
    a1, b1 = samples[last]
    exact_a, exact_b = (
        [tuple(map(Q.from_float, point)) for point in part] for part in (a0 + a1, b0 + b1)
    )
    separated = source.broad_axis_separation(exact_a, exact_b, Q.from_float(margin))
    coordinates = " ".join(repr(x) for vertex in (a0 + b0 + a1 + b1) for x in vertex)
    request = f"{key} {kind} {margin!r} {float(source.TOLERANCE)!r} 50000 {coordinates}"
    response = subprocess.run([probe], input=request + chr(10), text=True, stdout=subprocess.PIPE, check=True).stdout
    response_rows = list(csv.reader(response.splitlines(), delimiter=chr(9)))
    need(len(response_rows) == 1, "expected one reply per budgeted query")
    ident, out_kind, broad, padded, result, toi, achieved, error = response_rows[0]
    need(ident == key and out_kind == kind and all(v in ("0", "1") for v in (broad, padded, result)),
         "untrusted CCD reply identity or flags")
    broad, padded, result = [v == "1" for v in (broad, padded, result)]
    achieved, error = float(achieved), float(error)
    need(math.isfinite(achieved) and achieved > 0 and math.isfinite(error) and error >= 0,
         "untrusted CCD reply numeric envelope")
    need((result and 0 <= float(toi) <= 1) or (not result and toi == "inf"), "untrusted CCD reply time")
    need((not broad or padded) and (broad or separated), "CCD candidate gate excluded possible contact")
    clear = separated or (not result and achieved <= float(source.TOLERANCE))
    # Reference is a check after deciding clearance and is never a scheduling input.
    analytic = source.reference(height, first, last)
    need(not clear or analytic == "clear", f"incorrect interval clearance {key}")
    return dict(interval=[first, last], exact_swept_clear=separated, candidate=broad, possible=result,
                achieved=achieved, reference=analytic, margin=margin, clear=clear,
                request=request, response=response.rstrip(chr(10)))


def coverage(leaves, queued, ticks):
    intervals = [(left, right) for left, right, _ in leaves] + [(left, right) for _, left, right in queued]
    at = 0
    for start, stop in sorted(intervals):
        need(start == at and start < stop, "gap, overlap or empty interval in exact coverage")
        at = stop
    need(at == ticks, "exact coverage did not reach end of arc")


def schedule(source, probe, kind, case, height, samples, policy, budget, missing):
    ticks = source.STEPS
    leaves = []
    queries = []
    splits = []
    if missing:
        queued = []
        leaves.append((0, ticks, "missing_evidence"))
    elif policy == "uniform":
        queued = [(-1, lo, lo + 1) for lo in range(ticks)]
    else:
        queued = [(-ticks, 0, ticks)]
    coverage(leaves, queued, ticks)
    coverage_checks = 1

    # Width first, then left endpoint. Heap order and all splits are exact in dyadic ticks.
    while queued and len(queries) < budget:
        _, lo, hi = heapq.heappop(queued)
        key = f"{kind}:{case}:{policy}:{budget}:{lo}:{hi}"
        result = certify(source, probe, kind, height, samples, lo, hi, key)
        queries.append(result)
        if result["clear"]:
            leaves.append((lo, hi, "clear"))
        elif policy == "adaptive" and hi - lo > 1:
            mid = (lo + hi) // 2
            heapq.heappush(queued, (lo - mid, lo, mid))
            heapq.heappush(queued, (mid - hi, mid, hi))
            splits.append((lo, mid, hi))
        else:
            leaves.append((lo, hi, "minimum_interval"))
        coverage(leaves, queued, ticks)
        coverage_checks += 1

    exhausted = bool(queued)
    leaves.extend((lo, hi, "budget") for _, lo, hi in queued)
    coverage(leaves, [], ticks)
    cleared = sum(hi - lo for lo, hi, status in leaves if status == "clear")
    whole_truth = source.reference(height, 0, ticks)
    result = "clear" if cleared == ticks else "unknown"
    need(result != "clear" or whole_truth == "clear", "scheduler falsely cleared true contact")
    return dict(kind=kind, case=case, policy=policy, budget=budget, queries=queries, splits=splits,
                exact_coverage_checks=coverage_checks + 1, leaves=sorted(leaves), expected=whole_truth,
                certified_fraction=str(Q(cleared, ticks)), unresolved_fraction=str(Q(ticks - cleared, ticks)),
                reason_if_missing=missing or None, budget_exhausted=exhausted, result=result)


def main(args):
    source = load_r25(args.r25.resolve())
    probe = args.probe.resolve()
    need(hashlib.sha256(probe.read_bytes()).hexdigest() == PROBE_HASH, "unexpected comparator binary")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = source.STEPS
    scene.render.fps_base = 1.
    scene.frame_start, scene.frame_end = (1, source.STEPS + 1)
    need((scene.render.frame_map_old, scene.render.frame_map_new) == (100, 100), "unexpected Blender time remap")
    studies = []
    geometry = []
    for kind in ("vf", "ee"):
        for case, height, expected, missing in source.CASES:
            samples, observation = source.geometry(kind, height)
            geometry.append(dict(kind=kind, case=case, poses=len(samples), **observation))
            need(source.reference(height, 0, source.STEPS) == expected, "source expected truth drift")
            configurations = (("adaptive", 8),) if missing else (
                ("uniform", source.STEPS), *(("adaptive", budget) for budget in ADAPTIVE_BUDGETS)
            )
            for policy, budget in configurations:
                studies.append(schedule(source, probe, kind, case, height, samples, policy, budget, missing))

    groups = {}
    raw_input = []
    raw_output = []
    unsafe = []
    for study in studies:
        label = "missing" if study["reason_if_missing"] else f"{study['policy']}_{study['budget']}"
        counter = groups.setdefault(label, Counter())
        counter["runs"] += 1
        counter["calls"] += len(study["queries"])
        counter[study["result"]] += 1
        counter["exhausted"] += study["budget_exhausted"]
        counter["coverage_checks"] += study["exact_coverage_checks"]
        need(len(study["queries"]) <= study["budget"], "oracle calls exceeded finite budget")
        need(not study["budget_exhausted"] or study["result"] == "unknown", "exhaustion failed closed")
        need(not study["reason_if_missing"] or (not study["queries"] and study["result"] == "unknown"),
             "missing envelope failed closed")
        for query in study["queries"]:
            raw_input.append(query["request"])
            raw_output.append(query["response"])
            counter["possible"] += query["possible"]
            counter["above_target"] += query["achieved"] > float(source.TOLERANCE)
            counter["reference_contact_rows"] += query["reference"] != "clear"
        if study["policy"] == "adaptive" and study["budget"] == 1 and study["budget_exhausted"]:
            # Deliberately unsafe: mark all unqueried budget leaves clear.
            unsafe_clear = all(reason in ("clear", "budget") for _, _, reason in study["leaves"])
            if unsafe_clear and study["expected"] != "clear":
                unsafe.append(dict(kind=study["kind"], case=study["case"], reference=study["expected"],
                                   unsafe="clear", bounded=study["result"], leaves=study["leaves"]))

    for kind in ("vf", "ee"):
        matched = {(s["case"], s["policy"], s["budget"]): s for s in studies if s["kind"] == kind}
        for case in ("cross", "tangent", "clear", "close_clear"):
            uniform = matched[case, "uniform", source.STEPS]
            adaptive = matched[case, "adaptive", 15]
            need(uniform["result"] == adaptive["result"], "complete schedulers differed on final whole-arc status")
        near = matched["close_clear", "adaptive", 8]
        need(near["result"] == "unknown" and near["budget_exhausted"], "limited near-clear control did not exhaust")
        need(matched["close_clear", "adaptive", 11]["result"] == "clear", "refinement failed to recover near clearance")
    need(len(unsafe) == 4, "budget override did not produce both false-clear classes on both primitive types")

    args.out.mkdir(parents=True, exist_ok=True)
    request_bytes, response_bytes = [(chr(10).join(rows) + chr(10)).encode() for rows in (raw_input, raw_output)]
    (args.out / f"{args.label}-requests.txt").write_bytes(request_bytes)
    (args.out / f"{args.label}-results.tsv").write_bytes(response_bytes)
    report = dict(
        checkpoint=R25_CHECKPOINT, r25_blob=R25_BLOB, probe_sha256=PROBE_HASH,
        blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
        coverage_unit="one eighth of the one-second authored arc", comparator_norm="coordinatewise L-infinity",
        native_cloth_status="unknown", adaptive_budgets=ADAPTIVE_BUDGETS, geometry=geometry,
        groups=groups, runs=studies, unsafe_exhaustion_false_clears=unsafe,
        requests_sha256=hashlib.sha256(request_bytes).hexdigest(),
        results_sha256=hashlib.sha256(response_bytes).hexdigest(),
    )
    (args.out / f"{args.label}-summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + chr(10))
    print(json.dumps(dict(groups=groups, unsafe_exhaustion_false_clears=len(unsafe)), sort_keys=True))
    if args.qualify_exhaustion_as_clear:
        need(not unsafe, "unqueried budget leaves cannot qualify as clearance")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r25", type=Path, required=True, help="Pinned public R25 rigid_arc.py")
    parser.add_argument("--probe", type=Path, required=True, help="Verified R20 Tight Inclusion executable")
    parser.add_argument("--out", type=Path, required=True, help="Directory for requests and receipts")
    parser.add_argument("--label", default="adaptive", help="Output filename prefix")
    parser.add_argument("--qualify-exhaustion-as-clear", action="store_true", help="Run the intended unsafe RED gate")
    main(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
