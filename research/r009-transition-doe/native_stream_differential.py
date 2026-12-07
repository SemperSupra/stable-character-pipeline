"""Same-artifact differential on reopened original-synthetic Blender packets.
Conversion loads the input JSON: this is not a bounded-memory benchmark.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r009-streaming-envelope"))
sys.path.insert(0, str(HERE.parent / "r009-paired-envelope"))
from paired_envelope import audit, load, need
from stream_envelope import audit_stream
from verify import WINDOWS

LABELS = [f"{kind}-{half}" for half in (10, 20)
          for kind in ("linear", "cubic", "quintic")]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def jsonl(packet):
    records = io.BytesIO()
    records.write(canonical({k: v for k, v in packet.items() if k != "rows"}) + b"\n")
    for row in packet["rows"]:
        records.write(canonical(row) + b"\n")
    records.seek(0)
    return records


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bind(packet, scene_digest):
    need(packet.get("scene_sha256") == scene_digest, "NATIVE_SCENE_DIGEST")


def rejected(fn, code):
    try:
        fn()
    except ValueError as exc:
        need(str(exc) == code, "UNEXPECTED_NEGATIVE_REASON")
    else:
        raise ValueError("NEGATIVE_FALSE_PASS:" + code)


def run(root):
    ref = load(root / "reference.json")
    ref_digest = digest(root / "reference.blend")
    bind(ref, ref_digest)
    results = {}
    seen = {ref_digest}
    for label in LABELS:
        path = root / (label + ".json")
        candidate = load(path)
        scene_digest = digest(root / (label + ".blend"))
        bind(candidate, scene_digest)
        need(scene_digest not in seen, "NATIVE_SCENE_REUSE")
        seen.add(scene_digest)
        a = audit(ref, candidate, WINDOWS)
        b = audit_stream(jsonl(ref), jsonl(candidate), WINDOWS)
        raw = canonical(a)
        need(raw == canonical(b), "NATIVE_REPORT_DIFFERENTIAL")
        need(b["samples"] == 1600 and b["edges"] == 1599, "NATIVE_DENOMINATOR")
        need(b["status"] == "HOLD_DIAGNOSTIC_ONLY" and all(
            b[k] is False for k in ("physical_contact_accepted", "mvp_accepted",
            "protected_likeness_used", "naturalness_accepted",
            "ground_reaction_force_measured")), "NATIVE_HOLD")
        opposite = b["actors"]["a"]["feet"]["R"]["max_induced_displacement_m"]["value"]
        need(abs(opposite - .03) < 1e-6, "NATIVE_OPPOSITE_FOOT_RED")
        results[label] = dict(scene_sha256=scene_digest, packet_sha256=digest(path),
                              report_sha256=hashlib.sha256(raw).hexdigest(),
                              samples=b["samples"], opposite_foot_m=opposite)
        if label == LABELS[0]:
            rejected(lambda: bind(candidate, ref_digest), "NATIVE_SCENE_DIGEST")
            candidate["rows"][1]["tick"] += 1
            rejected(lambda: audit(ref, candidate, WINDOWS), "SAMPLE_CLOCK")
            rejected(lambda: audit_stream(jsonl(ref), jsonl(candidate), WINDOWS), "SAMPLE_CLOCK")
    return dict(status="PASS_NARROW_NATIVE_DIFFERENTIAL", reference_scene_sha256=ref_digest,
                reference_packet_sha256=digest(root / "reference.json"), treatments=results,
                negative_controls=["wrong_scene_digest", "batch_shifted_tick", "stream_shifted_tick"],
                physical_contact_accepted=False, mvp_accepted=False, protected_likeness_used=False,
                memory_qualified=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    result = run(p.parse_args().directory)
    print("R009_NATIVE_STREAM_DIFFERENTIAL", canonical(result).decode())
