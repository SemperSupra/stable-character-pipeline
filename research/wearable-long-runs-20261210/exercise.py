"""Exercise missing, wrong-ID and same-size byte corruption on a completed scratch run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from shard import require_name


HERE = Path(__file__).resolve().parent


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def report(path):
    return json.loads(path.read_bytes())


def fingerprint(path):
    stat = path.stat()
    return stat.st_ino, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(args):
    work = args.work.resolve(strict=True)
    trial = work / require_name(args.run)
    need(not trial.is_symlink() and trial.is_dir(), "fault controls require a scratch run directory")
    shards = [trial / f"results-{index:02d}.tsv" for index in range(4)]
    need(all(path.is_file() and not path.is_symlink() for path in shards),
         "fault controls require regular copied result shards")
    evidence = trial / "fault-controls"
    evidence.mkdir()
    oracle = args.oracle.resolve(strict=True)
    probe = args.probe.resolve(strict=True)

    def cli(tag, arguments, expected_error=None):
        output = subprocess.run([sys.executable, "-B", str(HERE / "shard.py"), *arguments],
                                capture_output=True, text=True)
        (evidence / f"{tag}.stdout.txt").write_text(output.stdout)
        (evidence / f"{tag}.stderr.txt").write_text(output.stderr)
        if expected_error is None:
            need(output.returncode == 0, f"{tag} failed unexpectedly: {output.stderr}")
        else:
            need(output.returncode == 1 and expected_error in output.stderr,
                 f"{tag} failed to block: {output.returncode} {output.stderr}")
        return {"tag": tag, "exit": output.returncode, "stderr": output.stderr.strip()}

    def denied_join(tag, expected_error):
        record = cli(tag, ["join", work, args.run, oracle, "--label", tag], expected_error)
        need(not any((trial / f"joined-{tag}.{ext}").exists() for ext in ("tsv", "json")),
             f"{tag} published output")
        return record | {"published_output": False}

    def recover(tag, missing, repair=False):
        before = {i: fingerprint(path) for i,path in enumerate(shards) if i != missing}
        options = ["run", work, args.run, probe, "--workers", "1", "--cpus", str(args.cpu), "--attempt", tag]
        if repair:
            options.append("--repair")
        cli(tag, options)
        receipt = report(trial / f"run-{tag}.json")
        need(receipt["reused"] == list(before)
             and [row["index"] for row in receipt["completed"]] == [missing], f"{tag} recovery scope")
        need(before == {i: fingerprint(shards[i]) for i in before}, f"{tag} rewrote healthy results")
        return receipt

    # Move one committed output aside without touching the original query or oracle.
    saved = evidence / "saved-results-01.tsv"
    expected_missing_sha = fingerprint(shards[1])[2]
    shards[1].replace(saved)
    missing = denied_join("missing", "missing result shard 1")
    missing_recovery = recover("restore-missing", 1)
    need(fingerprint(shards[1])[2] == expected_missing_sha, "missing shard changed after recovery")

    # First change an identifier, then alter a content flag while preserving IDs and length.
    original = shards[2].read_bytes()
    (evidence / "saved-results-02.tsv").write_bytes(original)
    shards[2].write_bytes((b"x" if original[:1] != b"x" else b"y") + original[1:])
    wrong_identity = denied_join("wrong-identity", "result identity in shard 2 at row 0")
    first = original.index(b"\t")
    second = original.index(b"\t", first + 1)
    flag = second + 1
    need(original[flag:flag + 1] in (b"0", b"1"), "unable to inject fixed-length flag mutation")
    altered = original[:flag] + (b"1" if original[flag:flag + 1] == b"0" else b"0") + original[flag + 1:]
    shards[2].write_bytes(altered)
    wrong_bytes = denied_join("wrong-bytes", "result bytes in shard 2")
    invalid_resume = cli("invalid-resume", ["run", work, args.run, probe, "--workers", "1",
                                           "--cpus", str(args.cpu), "--attempt", "invalid-resume"],
                         "result bytes in shard 2")
    need(not (trial / "run-invalid-resume.json").exists(), "invalid resume published a success receipt")
    repair = recover("repair-bytes", 2, repair=True)
    need(shards[2].read_bytes() == original, "corrupt shard changed after repair")
    cli("recovered", ["join", work, args.run, oracle, "--label", "recovered"])
    recovery = report(trial / "joined-recovered.json")
    need(recovery["exact_oracle_bytes"], "recovery did not match oracle")
    value = {"controls": [missing, wrong_identity, wrong_bytes, invalid_resume],
             "missing_recovery": missing_recovery, "corrupt_recovery": repair, "join_recovery": recovery}
    out = evidence / "receipt.json"
    out.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("run")
    parser.add_argument("oracle", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    exercise(parser.parse_args())
