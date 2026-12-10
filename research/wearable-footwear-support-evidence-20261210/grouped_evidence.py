"""Group the complete motion-margin footwear census with explicit custody gates."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import time

from endpoint_identity import read_pose


CHECKPOINT = "781765a2f5f379e6a6b7dfecf3e48893d8284153"
STAGE_CHECKPOINT = "eaf520836f7d7c074a854ec18bfb9ec8fa06152d"
HELPER = "research/wearable-footwear-follow-on-20261210/filtered_replay.py"
HELPER_BLOB = "866d11f31951e9854fcd5085fc7b332e0213e923"
PINS = {
    "original_requests": "50ccba39656e4181bf55484afcd8c1d465e34a4a82e88872489652c77c5c1899",
    "stage_requests": "36cf4030c2361411a480140c89efee70f66049048c4ddc6994d65c52d6b260c1",
    "stage_results": "cb25fe962977e101dab912be8c9326fb7d9f28cf41a06265f7c58c11a29be200",
    "budgets": "d98a3117ff2ba4359777373d6905237eddf9d2557b88ce93c170759572025ae6",
}
LABELS = {
    (True, True): "POSSIBLE_AND_ABOVE_TARGET_REPORTED",
    (True, False): "POSSIBLE_REPORTED",
    (False, True): "ABOVE_TARGET_REPORTED",
    (False, False): "NO_POSSIBLE_FLAG_REPORTED",
}
FIELDS = ("nominal_candidate", "padded_candidate", "possible", "toi", "achieved", "numeric_error")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    pending = path.with_suffix(".partial")
    pending.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")
    pending.replace(path)


def load_helper(repo, out):
    ref = subprocess.check_output(["git", "-C", str(repo), "rev-parse", f"{CHECKPOINT}^{{commit}}"],
                                  timeout=15).decode().strip()
    require(ref == CHECKPOINT, "public source checkpoint changed")
    raw = subprocess.check_output(["git", "-C", str(repo), "show", f"{CHECKPOINT}:{HELPER}"], timeout=15)
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == HELPER_BLOB,
            "published validator blob changed")
    path = out / "published_filtered_replay.py"
    path.write_bytes(raw)
    spec = importlib.util.spec_from_file_location("published_filtered_replay", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def stage_gate(helper, stage, budget_bytes, endpoint_digest):
    require(stage["source_checkpoint"] == STAGE_CHECKPOINT
            and stage["authored_endpoint_sha256"] == endpoint_digest
            and stage["native_continuous_status"] == "UNKNOWN"
            and stage["parser_git_blob"] == HELPER_BLOB and stage["probe_sha256"] == helper.PROBE
            and stage["original_queries_sha256"] == PINS["original_requests"]
            and stage["original_results_sha256"] == helper.ORACLE, "stage custody pins differ")
    recorded = stage["file_sha256"]
    require((recorded["requests.txt"], recorded["results.tsv"], recorded["budgets.json"]) ==
            (PINS["stage_requests"], PINS["stage_results"], PINS["budgets"]), "stage file identity differs")
    require(sha(budget_bytes) == PINS["budgets"], "budget table bytes differ")
    budgets = json.loads(budget_bytes)
    require(budgets == stage["budget_table"], "stage budget metadata disagrees with table")
    return budgets


def fault_rows(rows, fault):
    if fault == "drop_last_result":
        yield from itertools.islice(rows, 523263)
        return
    edited = False
    for row in rows:
        if fault == "spoof_first_result_id" and not edited:
            row = (b"r" if row[:1] == b"l" else b"l") + row[1:]
            edited = True
        if fault == "rewrite_achieved_tolerance" and row.startswith(b"l:0-1:1:ee:2:20\t"):
            fields = row.rstrip(b"\n").split(b"\t")
            require(fields[6] != b"1e-06", "fault requires actual above-target witness")
            fields[6] = b"1e-06"
            row = b"\t".join(fields) + b"\n"
            edited = True
        yield row
    if fault is not None:
        require(edited, f"fault fixture was not exercised {fault}")


def scan(args, helper, stage, budget_bytes, endpoint_digest, fault):
    budgets = stage_gate(helper, stage, budget_bytes, endpoint_digest)
    denominators = {f"{s}:{w}-{w+1}:{m}:{kind}": count for s in ("l","r")
                    for w in range(8) for m in range(2) for kind,count in helper.GROUPS.items()}
    counters = {key: Counter() for key in denominators}
    digests = {key: tuple(hashlib.sha256() for _ in range(4)) for key in denominators}
    kinds = ("original_requests", "stage_requests", "stage_results", "ordered_identities")
    whole = {key: hashlib.sha256() for key in kinds[:3]}
    witnesses = {key: [] for key in denominators}
    with args.original.open("rb") as baseline, args.queries.open("rb") as requests, args.results.open("rb") as results:
        for index, (original, q, r) in enumerate(itertools.zip_longest(
            baseline, requests, fault_rows(results, fault)
        )):
            require(None not in (original,q,r), f"incomplete row census at source ordinal {index}")
            ident, kind, margin, target = helper.query(q)
            key = ident.decode("ascii").rsplit(":",2)[0]
            require(key in denominators, f"unexpected source query group {key}")
            budget = key.rsplit(":",1)[0]
            require(margin.decode() == budgets[budget]["rounded_separation_m"], f"stage separation {ident!r}")
            fields = q.split(b" ",5)
            fields[2] = original.split(b" ",5)[2]
            require(b" ".join(fields) == original, f"original query identity or coordinates differ at {index}")
            nominal, padded, possible, above, raw = helper.response(r, ident, kind, target)
            counters[key].update(queries=1, nominal_candidates=nominal, padded_candidates=padded,
                                 possible=possible, above_target=above, above_target_possible=above and possible,
                                 possible_outside_nominal=possible and not nominal,
                                 possible_outside_padded=possible and not padded)
            for name, row in zip(kinds[:3], (original,q,r), strict=True):
                whole[name].update(row)
            for h, row in zip(digests[key], (original,q,r,ident+b"\t"+kind+b"\n"), strict=True):
                h.update(row)
            if possible or above:
                witnesses[key].append(dict(source_ordinal=index, query_id=ident.decode(), kind=kind.decode(),
                                           original_request_row_sha256=sha(original), stage_request_row_sha256=sha(q),
                                           stage_result_row_sha256=sha(r), requested_tolerance=target.decode(),
                                           stage_separation=margin.decode(), above_target=above,
                                           **dict(zip(FIELDS,(field.decode() for field in raw[2:]),strict=True))))
    source_hashes = {k: v.hexdigest() for k,v in whole.items()}
    for key, value in source_hashes.items():
        require(value == PINS[key], f"{key} full byte identity differs")
    require(set(stage["groups"]) == set(denominators), "stage group keys disagree")
    output, grouped = Counter(), {}
    for key, count in denominators.items():
        stats = counters[key]
        require(stats["queries"] == count and stats == stage["groups"][key]["motion_margin"],
                f"incomplete or inconsistent census {key}")
        status = LABELS[bool(stats["possible"]),bool(stats["above_target"])]
        output[status] += 1
        grouped[key] = dict(rows=stats, observation=status, evidence_rows=witnesses[key],
                            raw_group_sha256={k: v.hexdigest() for k,v in zip(kinds,digests[key],strict=True)})
    return dict(custody="COMPLETE_PINNED", native_continuous_status="UNKNOWN", source_checkpoint=CHECKPOINT,
                stage_checkpoint=STAGE_CHECKPOINT, source_hashes=source_hashes | {"budgets": sha(budget_bytes)},
                stage_authored_endpoint_sha256=endpoint_digest, probe_sha256=helper.PROBE,
                observation_group_counts=output, groups=grouped)


def evaluate(args, helper, stage, budget_bytes, endpoint_digest, fault=None):
    begun = time.perf_counter()
    try:
        result = scan(args, helper, stage, budget_bytes, endpoint_digest, fault)
    except (RuntimeError, ValueError, OSError, TypeError, KeyError, IndexError) as err:
        result = dict(custody="INCONCLUSIVE", native_continuous_status="UNKNOWN", diagnostic=str(err))
    result["validation_wall_s"] = time.perf_counter() - begun
    return result


def main(args):
    args.out.mkdir()
    try:
        helper = load_helper(args.public, args.out)
        stage_bytes = args.stage.read_bytes()
        stage = json.loads(stage_bytes)
        budget_bytes = args.budgets.read_bytes()
        _, endpoint_digest = read_pose(args.endpoints)
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as err:
        write_json(args.out / "summary.json", dict(custody="INCONCLUSIVE", native_continuous_status="UNKNOWN",
                                                   diagnostic=str(err)))
        return 1
    summary = evaluate(args, helper, stage, budget_bytes, endpoint_digest)
    if summary["custody"] != "COMPLETE_PINNED":
        write_json(args.out / "summary.json", summary)
        return 1
    summary["supplied_stage_receipt_sha256"] = sha(stage_bytes)
    write_json(args.out / "summary.json", summary)
    if args.fault_tests:
        controls = {}
        for fault in ("drop_last_result", "spoof_first_result_id", "rewrite_achieved_tolerance"):
            controls[fault] = evaluate(args, helper, stage, budget_bytes, endpoint_digest, fault)
        wrong = deepcopy(stage)
        wrong["file_sha256"]["results.tsv"] = "0"*64
        controls["spoof_stage_result_pin"] = evaluate(args, helper, wrong, budget_bytes, endpoint_digest)
        controls["unbound_endpoint_receipt"] = evaluate(args, helper, stage, budget_bytes, "0" * 64)
        write_json(args.out / "controls.json", controls)
        require(all(r["custody"] == "INCONCLUSIVE" and "groups" not in r for r in controls.values()),
                "adversarial intake escaped custody gates")
    print(args.out / "summary.json")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("public","stage","budgets","endpoints","original","queries","results","out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--fault-tests", action="store_true")
    sys.exit(main(p.parse_args()))
