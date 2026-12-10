"""Rehearse the fixed public R11 batch with one fresh Blender child per case."""
import argparse
from contextlib import suppress
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time


CHECKPOINT = "340e2f7bebd5a7d8b1a840a84bcec53ff3e25775"
BLENDER_SHA = "aad8ce949a2e411cbf84eb993a68e2191b39a28a0f63c6dc9e1ca4f4a3a9fbd7"
HARNESS = "research/wearable-long-runs-20261210/bench_threads.py"
PINS = {
    HARNESS: "20c2d1c8b3821f9413114970f8888218b186bf09",
    "research/garment-r11-native-body-anchor-20261210/native_body_anchor.py": "270492a3e65e09878630c0e019624e3874294b16",
    "research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py": "fdd960723710a76a6e7451e7a2a6d5c788ce6d3d",
}
ORACLES = {
    16: ("7ed59b0d26fff514fc4973c8278cfe852378fd2bed303a5caaa77c690c1a7b56",
         "023cbad294578ddfc3c9d6606e0065e962a99fb5b10642523704c3315b5f852e"),
    24: ("43646031cf667c9e614be60da66a69c9db191e3167bcce8a0573d827912681f3",
         "70404e27f47b5c29c57be2ca4d4be7355c080d46089ad6aa75efa23a40c701f8"),
}
BATCH = (16, 24, 16, 24)
JOB_LIMIT = 90.0
CASE_LIMIT = 20.0
PASS, FAIL, PENDING = "EXECUTED_PASSED", "EXECUTED_FAILED", "NOT_EXECUTED_UNCLASSIFIED"


def need(value, message):
    if not value:
        raise RuntimeError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def source_path(path):
    return Path(Path(path).name) if path == HARNESS else Path(path)


def observe_stage(stage, blender):
    files = {}
    for origin, expected in PINS.items():
        path = stage / source_path(origin)
        observed = blob(path.read_bytes())
        mode = stat.S_IMODE(path.stat().st_mode)
        need(observed == expected and mode == 0o444, f"staged source pin {origin}")
        files[str(path.relative_to(stage))] = dict(git_blob=observed, mode=oct(mode), bytes=path.stat().st_size)
    need(stat.S_IMODE(stage.stat().st_mode) == 0o555, "stage directory is writable")
    identity = blender.stat()
    return dict(sources=files, executable=str(blender), executable_bytes=identity.st_size,
                executable_inode=identity.st_ino, executable_mtime_ns=identity.st_mtime_ns)


def stage_once(repo, blender, venue):
    start = time.monotonic()
    stage = venue / "stage"
    stage.mkdir(parents=True)
    need(subprocess.check_output(["git", "-C", str(repo), "rev-parse", f"{CHECKPOINT}^{{commit}}"],
                                 timeout=10).decode().strip() == CHECKPOINT, "public checkpoint pin")
    for origin, expected in PINS.items():
        raw = subprocess.check_output(["git", "-C", str(repo), "show", f"{CHECKPOINT}:{origin}"], timeout=10)
        need(blob(raw) == expected, f"public source blob {origin}")
        output = stage / source_path(origin)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(raw)
        output.chmod(0o444)
    for folder in sorted((path for path in stage.rglob("*") if path.is_dir()),
                         key=lambda path: len(path.parts), reverse=True):
        folder.chmod(0o555)
    stage.chmod(0o555)
    stage_s = time.monotonic() - start
    acquire = time.monotonic()
    need(sha(blender) == BLENDER_SHA, "exact local Blender dependency")
    acquire_s = time.monotonic() - acquire
    result = dict(checkpoint=CHECKPOINT, source_stage_s=stage_s, local_executable_pin_s=acquire_s,
                  blender_sha256=BLENDER_SHA, **observe_stage(stage, blender))
    write_json(venue / "setup.json", result)
    return stage, result


def launch(command, logfile, directory, deadline, env):
    begin = time.monotonic()
    if begin >= deadline:
        return dict(pid=None, returncode=None, deadline=True, wall_s=0.0)
    with logfile.open("wb") as stream:
        with subprocess.Popen(command, cwd=directory, env=env, stdout=stream, stderr=subprocess.STDOUT,
                              start_new_session=True) as process:
            try:
                process.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                return dict(pid=process.pid, returncode=process.returncode, deadline=True,
                            wall_s=time.monotonic() - begin)
            return dict(pid=process.pid, returncode=process.returncode, deadline=False,
                        wall_s=time.monotonic() - begin)


