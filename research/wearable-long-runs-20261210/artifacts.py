"""Measure deterministic lossless archive round trips on the three public receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import tarfile
import tempfile
import time


NAMES = ("narrow-summary.json", "queries.txt", "results.tsv")
PINNED = {
    "narrow-summary.json": (24560, "74a74d6d2722228710a571d98d41337bbfe1ee68ef9801bdbed49534a1280a3c"),
    "queries.txt": (257914714, "50ccba39656e4181bf55484afcd8c1d465e34a4a82e88872489652c77c5c1899"),
    "results.tsv": (41557051, "105b85be6641a2c82c3bcd599a3bb4ef41d5171379a2bcc3d4bb655c8b05613f"),
}
CODECS = {
    "gzip1": (".tar.gz", ("gzip", "-n", "-1", "-c"), ("gzip", "-dc"), ("gzip", "-t")),
    "gzip6": (".tar.gz", ("gzip", "-n", "-6", "-c"), ("gzip", "-dc"), ("gzip", "-t")),
    "xz1": (".tar.xz", ("xz", "-T1", "-1", "--check=crc64", "-c"), ("xz", "-dc"), ("xz", "-t")),
}
BLOCK = 1024 * 1024


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def elapsed(function):
    start = time.perf_counter()
    self_start = time.process_time()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    function()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(wall_s=time.perf_counter() - start,
                cpu_s=time.process_time() - self_start + after.ru_utime - children.ru_utime
                + after.ru_stime - children.ru_stime)


def stats(rows):
    return {f"median_{key}": statistics.median(row[key] for row in rows) for key in ("wall_s", "cpu_s")}


def archive_to_files(path, decoder, expected, destination=None):
    """Check all declared payload bytes and complete decompressor exit."""
    process = subprocess.Popen([*decoder, str(path)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        index = 0
        with tarfile.open(fileobj=process.stdout, mode="r|", bufsize=BLOCK) as archive:
            for member in archive:
                need(index < len(NAMES) and member.name == NAMES[index] and member.isfile(),
                     "unexpected member, order or archive type")
                name = NAMES[index]
                size, expected_hash = expected[name]
                need(member.size == size, f"incorrect member size {name}")
                with archive.extractfile(member) as reader:
                    digest = hashlib.sha256()
                    seen = 0
                    writer = (destination / name).open("xb") if destination is not None else None
                    try:
                        while block := reader.read(BLOCK):
                            digest.update(block)
                            seen += len(block)
                            if writer is not None:
                                writer.write(block)
                    finally:
                        if writer is not None:
                            writer.close()
                need(seen == size and digest.hexdigest() == expected_hash, f"member digest mismatch {name}")
                index += 1
        need(index == len(NAMES), "incomplete tar membership")
        # A tar reader can stop at its end marker before a decoder checks its CRC or footer.
        while process.stdout.read(BLOCK):
            pass
        need(process.wait() == 0, "codec test rejected stream")
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        process.stdout.close()


def reject(path, decoder, manifest):
    try:
        archive_to_files(path, decoder, manifest)
    except (RuntimeError, tarfile.TarError, EOFError) as error:
        return str(error)
    raise RuntimeError(f"invalid artifact accepted: {path.name}")


def benchmark(args):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = args.input.resolve()
    observed = {name: ((source / name).stat().st_size, sha(source / name)) for name in NAMES}
    for name in ("queries.txt", "results.tsv"):
        need(observed[name] == PINNED[name], f"{name} differs from the frozen public affine receipts")
    summary = json.loads((source / "narrow-summary.json").read_bytes())
    need(summary["requests_sha256"] == observed["queries.txt"][1] and
         summary["results_sha256"] == observed["results.tsv"][1] and summary["totals"]["queries"] == 523264,
         "summary does not bind the frozen request and result census")
    raw_bytes = sum(item[0] for item in observed.values())
    raw_tar = out / "bundle.tar"
    tar_command = ("tar", "--format=ustar", "--mtime=@0", "--owner=0", "--group=0", "--numeric-owner",
                   "--mode=0644", "-C", str(source), "-cf", str(raw_tar), *NAMES)
    tar_meas = elapsed(lambda: subprocess.run(tar_command, check=True))
    for name in NAMES:
        size, declared = observed[name]
        need((source / name).stat().st_size == size and sha(source / name) == declared, "input changed during tar")

    verify_raw = []
    for _ in range(args.repeats):
        def check_files():
            for name in NAMES:
                need(sha(source / name) == observed[name][1], "raw source hash changed")
        verify_raw.append(elapsed(check_files))

    result = dict(raw_bytes=raw_bytes, inputs=observed, affinity=sorted(os.sched_getaffinity(0)),
                  frozen_summary_match=observed["narrow-summary.json"] == PINNED["narrow-summary.json"],
                  nice=os.niceness(0) if hasattr(os, "niceness") else os.getpriority(os.PRIO_PROCESS, 0),
                  warm_raw_sha256=stats(verify_raw), repeats=args.repeats,
                  normalized_tar=dict(bytes=raw_tar.stat().st_size, sha256=sha(raw_tar), command=tar_command,
                                      measured=tar_meas), codecs={})
    for name, (extension, encode, decode, test) in CODECS.items():
        archive = out / (name + extension)
        enc, integrity, verifies, restores = [], [], [], []
        hashes = set()
        for index in range(args.repeats):
            target = archive if index == 0 else out / ("repro-" + name + extension)

            def compress():
                with target.open("wb") as stream:
                    subprocess.run([*encode, str(raw_tar)], stdout=stream, check=True)

            enc.append(elapsed(compress))
            hashes.add(sha(target))
            if index:
                target.unlink()
            integrity.append(elapsed(lambda: subprocess.run([*test, str(archive)], check=True)))
            verifies.append(elapsed(lambda: archive_to_files(archive, decode, observed)))
            with tempfile.TemporaryDirectory(dir=out, prefix=f"restore-{name}-") as path:
                dest = Path(path)
                restores.append(elapsed(lambda: archive_to_files(archive, decode, observed, dest)))
                need({item.name for item in dest.iterdir()} == set(NAMES), "restored membership differs")
                need(all((dest / file).stat().st_size == observed[file][0]
                         and sha(dest / file) == observed[file][1] for file in NAMES), "disk restore differs")

        need(len(hashes) == 1, f"{name} archive bytes differ when regenerated")
        mutated = out / ("corrupt-" + name + extension)
        shutil.copyfile(archive, mutated)
        with mutated.open("r+b") as stream:
            middle = archive.stat().st_size // 2
            stream.seek(middle)
            byte = stream.read(1)
            stream.seek(middle)
            stream.write(bytes([byte[0] ^ 0x40]))
        corrupt_error = reject(mutated, decode, observed)
        with mutated.open("wb") as stream:
            with archive.open("rb") as reader:
                shutil.copyfileobj(reader, stream)
            stream.truncate(archive.stat().st_size - 16)
        truncated_error = reject(mutated, decode, observed)
        mutated.unlink()
        mismatched_manifest = dict(observed)
        mismatched_manifest[NAMES[0]] = (observed[NAMES[0]][0], "0" * 64)
        digest_error = reject(archive, decode, mismatched_manifest)
        result["codecs"][name] = dict(
            bytes=archive.stat().st_size, sha256=hashes.pop(),
            ratio=archive.stat().st_size / raw_bytes, encode=encode, decode=decode, integrity_command=test,
            compress=stats(enc), codec_integrity=stats(integrity), verify_against_manifest=stats(verifies),
            verified_restore=stats(restores), trials=dict(compress=enc, codec_integrity=integrity,
                                                        verify=verifies, restore=restores),
            corrupt_rejected=corrupt_error, truncated_rejected=truncated_error,
            manifest_mismatch_rejected=digest_error,
        )
        print(f"{name}: {result['codecs'][name]['bytes']} bytes; exact restores and rejection controls passed", flush=True)
    (out / "measurement.json").write_text(json.dumps(result, indent=2, sort_keys=True) + chr(10))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    need(args.repeats >= 2, "at least two repetitions required for exact reproducibility")
    benchmark(args)
