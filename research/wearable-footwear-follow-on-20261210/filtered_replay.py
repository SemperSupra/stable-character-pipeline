"""Replay the exact public two-foot candidate subset and verify the full oracle."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time


CHECKPOINT = "9debdc4b52f02d2755ac1f912bb1ebe34d17f9ec"
REQUESTS = "50ccba39656e4181bf55484afcd8c1d465e34a4a82e88872489652c77c5c1899"
ORACLE = "105b85be6641a2c82c3bcd599a3bb4ef41d5171379a2bcc3d4bb655c8b05613f"
CANDIDATES = "8ad524de0d52badf3bb5157cc4cafac0532694c49acd7c6961f68d9b84cd8d7d"
PROBE = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
GROUPS = {"skin_v-shoe_f": 2352, "shoe_v-skin_f": 2960, "ee": 11040}
FULL_ROWS, RETAINED, POSSIBLE, ABOVE = 523264, 14704, 3666, 177
FIELDS = ("ID", "kind", "nominal candidate", "padded candidate", "possible", "time of impact",
          "achieved tolerance", "numeric error")


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def query(line):
    tokens = line.split(None, 5)
    need(line.endswith(b"\n") and len(tokens) == 6 and tokens[1] in (b"vf", b"ee"),
         "malformed request row")
    ident, kind, margin, target, limit, _ = tokens
    need(float(target) == 1e-6 and int(limit) == 2000, f"request tolerance / budget {ident!r}")
    return ident, kind, margin, target


def response(line, ident, kind, target):
    fields = line.rstrip(b"\n").split(b"\t")
    need(line.endswith(b"\n") and len(fields) == 8 and fields[:2] == [ident, kind],
         f"response identity or shape {ident!r}")
    need(all(flag in (b"0", b"1") for flag in fields[2:5]), f"invalid flag {ident!r}")
    nominal, padded, possible = (flag == b"1" for flag in fields[2:5])
    need(nominal <= padded, f"nonmonotone padding flag {ident!r}")
    need(0 <= float(fields[5]) <= 1 if possible else fields[5] == b"inf", f"invalid TOI {ident!r}")
    achieved, error = float(fields[6]), float(fields[7])
    need(math.isfinite(achieved) and achieved > 0 and math.isfinite(error) and error >= 0,
         f"invalid tolerance or error {ident!r}")
    return nominal, padded, possible, achieved > float(target), fields


def stage(requests, oracle, candidates, out):
    totals = Counter()
    groups = defaultdict(Counter)
    kept = set()
    above_rows = []
    first_excluded = None
    hq, hr = hashlib.sha256(), hashlib.sha256()
    out.mkdir()
    with requests.open("rb") as inp, oracle.open("rb") as reference, (
        out / "requests.txt"
    ).open("wb") as filtered, (out / "oracle.tsv").open("wb") as expected:
        for q, r in zip(inp, reference, strict=True):
            ident, kind, margin, target = query(q)
            nominal, padded, possible, above, fields = response(r, ident, kind, target)
            key = ident.decode("ascii").rsplit(":", 2)[0]
            side, window, level, group = key.split(":")
            selected = ident in candidates
            need(kind == (b"ee" if group == "ee" else b"vf") and level in ("0", "1")
                 and float(margin) == (0.0, .002)[int(level)], f"incorrect group kind or margin {ident!r}")
            need(selected or not (possible or above), f"omitted possible or above-target row {ident!r}")
            need(selected == nominal, f"candidate membership differs from oracle {ident!r}")
            count = dict(queries=1, nominal_candidates=nominal, padded_candidates=padded,
                         retained=selected, possible=possible, above_target=above,
                         possible_above_target=possible and above,
                         omitted=not selected, omitted_possible=not selected and possible,
                         omitted_above_target=not selected and above, omitted_padded=not selected and padded)
            totals.update(count)
            groups[key].update(count)
            if selected:
                need(ident not in kept, f"duplicate retained ID {ident!r}")
                kept.add(ident)
                filtered.write(q)
                expected.write(r)
            elif first_excluded is None:
                first_excluded = ident
            if above:
                above_rows.append(dict(id=ident.decode(), possible=possible, target=target.decode(),
                                       achieved=fields[6].decode(), toi=fields[5].decode()))
            hq.update(q)
            hr.update(r)
    keys = {f"{side}:{window}-{window+1}:{margin}:{group}"
            for side in ("l", "r") for window in range(8) for margin in range(2) for group in GROUPS}
    need(set(groups) == keys and all(row["queries"] == GROUPS[key.split(":")[3]] for key,row in groups.items()),
         "full 96-group denominator")
    need(hq.hexdigest() == REQUESTS and hr.hexdigest() == ORACLE, "full request/oracle pin")
    need(kept == candidates and
         (totals["queries"], totals["retained"], totals["possible"], totals["above_target"]) ==
         (FULL_ROWS, RETAINED, POSSIBLE, ABOVE), "candidate or oracle denominator")
    rows_path = out / "above-target.json"
    rows_path.write_text(json.dumps(above_rows, sort_keys=True, indent=2) + "\n")
    return totals, groups, above_rows, first_excluded


def audit(staged, output):
    totals = Counter()
    with (staged / "requests.txt").open("rb") as requests, (staged / "oracle.tsv").open("rb") as oracle, (
        output.open("rb")
    ) as actual:
        for q, r in zip(requests, oracle, strict=True):
            ident, kind, _, target = query(q)
            candidate = actual.readline()
            need(candidate, f"missing result row {ident!r}")
            _, _, possible, above, fields = response(candidate, ident, kind, target)
            if candidate != r:
                other = r.rstrip(b"\n").split(b"\t")
                different = [name for name, a, b in zip(FIELDS, fields, other, strict=True) if a != b]
                raise RuntimeError(f"result field changed {ident!r}: {', '.join(different) or 'line bytes'}")
            totals.update(rows=1, possible=possible, above_target=above, possible_above_target=possible and above)
        need(not actual.readline(), "unexpected extra result row")
    need((totals["rows"], totals["possible"], totals["above_target"]) == (RETAINED, POSSIBLE, ABOVE),
         "retained result denominator")
    return totals


def negatives(args, staged, kept, above_rows, excluded):
    root = args.out / "controls"
    root.mkdir()
    expected = (staged / "oracle.tsv").read_bytes().splitlines(keepends=True)
    by_id = {row.partition(b"\t")[0]: idx for idx,row in enumerate(expected)}
    first_above = above_rows[0]
    target_id = first_above["id"].encode()
    records = []

    def reject(name, fn, check):
        try:
            fn()
        except RuntimeError as err:
            need(check in str(err), f"{name} rejected for the wrong reason: {err}")
            records.append(dict(name=name, rejected=True, diagnostic=str(err)))
        else:
            raise RuntimeError(f"{name} escaped validation")

    reject("missing_possible_candidate", lambda: stage(args.queries, args.oracle, kept - {target_id},
                                                       root / "missing-selection"),
           "omitted possible or above-target row")
    reject("extra_non_candidate", lambda: stage(args.queries, args.oracle, kept | {excluded},
                                                root / "extra-selection"),
           "candidate membership differs from oracle")
    shifted = root / "shifted-output.tsv"
    shifted.write_bytes(b"".join([expected[1], expected[0], *expected[2:]]))
    reject("shifted_result_rows", lambda: audit(staged, shifted), "response identity")
    removed = root / "missing-result.tsv"
    removed.write_bytes(b"".join(expected[:-1]))
    reject("truncated_result", lambda: audit(staged, removed), "missing result row")
    idx = by_id[target_id]
    fields = expected[idx].rstrip(b"\n").split(b"\t")
    fields[6] = first_above["target"].encode()
    altered = root / "changed-achieved-tolerance.tsv"
    altered.write_bytes(b"".join([*expected[:idx], b"\t".join(fields) + b"\n", *expected[idx+1:]]))
    reject("above_target_rewritten_to_target", lambda: audit(staged, altered), "achieved tolerance")
    return records


def run(args):
    started = time.perf_counter()
    need(args.cpu in os.sched_getaffinity(0) and sha(args.probe) == PROBE, "local CPU / exact probe pin")
    candidate_bytes = args.candidates.read_bytes()
    lines = candidate_bytes.splitlines()
    kept = set(lines)
    need(hashlib.sha256(candidate_bytes).hexdigest() == CANDIDATES and candidate_bytes.endswith(b"\n")
         and len(lines) == len(kept) == RETAINED, "exact candidate bytes and unique IDs")
    args.out.mkdir()
    staged = args.out / "subset"
    totals, groups, above_rows, excluded = stage(args.queries, args.oracle, kept, staged)
    timings = {"stage_s": time.perf_counter() - started}
    mark = time.perf_counter()
    output = args.out / "results.tsv"
    with (staged / "requests.txt").open("rb") as inp, output.open("wb") as out:
        subprocess.run(["taskset", "-c", str(args.cpu), str(args.probe.resolve())],
                       stdin=inp, stdout=out, check=True, timeout=60)
    timings["execute_s"] = time.perf_counter() - mark
    mark = time.perf_counter()
    audited = audit(staged, output)
    need(audited["possible_above_target"] == totals["possible_above_target"], "above-target possible count")
    result_hash = sha(output)
    oracle_hash = sha(staged / "oracle.tsv")
    need(result_hash == oracle_hash and sha(args.probe) == PROBE, "retained output or probe bytes changed")
    timings["audit_s"] = time.perf_counter() - mark
    timings["stage_execute_audit_s"] = time.perf_counter() - started

    mark = time.perf_counter()
    controls = negatives(args, staged, kept, above_rows, excluded)
    timings["negative_controls_s"] = time.perf_counter() - mark
    summary = dict(source_checkpoint=CHECKPOINT, full_queries_sha256=REQUESTS, full_oracle_sha256=ORACLE,
                   candidate_ids_sha256=CANDIDATES, probe_sha256=PROBE, cpu=args.cpu,
                   cpu_worker_count=1, comparator_timeout_s=60, groups=groups, totals=totals,
                   result_audit=audited, selected_queries_sha256=sha(staged / "requests.txt"),
                   selected_oracle_sha256=oracle_hash, results_sha256=result_hash,
                   above_target_rows_sha256=sha(staged / "above-target.json"),
                   above_target_first=above_rows[0], controls=controls, timing=timings,
                   selected_queries_bytes=(staged / "requests.txt").stat().st_size,
                   selected_oracle_bytes=(staged / "oracle.tsv").stat().st_size,
                   result_bytes=output.stat().st_size)
    path = args.out / "summary.json"
    path.write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(path)


if __name__ == "__main__":
    try:
        p = argparse.ArgumentParser(description=__doc__)
        for name in ("queries", "oracle", "candidates", "probe", "out"):
            p.add_argument(f"--{name}", type=Path, required=True)
        p.add_argument("--cpu", type=int, required=True)
        run(p.parse_args())
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as err:
        print(f"REJECTED: {err}", file=sys.stderr)
        sys.exit(1)