def audit(stage, path, n, cpu):
    for name in ("coords.f32", "r11.log", "capture.json"):
        need((path / name).is_file(), f"incomplete case, missing {name}")
    geometry, receipt = (sha(path / key) for key in ("coords.f32", "r11.log"))
    need((geometry, receipt) == ORACLES[n], "published indexed or scalar identity")
    capture = json.loads((path / "capture.json").read_bytes())
    need((capture["geometry_sha256"], capture["receipt_sha256"], capture["scalar_coordinates"],
          capture["chronological_frames"], capture["affinity"]) == (geometry, receipt, 3888*n, 216, [cpu]),
         "complete capture receipt and affinity")
    spec = importlib.util.spec_from_file_location("published_bench_threads", stage / source_path(HARNESS))
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    native.validate_sources()
    metrics = native.verify(path, n)
    write_json(path / "audit.json", dict(n=n, geometry_sha256=geometry, receipt_sha256=receipt,
                                        chronological_frames=216, scalar_coordinates=3888*n,
                                        independent_metrics=metrics))


def audit_command(stage, path, n, cpu):
    return [sys.executable, "-B", str(Path(__file__).resolve()), "audit", str(stage), str(path), str(n), str(cpu)]


def case(stage, blender, path, n, cpu, deadline, limit, reference=None):
    begin = time.monotonic()
    deadline = min(deadline, begin + limit)
    path.mkdir()
    env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}
    for suffix in ("CONFIG", "SCRIPTS", "DATAFILES"):
        directory = path / suffix.lower()
        directory.mkdir()
        env[f"BLENDER_USER_{suffix}"] = str(directory)
    command = ["taskset", "-c", str(cpu), str(blender), "--background", "--disable-autoexec", "--threads", "1",
               "--python-exit-code", "12", "--python", str(stage / source_path(HARNESS)),
               "--", str(n), str(cpu), str(path)]
    captured = launch(command, path / "capture.stdout", path, deadline, env)
    result = dict(n=n, status=FAIL, per_case_limit_s=limit, capture=captured, args=command)
    if captured["deadline"]:
        result["failure"] = "capture deadline"
    elif captured["returncode"] != 0:
        result["failure"] = "capture nonzero exit"
    else:
        checked = launch(audit_command(stage, path, n, cpu), path / "audit.stdout", path, deadline, env)
        result["audit"] = checked
        if checked["deadline"]:
            result["failure"] = "audit deadline"
        elif checked["returncode"] != 0 or not (path / "audit.json").is_file():
            result["failure"] = "audit rejected case"
        else:
            keys = ("coords.f32", "r11.log", "audit.json")
            exact = reference is None or all((path / key).read_bytes() == (reference / key).read_bytes()
                                             for key in keys)
            result["reference_byte_parity"] = exact if reference is not None else None
            if exact and time.monotonic() < deadline:
                result["status"] = PASS
                result["sha256"] = {key: sha(path / key) for key in keys}
            else:
                result["failure"] = "reference mismatch" if not exact else "case deadline before acceptance"
    result["case_wall_s"] = time.monotonic() - begin
    write_json(path / "case-status.json", result)
    return result


def queue(stage, blender, out, order, cpu, deadline, references, limits=None):
    begun = time.monotonic()
    out.mkdir()
    records = []
    failed = False
    for i, n in enumerate(order):
        label = f"{i + 1:02d}-n{n}"
        if failed or time.monotonic() >= deadline:
            records.append(dict(n=n, folder=label, status=PENDING, failure="queue stopped before dispatch"))
            failed = True
            continue
        row = case(stage, blender, out / label, n, cpu, deadline,
                   CASE_LIMIT if limits is None else limits[i], references.get(n))
        records.append(dict(folder=label, **row))
        failed = row["status"] != PASS
    result = dict(order=order, status=FAIL if failed else PASS, entries=records,
                  queue_wall_s=time.monotonic() - begun)
    write_json(out / "queue-status.json", result)
    return result


