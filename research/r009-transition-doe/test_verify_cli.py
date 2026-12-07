"""Synthetic adversarial CLI controls: normal and optimized Python must agree."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from profiles import point, KINDS, HALVES
from verify import HERE, WINDOWS
from paired_envelope import MARKERS, SCHEMA, schedule


def packet(label, kind=None, half=None):
    rows = []
    for tick in schedule(WINDOWS):
        dx = point(kind, half, tick / 32)[0] if kind else 0.
        actors = {}
        for actor, x in (("a", dx), ("b", 0.)):
            actors[actor] = {
                "markers": {m: [x, 0., 0.] for m in MARKERS},
                "feet": {side: {str(i): [x if side == "R" else 0., i / 100, 0.]
                                for i in range(4)} for side in ("L", "R")},
            }
        rows.append({"tick": tick, "actors": actors})
    return dict(schema=SCHEMA, source_class="ORIGINAL_SYNTHETIC",
                scene_sha256=hashlib.sha256(label.encode()).hexdigest(), fps=60,
                subdiv=32, physical_contact_accepted=False,
                protected_likeness_used=False, rows=rows)


class VerifyCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.write("reference", packet("reference"))
        for half in HALVES:
            for kind in KINDS:
                label = f"{kind}-{half}"
                cls.write(label, packet(label, kind, half))

    @classmethod
    def write(cls, label, value):
        (cls.root / (label + ".json")).write_text(json.dumps(value, allow_nan=False))

    def run_cli(self, optimized):
        flags = ["-O"] if optimized else []
        return subprocess.run([sys.executable, *flags, str(HERE / "verify.py"), str(self.root)],
                              capture_output=True, text=True, timeout=60)

    def test_valid_both_modes(self):
        results = [self.run_cli(opt) for opt in (False, True)]
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout.split(" ", 1)[1])
            self.assertEqual(report["status"], "PASS_NARROW_ORIGINAL_PROFILE_DOE")
            self.assertIs(report["physical_contact_accepted"], False)
            self.assertIs(report["mvp_accepted"], False)
            self.assertEqual(len(report["treatments"]), 6)
        self.assertEqual(results[0].stdout, results[1].stdout)

    def reject_mutant(self, mutate, reason):
        label = "linear-10"
        original = packet(label, "linear", 10)
        modified = packet(label, "linear", 10)
        mutate(modified)
        self.write(label, modified)
        try:
            for optimized in (False, True):
                with self.subTest(optimized=optimized):
                    result = self.run_cli(optimized)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertNotIn("PASS_NARROW_ORIGINAL_PROFILE_DOE", result.stdout)
                    self.assertIn(reason, result.stderr)
        finally:
            self.write(label, original)

    def test_opposite_foot_mutant(self):
        def mutate(p):
            row = next(r for r in p["rows"] if r["tick"] == 1920)
            row["actors"]["a"]["feet"]["R"]["0"][0] = .08
        self.reject_mutant(mutate, "TRANSITION_OPPOSITE_FOOT_DISPLACEMENT")

    def test_same_scene_mutant(self):
        self.reject_mutant(lambda p: p.update(scene_sha256=hashlib.sha256(b"reference").hexdigest()),
                           "TRANSITION_SCENE_OR_ANALYTIC")

    def test_control_foot_mutant(self):
        def mutate(p):
            p["rows"][1]["actors"]["b"]["feet"]["L"]["0"][0] = .01
        self.reject_mutant(mutate, "TRANSITION_CONTROL_LEFT_FOOT")

    def test_clock_mutant(self):
        def mutate(p):
            p["rows"][1]["tick"] += 1
        self.reject_mutant(mutate, "SAMPLE_CLOCK")


if __name__ == "__main__":
    unittest.main()
