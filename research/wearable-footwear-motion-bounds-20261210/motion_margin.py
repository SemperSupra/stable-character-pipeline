"""Replay the frozen full footwear affine census at authored L-infinity margins."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time


CHECKPOINT = "eaf520836f7d7c074a854ec18bfb9ec8fa06152d"
HELPER = "research/wearable-footwear-follow-on-20261210/filtered_replay.py"
HELPER_BLOB = "866d11f31951e9854fcd5085fc7b332e0213e923"
ENDPOINT_SEMANTIC = "78766f8f3417f6c40e6425f62377e2d2cf3cbe1d835c353e4b995052132405a1"
AUTHORED_MODEL = "e19c81ee94d5e88524bdcdf0ce4ae8d08d5de4ab62b0bdb37a41d76fb239b5ee"
DENSE_SAMPLES = "21fb9c05dc6f9d0e0831acb6c8a6b8e87026aab00b59d5de45db31abb360196c"
FOOTWEAR_BLOB = "878f1a35c462a21743413c1a7fcd4c7c11504dbb"
ORIGINAL_MOTION_CHECKPOINT = "9debdc4b52f02d2755ac1f912bb1ebe34d17f9ec"
BASES = (0., .002)
NAMES = ("skin_l", "shoe_l", "skin_r", "shoe_r")
LO, HI = Fraction(1, 268435456), Fraction(1, 134217728)
FIELDS = ("nominal_candidate", "padded_candidate", "possible", "toi", "achieved", "numeric_error")


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dump(path, values):
    path.write_text(json.dumps(values, sort_keys=True, indent=2, allow_nan=False) + "\n")


def get_helper(repo, out):
    ref = subprocess.check_output(["git", "-C", str(repo), "rev-parse", f"{CHECKPOINT}^{{commit}}"],
                                  timeout=15).decode().strip()
    need(ref == CHECKPOINT, "public source checkpoint")
    raw = subprocess.check_output(["git", "-C", str(repo), "show", f"{CHECKPOINT}:{HELPER}"], timeout=15)
    need(hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == HELPER_BLOB,
         "pinned published response parser")
    path = out / "published_filtered_replay.py"
    path.write_bytes(raw)
    spec = importlib.util.spec_from_file_location("published_filtered_replay", path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def check_endpoints(document, path):
    raw = path.read_bytes()
    endpoint_sha = hashlib.sha256(raw).hexdigest()
    endpoints = json.loads(raw)
    need(endpoint_sha == document["endpoint_receipt_sha256"] and
         endpoints.pop("blend_sha256") == document["scene_sha256"], "motion receipt and evaluated endpoint identity")
    canonical = json.dumps(endpoints, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    need(hashlib.sha256(canonical).hexdigest() == ENDPOINT_SEMANTIC, "frozen evaluated endpoints and source topology")
    return endpoint_sha


def bounds(document):
    need(document["model_receipt_sha256"] == AUTHORED_MODEL and document["sample_receipt_sha256"] == DENSE_SAMPLES and
         document["footwear_blob"] == FOOTWEAR_BLOB and document["checkpoint"] == ORIGINAL_MOTION_CHECKPOINT,
         "authored source/model and dense observation pins")
    need(document["sampled_native_continuous_status"] == "UNKNOWN"
         and document["domain"] == "1 through 5 frames; exact authored model from stored key and shape coordinates",
         "authored scope must preserve native UNKNOWN")
    rows = document["bounds_linf_m"]
    need(len(rows) == 8, "eight authored half-frame intervals")
    values = []
    for i, row in enumerate(rows):
        need((Fraction(row["from_frame"]), Fraction(row["to_frame"])) == (1 + Fraction(i, 2), 1 + Fraction(i+1, 2))
             and set(row["by_object"]) == set(NAMES), "authored interval or four-object census")
        record = {name: Fraction(row["by_object"][name]) for name in NAMES}
        expected = dict(skin_l=HI if i == 7 else LO, skin_r=HI if i >= 5 else LO,
                        shoe_l=HI, shoe_r=HI)
        need(record == expected, f"exact normalized authored bounds at tick {i}")
        values.append(record)
    return values


def upward(value):
    """Least binary64 value at or above the exact nonnegative rational."""
    nearest = float(value)
    rounded = nearest if Fraction(nearest) >= value else math.nextafter(nearest, math.inf)
    need(Fraction(rounded) >= value and Fraction(math.nextafter(rounded, -math.inf)) < value,
         "upward rounding did not enclose exact separation")
    return rounded


def budgets(records):
    entries = {}
    for i, record in enumerate(records):
        for side in ("l", "r"):
            first, second = record[f"skin_{side}"], record[f"shoe_{side}"]
            for index in range(2):
                previous = Fraction(BASES[index])
                exact = previous + first + second
                entries[side, i, index] = {
                    "skin_linf_m": str(first), "shoe_linf_m": str(second),
                    "authored_sum_m": str(first + second), "original_binary64_separation_m": str(previous),
                    "exact_composed_separation_m": str(exact), "rounded_separation_m": repr(upward(exact)),
                }
    return entries


def stage(helper, query_path, target_path, table):
    h = hashlib.sha256()
    census = Counter()
    with query_path.open("rb") as inp, target_path.open("wb") as out:
        for line in inp:
            ident, kind, prior, _ = helper.query(line)
            side, ticks, margin, group = ident.decode("ascii").rsplit(":", 2)[0].split(":")
            start, end = map(int, ticks.split("-"))
            index = int(margin)
            need(side in ("l", "r") and end == start + 1 and 0 <= start < 8 and index in (0,1)
                 and float(prior) == BASES[index] and kind == (b"ee" if group == "ee" else b"vf"),
                 "original query cohort")
            byte_tokens = line.split(b" ", 5)
            need(byte_tokens[:3] == [ident, kind, prior], "original delimiter contract")
            byte_tokens[2] = table[side, start, index]["rounded_separation_m"].encode()
            out.write(b" ".join(byte_tokens))
            h.update(line)
            census[side, start, index, group] += 1
    expected = {(side, i, m, group): count for side in ("l", "r") for i in range(8)
                for m in range(2) for group,count in helper.GROUPS.items()}
    need(census == expected and h.hexdigest() == helper.REQUESTS, "exact full original query bytes and cohort census")


def audit(helper, args, staged, result, table):
    full_before, full_after = Counter(), Counter()
    groups = defaultdict(lambda: {"nominal_reference": Counter(), "motion_margin": Counter()})
    differences = Counter()
    baseline_hash = hashlib.sha256()
    expanded_hash = hashlib.sha256()
    with args.queries.open("rb") as source, staged.open("rb") as expanded, args.oracle.open("rb") as reference, (
        result.open("rb")
    ) as observed, (args.out / "changed-status.tsv").open("w") as changes, (
        args.out / "above-target.tsv"
    ).open("w") as high:
        changes.write("id\told_nominal\tnew_nominal\told_padded\tnew_padded\told_possible\tnew_possible"
                      "\told_above\tnew_above\told_achieved\tnew_achieved\n")
        high.write("id\tbaseline_possible\tmotion_margin_possible\tbaseline_achieved\tmotion_margin_achieved\n")
        for q, modified, r, new in zip(source, expanded, reference, observed, strict=True):
            ident, kind, original_sep, target = helper.query(q)
            key = ident.decode().rsplit(":", 2)[0]
            side, interval, margin, _ = key.split(":")
            low = int(interval.split("-")[0])
            tokens = modified.split(b" ", 5)
            need(tokens[2].decode() == table[side, low, int(margin)]["rounded_separation_m"],
                 f"staged separation {ident!r}")
            tokens[2] = original_sep
            need(b" ".join(tokens) == q, f"non-separation request bytes changed {ident!r}")
            before = helper.response(r, ident, kind, target)
            after = helper.response(new, ident, kind, target)
            for name, row, total in (("nominal_reference", before, full_before), ("motion_margin", after, full_after)):
                nominal, padded, possible, above, _ = row
                update = dict(queries=1, nominal_candidates=nominal, padded_candidates=padded,
                              possible=possible, above_target=above, above_target_possible=above and possible,
                              possible_outside_nominal=possible and not nominal,
                              possible_outside_padded=possible and not padded)
                groups[key][name].update(update)
                total.update(update)
            for name, a, b in zip(("nominal", "padded", "possible", "above_target"), before[:4], after[:4], strict=True):
                differences[f"{name}_{int(a)}_to_{int(b)}"] += 1
            if before[:4] != after[:4]:
                flags = [str(int(flag)) for pair in zip(before[:4], after[:4], strict=True) for flag in pair]
                changes.write("\t".join([ident.decode(), *flags, before[4][6].decode(), after[4][6].decode()]) + "\n")
            if before[3] or after[3]:
                high.write("\t".join([ident.decode(), str(int(before[2])), str(int(after[2])),
                                      before[4][6].decode(), after[4][6].decode()]) + "\n")
            for name, a, b in zip(FIELDS, before[4][2:], after[4][2:], strict=True):
                differences[f"{name}_value_bytes_changed"] += a != b
            differences["whole_result_rows_byte_changed"] += r != new
            baseline_hash.update(r)
            expanded_hash.update(new)
    need(baseline_hash.hexdigest() == helper.ORACLE and full_before["queries"] == full_after["queries"] == helper.FULL_ROWS
         and (full_before["nominal_candidates"], full_before["possible"], full_before["above_target"]) ==
         (helper.RETAINED, helper.POSSIBLE, helper.ABOVE) and len(groups) == 96, "complete result/oracle census and pin")
    return full_before, full_after, differences, groups, expanded_hash.hexdigest()


def execute(args, queries, result, timeout):
    with queries.open("rb") as source, result.open("wb") as output:
        subprocess.run(["taskset", "-c", str(args.cpu), str(args.probe.resolve())],
                       stdin=source, stdout=output, check=True, timeout=timeout)


def controls(args, helper, document, records):
    altered = deepcopy(document)
    altered["scene_sha256"] = "0"*64
    need(bounds(altered) == records, "volatile scene SHA leaked into analytic pin")
    altered["bounds_linf_m"][0]["by_object"]["shoe_l"] = str(LO)
    try:
        bounds(altered)
    except RuntimeError as err:
        need("exact normalized authored bounds" in str(err), "wrong bound rejection")
    else:
        raise RuntimeError("incorrect authoring bound escaped validation")
    fractional = Fraction(1) + Fraction(1, 2**54)
    need(upward(fractional) == math.nextafter(1., math.inf), "directed rounding witness")
    skin, shoe = records[0]["skin_l"], records[0]["shoe_l"]
    gap = upward(skin + shoe)
    vf = [(.25,.25,gap), (0,0,0), (1,0,0), (0,1,0)]
    ee = [(.25,0,gap), (.25,1,gap), (0,.25,0), (1,.25,0)]
    q, result = args.out / "underbudget-queries.txt", args.out / "underbudget-results.tsv"
    expected = []
    with q.open("w") as stream:
        for kind, points in (("vf",vf), ("ee",ee)):
            for mode, margin in (("max",max(skin,shoe)), ("sum",skin + shoe)):
                ident = f"{kind}-{mode}"
                print(ident,kind,repr(upward(margin)),"1e-06",2000,
                      *(repr(x) for p in points+points for x in p), file=stream)
                expected.append((ident,kind,mode == "sum"))
    execute(args, q, result, 15)
    controls = []
    for (ident,kind,hit), row in zip(expected, result.read_bytes().splitlines(keepends=True), strict=True):
        nominal, padded, possible, above, _ = helper.response(row, ident.encode(), kind.encode(), b"1e-06")
        need((nominal, padded, possible, above) == (hit, True, hit, False), f"sum-versus-max witness {ident}")
        controls.append(dict(id=ident, nominal=nominal, padded=padded, possible=possible, above_target=above))
    return dict(control_rows=controls, exact_static_chord_gap_m=str(skin+shoe),
                true_midpoint_contact_model="opposed z deviations multiplied by 4t(1-t), zero at endpoints",
                volatile_scene_sha_compatible=True, changed_authored_bound_rejected=True,
                upward_nonrepresentable_value_checked=True, requests_sha256=helper.sha(q), results_sha256=helper.sha(result))


def run(args):
    begun = time.perf_counter()
    need(args.cpu in os.sched_getaffinity(0) and os.access(args.probe, os.X_OK), "local CPU / executable")
    args.out.mkdir()
    helper = get_helper(args.public, args.out)
    need(helper.sha(args.probe) == helper.PROBE, "exact R20 comparator binary")
    raw = args.motion.read_bytes()
    document = json.loads(raw)
    endpoint_sha = check_endpoints(document, args.endpoints)
    records = bounds(document)
    table = budgets(records)
    budget_report = {f"{side}:{i}-{i+1}:{m}": row for (side,i,m),row in table.items()}
    dump(args.out / "budgets.json", budget_report)
    staged, output = args.out / "requests.txt", args.out / "results.tsv"
    stage(helper, args.queries, staged, table)
    timings = {"stage_s": time.perf_counter() - begun}
    mark = time.perf_counter()
    execute(args, staged, output, 180)
    timings["execute_s"] = time.perf_counter() - mark
    mark = time.perf_counter()
    before, after, differences, groups, results_sha = audit(helper, args, staged, output, table)
    output_hashes = {name: helper.sha(args.out / name)
                     for name in ("budgets.json", "requests.txt", "results.tsv", "changed-status.tsv", "above-target.tsv")}
    need(output_hashes["results.tsv"] == results_sha and helper.sha(args.probe) == helper.PROBE,
         "retained output or probe changed during run")
    timings["audit_s"] = time.perf_counter() - mark
    timings["stage_execute_audit_s"] = time.perf_counter() - begun
    mark = time.perf_counter()
    control = controls(args, helper, document, records)
    timings["separate_controls_s"] = time.perf_counter() - mark
    report = dict(source_checkpoint=CHECKPOINT, parser_git_blob=HELPER_BLOB, probe_sha256=helper.PROBE,
                  original_queries_sha256=helper.REQUESTS, original_results_sha256=helper.ORACLE,
                  motion_receipt_sha256=hashlib.sha256(raw).hexdigest(), authored_endpoint_sha256=endpoint_sha,
                  native_continuous_status="UNKNOWN", cpu=args.cpu, comparator_timeout_s=180,
                  motion_scene_sha256=document["scene_sha256"], budget_table=budget_report, controls=control,
                  nominal_reference=before, motion_margin=after, differences=differences, groups=groups,
                  file_sha256=output_hashes, timing=timings)
    path = args.out / "summary.json"
    dump(path, report)
    print(path)


if __name__ == "__main__":
    try:
        p = argparse.ArgumentParser(description=__doc__)
        for name in ("public", "motion", "endpoints", "queries", "oracle", "probe", "out"):
            p.add_argument(f"--{name}", type=Path, required=True)
        p.add_argument("--cpu", type=int, required=True)
        run(p.parse_args())
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as err:
        print(f"REJECTED: {err}", file=sys.stderr)
        sys.exit(1)