def rehearse(args):
    repo, blender, root = (path.resolve() for path in (args.repo, args.blender, args.out))
    need(args.cpu in os.sched_getaffinity(0) and os.access(blender, os.X_OK), "local CPU or executable unavailable")
    root.mkdir()
    refs, standalone = {}, {}
    for n in (16, 24):
        begun = time.monotonic()
        venue = root / f"isolated-n{n}"
        stage, setup = stage_once(repo, blender, venue)
        result = queue(stage, blender, venue / "cases", (n,), args.cpu, begun + JOB_LIMIT, {})
        need(result["status"] == PASS, f"isolated reference n{n} failed")
        refs[n] = venue / "cases" / f"01-n{n}"
        standalone[n] = dict(setup=setup, queue=result, venue_wall_s=time.monotonic() - begun)
    begun = time.monotonic()
    venue = root / "prepared"
    stage, setup = stage_once(repo, blender, venue)
    prepared = queue(stage, blender, venue / "cases", BATCH, args.cpu, begun + JOB_LIMIT, refs)
    prepared_wall_s = time.monotonic() - begun
    need(prepared["status"] == PASS and all(row["reference_byte_parity"] for row in prepared["entries"]),
         "finite prepared batch did not qualify")
    failed = queue(stage, blender, venue / "failed-control", (16, 17, 24), args.cpu,
                   time.monotonic() + JOB_LIMIT, refs)
    need([r["status"] for r in failed["entries"]] == [PASS, FAIL, PENDING]
         and failed["entries"][1]["capture"]["returncode"] == 12
         and not (venue / "failed-control/03-n24").exists(), "published n17 fail-fast control")
    timed = queue(stage, blender, venue / "deadline-control", (24,16), args.cpu,
                  time.monotonic() + JOB_LIMIT, refs, limits=(.20, CASE_LIMIT))
    expired = timed["entries"][0]
    need([r["status"] for r in timed["entries"]] == [FAIL, PENDING]
         and expired["capture"]["deadline"] and expired["capture"]["pid"] is not None
         and expired["capture"]["returncode"] == -signal.SIGKILL
         and not (venue / "deadline-control/02-n16").exists(), "incomplete child deadline control")
    incomplete = venue / "incomplete-controls"
    incomplete.mkdir()
    for artifact in ("coords.f32", "r11.log"):
        (incomplete / artifact).write_bytes((refs[16] / artifact).read_bytes())
    missing = launch(audit_command(stage, incomplete, 16, args.cpu), incomplete / "audit.stdout",
                     incomplete, time.monotonic() + CASE_LIMIT, os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
    need(missing["returncode"] == 1 and not (incomplete / "audit.json").exists(), "incomplete artifact control")
    check = time.monotonic()
    for name, context in ((f"isolated-n{n}", standalone[n]["setup"]) for n in (16,24)):
        need(all(observe_stage(root / name / "stage", blender)[k] == context[k]
                 for k in ("sources", "executable_inode", "executable_mtime_ns")), f"immutable inputs {name}")
    observed = observe_stage(stage, blender)
    need(all(observed[k] == setup[k] for k in observed) and sha(blender) == BLENDER_SHA,
         "immutable common prepared inputs")
    pids = [r["capture"]["pid"] for r in prepared["entries"]]
    need(len(pids) == len(set(pids)), "fresh child PID census")
    report = dict(checkpoint=CHECKPOINT, blender_sha256=BLENDER_SHA, cpu=args.cpu,
                  job_limit_s=JOB_LIMIT, case_limit_s=CASE_LIMIT, standalone=standalone,
                  prepared=dict(setup=setup, queue=prepared, venue_wall_s=prepared_wall_s),
                  controls=dict(failed_case=failed, partial_deadline=timed, missing_artifact=missing),
                  post_run_pin_check_s=time.monotonic() - check)
    write_json(root / "receipt.json", report)
    print(root / "receipt.json")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "audit":
            _, _, workspace, output, resolution, affinity = sys.argv
            audit(Path(workspace), Path(output), int(resolution), int(affinity))
        else:
            p = argparse.ArgumentParser(description=__doc__)
            for field in ("repo", "blender", "out"):
                p.add_argument(f"--{field}", required=True, type=Path)
            p.add_argument("--cpu", required=True, type=int)
            rehearse(p.parse_args())
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as err:
        print(f"REJECTED: {err}", file=sys.stderr)
        sys.exit(1)
