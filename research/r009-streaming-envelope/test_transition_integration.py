"""Cross-workcell original-synthetic integration: transition fixtures vs batch/stream reports."""
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "r009-transition-doe"))
from test_verify_cli import packet
from profiles import KINDS, HALVES
from verify import WINDOWS
from paired_envelope import audit
from stream_envelope import audit_stream
from test_stream import encode


def compact(report):
    return json.dumps(report, sort_keys=True, allow_nan=False, separators=(",", ":"))


class TransitionIntegration(unittest.TestCase):
    def test_six_profile_reports(self):
        ref = packet("reference")
        for half in HALVES:
            for kind in KINDS:
                with self.subTest(kind=kind, half=half):
                    candidate = packet(f"{kind}-{half}", kind, half)
                    batch = audit(ref, candidate, WINDOWS)
                    streamed = audit_stream(io.BytesIO(encode(ref)),
                                            io.BytesIO(encode(candidate)), WINDOWS)
                    self.assertEqual(compact(batch), compact(streamed))
                    self.assertEqual(streamed["samples"], 1600)
                    self.assertEqual(streamed["edges"], 1599)
                    self.assertEqual(streamed["status"], "HOLD_DIAGNOSTIC_ONLY")
                    self.assertAlmostEqual(streamed["actors"]["a"]["feet"]["R"]
                                           ["max_induced_displacement_m"]["value"], .03)
                    for key in ("physical_contact_accepted", "mvp_accepted",
                                "protected_likeness_used"):
                        self.assertIs(streamed[key], False)

    def test_shifted_clock_rejected_by_both(self):
        ref = packet("reference")
        candidate = packet("linear-10", "linear", 10)
        candidate["rows"][1]["tick"] += 1
        with self.assertRaisesRegex(ValueError, "CLOCK"):
            audit(ref, candidate, WINDOWS)
        with self.assertRaisesRegex(ValueError, "CLOCK"):
            audit_stream(io.BytesIO(encode(ref)), io.BytesIO(encode(candidate)), WINDOWS)

    def test_protected_class_rejected_by_both(self):
        ref = packet("reference")
        candidate = packet("linear-10", "linear", 10)
        candidate["protected_likeness_used"] = True
        with self.assertRaisesRegex(ValueError, "ADMISSION"):
            audit(ref, candidate, WINDOWS)
        with self.assertRaisesRegex(ValueError, "ADMISSION"):
            audit_stream(io.BytesIO(encode(ref)), io.BytesIO(encode(candidate)), WINDOWS)


if __name__ == "__main__":
    unittest.main()
