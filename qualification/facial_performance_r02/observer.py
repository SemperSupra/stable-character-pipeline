"""Independent Python rational/sample and scope oracle for original-source R02.
This uses no producer Go code. It does NOT certify anatomy or real perception.
"""
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

source = Path(sys.argv[1])
receipt = Path(sys.argv[2])
p = json.loads(source.read_text())
r = json.loads(receipt.read_text())
assert r["schema"] == "scp.face_activity_reconstruction.v0"
assert r["input_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
assert p["rights"] == "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert p["source_sha256"] == hashlib.sha256(b"fictional-straw-sip-annotated-event-script-v1\n").hexdigest()
assert r["source_sha256"] == p["source_sha256"]
assert r["audio_hz"] == p["audio_hz"] == 48000
assert r["activity"] == p["activity"] == "straw_sip"
assert r["verdict"] == "SOURCE_ONLY_UNRESOLVED"
expected = {
 "approach": (0, 12000, "SOURCE_ANNOTATED"),
 "lip_seal": (24000, 42000, "SOURCE_ANNOTATED"),
 "sip": (42500, 46000, "INFERRED_OR_PARTIAL"),
 "swallow": (47000, 50000, "INFERRED_OR_PARTIAL"),
 "retreat": (52000, 70000, "SOURCE_ANNOTATED"),
}
assert len(r["phase_estimates"]) == len(expected)
for item in r["phase_estimates"]:
 assert (item["start_sample"],item["end_sample"],item["status"]) == expected[item["phase"]]
 begin = Fraction(item["start_sample"], 48000)
 frame_24 = item["start_sample"] * 24 // 48000
 assert begin >= 0 and frame_24 <= 48
assert [(x["phase"],x["code"],x["severity"]) for x in r["findings"]] == [
 ("sip","INFERRED_BOUNDARIES","UNKNOWN"),
 ("swallow","INFERRED_BOUNDARIES","UNKNOWN")]
print("R02_INDEPENDENT_SOURCE_ONLY_OBSERVER_PASS 5 phases 2 unresolved")
