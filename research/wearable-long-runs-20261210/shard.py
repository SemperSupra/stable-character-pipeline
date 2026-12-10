"""Stage, resume and join the exact public two-foot affine comparator corpus."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


CHECKPOINT = "589f218b02237dc6e77e10f78e87e2d035007876"
QUERY = "50ccba39656e4181bf55484afcd8c1d465e34a4a82e88872489652c77c5c1899"
ORACLE = "105b85be6641a2c82c3bcd599a3bb4ef41d5171379a2bcc3d4bb655c8b05613f"
PROBE = "470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781"
LINES = 523264
SHARDS = 4
LINES_PER_SHARD = LINES // SHARDS
BLOCK = 1024 * 1024
BASE = {"checkpoint": CHECKPOINT, "query_sha256": QUERY, "oracle_sha256": ORACLE,
        "probe_sha256": PROBE, "lines": LINES}
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def elapsed(start):
    return time.perf_counter() - start


def identity(row, separator):
    need(row.endswith(b"\n"), "missing line or newline")
    token, sep, remainder = row.partition(separator)
    kind, sep2, _ = remainder.partition(separator)
    need(bool(token and sep and sep2) and kind in (b"vf", b"ee"), "malformed query/result identity")
    return token + b"\t" + kind + b"\n"


def query_name(work, shard):
    return work / f"queries-{shard:02d}.txt"


def result_name(run, shard):
    return run / f"results-{shard:02d}.tsv"


@contextmanager
def temporary(path):
    with tempfile.NamedTemporaryFile(prefix=path.name + ".", suffix=".partial",
                                     dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def write_json(path, value):
    with temporary(path) as output:
        output.write((json.dumps(value, sort_keys=True, indent=2) + "\n").encode())


@contextmanager
def locked(work):
    with (work / ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def require_name(name):
    need(NAME.fullmatch(name) is not None, f"invalid result label {name!r}")
    return name


def storage(files):
    stats = [path.stat() for path in files]
    return {"logical_bytes": sum(stat.st_size for stat in stats),
            "allocated_bytes": sum(stat.st_blocks * 512 for stat in stats)}


def stage(args):
    started = time.perf_counter()
    need(sha(args.probe) == PROBE, "probe executable SHA-256 pin")
    args.work.mkdir()
    full_query, full_result = hashlib.sha256(), hashlib.sha256()
    shard_rows = []
    seen = set()
    with args.queries.open("rb") as queries, args.oracle.open("rb") as oracle:
        for index in range(SHARDS):
            ids, qhash, rhash = (hashlib.sha256() for _ in range(3))
            begin = index * LINES_PER_SHARD
            row = {"index": index, "start": begin, "stop": begin + LINES_PER_SHARD,
                   "query_bytes": 0, "oracle_bytes": 0}
            with temporary(query_name(args.work, index)) as output:
                for offset in range(LINES_PER_SHARD):
                    q, r = queries.readline(), oracle.readline()
                    ident = identity(q, b" ")
                    need(ident == identity(r, b"\t"), f"oracle identity at line {begin + offset}")
                    query_id = ident.partition(b"\t")[0]
                    need(query_id not in seen, f"duplicate identifier at line {begin + offset}")
                    seen.add(query_id)
                    if offset == 0:
                        row["first_id"] = query_id.decode("ascii")
                    if offset == LINES_PER_SHARD - 1:
                        row["last_id"] = query_id.decode("ascii")
                    ids.update(ident)
                    qhash.update(q)
                    rhash.update(r)
                    full_query.update(q)
                    full_result.update(r)
                    row["query_bytes"] += len(q)
                    row["oracle_bytes"] += len(r)
                    output.write(q)
            row.update(ids_sha256=ids.hexdigest(), query_sha256=qhash.hexdigest(), oracle_sha256=rhash.hexdigest())
            shard_rows.append(row)
        need(not queries.read(1) and not oracle.read(1), "source line census exceeds pin")
    need(full_query.hexdigest() == QUERY and full_result.hexdigest() == ORACLE, "full input or oracle SHA-256 pin")
    manifest = args.work / "manifest.json"
    write_json(manifest, BASE | {"shards": shard_rows})
    stats = {"stage_wall_s": elapsed(started), "manifest_sha256": sha(manifest),
             "staged_queries": storage([query_name(args.work, n) for n in range(SHARDS)]),
             "immutable_inputs": storage([args.queries, args.oracle]), "manifest_bytes": manifest.stat().st_size}
    write_json(args.work / "stage-receipt.json", stats)
    print(json.dumps(stats, sort_keys=True))


def manifest_at(work):
    raw = (work / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    need(all(manifest[k] == v for k,v in BASE.items()), "manifest source pins")
    rows = manifest["shards"]
    need(len(rows) == SHARDS, "manifest shard census")
    for n,row in enumerate(rows):
        need((row["index"], row["start"], row["stop"]) == (n, n * LINES_PER_SHARD, (n + 1) * LINES_PER_SHARD),
             f"manifest range {n}")
    return rows, hashlib.sha256(raw).hexdigest()


def inspect(query, row, result=None):
    """Check all staged lines and optional result without altering either file."""
    qhash, ids, rhash = (hashlib.sha256() for _ in range(3))
    query_bytes = result_bytes = 0
    expected = row["stop"] - row["start"]
    if result is not None:
        need(result.is_file(), f"missing result shard {row['index']}")
    with query.open("rb") as source, (
        result.open("rb") if result is not None else nullcontext()
    ) as reply:
        for n in range(expected):
            q = source.readline()
            ident = identity(q, b" ")
            if n in (0, expected - 1):
                key = "first_id" if n == 0 else "last_id"
                need(ident.partition(b"\t")[0].decode("ascii") == row[key], f"{key} in shard {row['index']}")
            ids.update(ident)
            qhash.update(q)
            query_bytes += len(q)
            if reply is not None:
                r = reply.readline()
                need(ident == identity(r, b"\t"), f"result identity in shard {row['index']} at row {n}")
                rhash.update(r)
                result_bytes += len(r)
        need(not source.read(1) and (reply is None or not reply.read(1)), f"extra rows in shard {row['index']}")
    need(query_bytes == row["query_bytes"] and qhash.hexdigest() == row["query_sha256"]
         and ids.hexdigest() == row["ids_sha256"], f"query bytes or IDs in shard {row['index']}")
    if result is not None:
        need(result_bytes == row["oracle_bytes"] and rhash.hexdigest() == row["oracle_sha256"],
             f"result bytes in shard {row['index']}")


def run_one(work, run_dir, probe, row, cpu, epoch):
    started = time.perf_counter()
    index = row["index"]
    query, result = query_name(work, index), result_name(run_dir, index)
    inspect(query, row)
    input_verified = time.perf_counter()
    with temporary(result) as output, query.open("rb") as stream:
        solver_start = time.perf_counter()
        subprocess.run(["taskset", "-c", str(cpu), str(probe.resolve())],
                       stdin=stream, stdout=output, check=True)
        solver_end = time.perf_counter()
        output.flush()
        inspect(query, row, Path(output.name))
    return {"index": index, "cpu": cpu, "query_check_s": input_verified - started,
            "solver_s": solver_end - solver_start, "solver_begin_from_run_s": solver_start - epoch,
            "output_check_publish_s": elapsed(solver_end), "shard_wall_s": elapsed(started),
            "result_bytes": result.stat().st_size, "result_sha256": row["oracle_sha256"]}


def run(args):
    epoch = time.perf_counter()
    need(sha(args.probe) == PROBE, "probe executable SHA-256 pin")
    cpus = tuple(int(c) for c in args.cpus.split(","))
    need(len(cpus) == args.workers and len(set(cpus)) == len(cpus)
         and set(cpus) <= os.sched_getaffinity(0), "one distinct admitted CPU per worker")
    scope = sorted(set(args.only if args.only is not None else range(SHARDS)))
    run_dir = args.work / require_name(args.name)
    with locked(args.work):
        rows, manifest_sha = manifest_at(args.work)
        run_dir.mkdir(exist_ok=True)
        report = run_dir / f"run-{require_name(args.attempt)}.json"
        need(not report.exists(), "run receipt already exists")
        pending, reused, repairing = [], [], []
        verification_start = time.perf_counter()
        for index in scope:
            result = result_name(run_dir, index)
            if not result.exists():
                pending.append(index)
                continue
            try:
                inspect(query_name(args.work, index), rows[index], result)
            except RuntimeError as err:
                if not args.repair:
                    raise
                repairing.append({"index": index, "previous_error": str(err)})
                pending.append(index)
            else:
                reused.append(index)
        existing_check_s = elapsed(verification_start)

        def lane(indices, cpu):
            return [run_one(args.work, run_dir, args.probe, rows[index], cpu, epoch) for index in indices]

        workers_started = time.perf_counter()
        active = min(args.workers, len(pending))
        done = []
        if active:
            with ThreadPoolExecutor(max_workers=active) as pool:
                tasks = [pool.submit(lane, pending[i::active], cpus[i]) for i in range(active)]
                for task in tasks:
                    done.extend(task.result())
        workers_wall_s = elapsed(workers_started)
        values = {"manifest_sha256": manifest_sha, "selected_shards": scope, "reused": reused,
                  "requested_workers": args.workers, "active_workers": active, "cpu_affinity": cpus,
                  "repairs": repairing, "completed": sorted(done, key=lambda row: row["index"]),
                  "existing_outputs_check_wall_s": existing_check_s, "workers_wall_s": workers_wall_s,
                  "run_wall_s": elapsed(epoch),
                  "committed_shards": storage(sorted(run_dir.glob("results-??.tsv")))}
        write_json(report, values)
        print(json.dumps(values, sort_keys=True))


def join(args):
    started = time.perf_counter()
    with locked(args.work):
        rows, manifest_sha = manifest_at(args.work)
        run_dir = args.work / require_name(args.name)
        target = run_dir / f"joined-{require_name(args.label)}.tsv"
        report = target.with_suffix(".json")
        need(not target.exists() and not report.exists(), "join output already exists")
        checked = time.perf_counter()
        inputs = [result_name(run_dir, row["index"]) for row in rows]
        for row, path in zip(rows, inputs, strict=True):
            inspect(query_name(args.work, row["index"]), row, path)
        verify_wall_s = elapsed(checked)
        compare_start = time.perf_counter()
        digest = hashlib.sha256()
        with temporary(target) as output, args.oracle.open("rb") as oracle:
            for path in inputs:
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(BLOCK), b""):
                        need(block == oracle.read(len(block)), "joined bytes differ from raw oracle")
                        digest.update(block)
                        output.write(block)
            need(not oracle.read(1) and digest.hexdigest() == ORACLE, "joined SHA-256 oracle pin")
        values = {"manifest_sha256": manifest_sha, "lines": LINES, "exact_oracle_bytes": True,
                  "sha256": digest.hexdigest(), "validate_shards_wall_s": verify_wall_s,
                  "compare_join_publish_wall_s": elapsed(compare_start), "join_wall_s": elapsed(started),
                  "joined": storage([target]), "committed_shards": storage(inputs)}
        write_json(report, values)
        print(json.dumps(values, sort_keys=True))


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    staging = commands.add_parser("stage")
    staging.add_argument("work", type=Path)
    staging.add_argument("queries", type=Path)
    staging.add_argument("oracle", type=Path)
    staging.add_argument("probe", type=Path)
    staging.set_defaults(action=stage)
    execute = commands.add_parser("run")
    execute.add_argument("work", type=Path)
    execute.add_argument("name")
    execute.add_argument("probe", type=Path)
    execute.add_argument("--workers", type=int, choices=range(1, SHARDS + 1), required=True)
    execute.add_argument("--cpus", required=True)
    execute.add_argument("--only", type=int, choices=range(SHARDS), nargs="+")
    execute.add_argument("--repair", action="store_true")
    execute.add_argument("--attempt", required=True)
    execute.set_defaults(action=run)
    combine = commands.add_parser("join")
    combine.add_argument("work", type=Path)
    combine.add_argument("name")
    combine.add_argument("oracle", type=Path)
    combine.add_argument("--label", required=True)
    combine.set_defaults(action=join)
    return root


if __name__ == "__main__":
    try:
        options = parser().parse_args()
        options.action(options)
    except (RuntimeError, ValueError, OSError, TypeError, KeyError, subprocess.SubprocessError) as err:
        print(f"REJECTED: {err}", file=sys.stderr)
        sys.exit(1)
