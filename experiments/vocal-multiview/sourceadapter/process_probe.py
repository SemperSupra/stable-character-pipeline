#!/usr/bin/env python3
"""Independent process-level observations of public synthetic clock admission."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def main():
    exe = str(pathlib.Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        wav = root / "synthetic.wav"
        manifest = root / "source.json"
        samples = 240
        pcm = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36+2*samples,
                          b"WAVE", b"fmt ", 16, 1, 1, 48000, 96000, 2, 16,
                          b"data", 2*samples) + bytes(2*samples)
        sha = hashlib.sha256(pcm).hexdigest()
        env = dict(schema="vocal_source_clock_adapter.v0",
                   classification="PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL",
                   science_status="SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE",
                   source_id="process_fixture", source_version="synthetic_v0",
                   audio_sha256=sha, sample_rate_hz=48000, audio_samples=samples,
                   time_origin_sample=0, state_interval_samples=240,
                   state_semantics="sample_start", state_indices=[0])
        raw = json.dumps(env).encode()
        wav.write_bytes(pcm)
        manifest.write_bytes(raw)
        args = ["-manifest", str(manifest), "-wav", str(wav),
                "-expected-source-id", env["source_id"], "-expected-version",
                env["source_version"], "-expected-sha256", sha]
        observations = []
        def run(label, expected, argv=None, reason=None, measure=False):
            cmd = [exe] + (args if argv is None else argv)
            rssfile = root / "rss.txt"
            if measure:
                cmd = ["/usr/bin/time", "-f", "%M", "-o", str(rssfile)] + cmd
            p = subprocess.run(cmd, capture_output=True, timeout=15)
            need(p.returncode == expected, label + ": unexpected exit " + str(p.returncode))
            if expected == 0:
                need(not p.stderr, label + ": success stderr")
                data = json.loads(p.stdout)
                need(data["source_sha256"] == sha and data["duration_samples"] == samples,
                     label + ": custody/duration")
                need(data["result"] == "PASS_SYNTHETIC_RATIONAL_CLOCK_ONLY" and
                     data["scientific_status"] == env["science_status"], label + ": scope")
                rates = {(20,1),(24,1),(30,1),(60,1),(120,1),(25,1),
                         (24000,1001),(30000,1001),(60000,1001),(120000,1001)}
                observed = {(c["rate"]["fps_num"],c["rate"]["fps_den"]) for c in data["sweeps"]}
                need(observed == rates and len(data["sweeps"]) == 10, label + ": rate census")
                for c in data["sweeps"]:
                    f = c["frames"]
                    need(len(f) == 1 and f[0]["frame_index"] == 0 and
                         f[0]["frame_start_sample"] == 0 and
                         f[0]["state_sample_index"] == 0 and
                         f[0]["status"] == "READY_CAUSAL_SOURCE_STATE", label + ": clock")
            else:
                need(not p.stdout, label + ": rejection emitted stdout")
                need(reason.encode() in p.stderr, label + ": rejection reason")
            row = dict(label=label, exit=p.returncode, stdout_bytes=len(p.stdout))
            if measure:
                row["peak_rss_kib"] = int(rssfile.read_text().splitlines()[-1])
            observations.append(row)
            return p.stdout

        canonical = run("canonical", 0)
        manifest.write_bytes(raw + b" "*(250000-len(raw)))
        need(run("manifest_exact_cap", 0) == canonical, "cap encoding changed receipt")
        manifest.write_bytes(raw + b" "*(250001-len(raw)))
        run("manifest_cap_plus_one", 4, reason="oversized manifest", measure=True)
        manifest.write_bytes(raw)
        run("missing_flag", 4, args[:-2], "require -manifest")
        run("extra_positional", 4, args+["extra"], "require -manifest")
        run("unknown_flag", 2, args+["-unsupported"], "flag provided but not defined")
        run("external_hash_mismatch", 4, args[:-1]+["0"*64], "external source hash mismatch")
        wrong_id = args.copy()
        wrong_id[5] = "different_fixture"
        run("source_id_mismatch", 4, wrong_id, "source identity/version mismatch")
        manifest.write_bytes(b"{}")
        run("missing_schema", 4, reason="incomplete manifest object")
        manifest.write_bytes(raw + b"{}")
        run("trailing_json", 4, reason="trailing manifest JSON")
        manifest.unlink()
        run("missing_manifest", 4, reason="no such file")
        manifest.mkdir()
        run("manifest_directory", 4, reason="is a directory")
        manifest.rmdir()
        manifest.write_bytes(raw)
        wav.unlink()
        run("missing_wav", 4, reason="no such file")
        wav.write_bytes(pcm)
        with wav.open("r+b") as f:
            f.truncate(4_000_045)
        run("wav_cap_plus_one", 4, reason="oversized WAV", measure=True)
        with wav.open("r+b") as f:
            f.truncate(32*1024*1024)
        run("wav_sparse_32MiB", 4, reason="oversized WAV", measure=True)
        wav.write_bytes(pcm)
        with manifest.open("wb") as f:
            f.write(raw)
            f.truncate(32*1024*1024)
        run("manifest_sparse_32MiB", 4, reason="oversized manifest", measure=True)
        manifest.write_bytes(raw)
        need(run("post_rejection_recovery", 0) == canonical, "recovery changed receipt")
        print("PROCESS_ADMISSION_RECEIPT " + json.dumps(dict(
            observations=observations, positives=3, negatives=len(observations)-3,
            resource_scope="finite sparse file diagnostic; post-read rejection not a pre-read bound",
            receipt_sha256=hashlib.sha256(canonical).hexdigest()), sort_keys=True))

if __name__ == "__main__":
    main()
