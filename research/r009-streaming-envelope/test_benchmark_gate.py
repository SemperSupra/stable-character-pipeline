"""Exercise the real benchmark coordinator with controlled worker receipts."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import benchmark


def run_case(case):
    def fake_write(path, changed, vertices):
        path.write_bytes(b"synthetic")

    def fake_worker(command):
        mode = command[2]
        out = Path(command[-1])
        out.write_bytes(b"different" if case == "mismatch" and mode == "stream" else b"same")
        rss = 100 if mode == "batch" else {"good": 40, "mismatch": 40, "budget": 65}[case]
        return json.dumps(dict(mode=mode, peak_rss_kib=rss, elapsed_s=1)).encode()

    with patch.object(benchmark, "write", fake_write), patch.object(benchmark.subprocess, "check_output", fake_worker), patch.object(sys, "argv", [benchmark.__file__]):
        benchmark.main()


class BenchmarkGate(unittest.TestCase):
    def invoke(self, case, optimized):
        return subprocess.run([sys.executable, *(["-O"] if optimized else []), __file__, case], capture_output=True, text=True)

    def test_equal_within_budget(self):
        for optimized in (False, True):
            with self.subTest(optimized=optimized):
                result = self.invoke("good", optimized)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('"exact_report_equal": true', result.stdout)
                self.assertIn('"physical_acceptance": false', result.stdout)

    def test_report_mismatch(self):
        for optimized in (False, True):
            with self.subTest(optimized=optimized):
                result = self.invoke("mismatch", optimized)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("REPORT_DIFFERENTIAL", result.stderr)
                self.assertNotIn("STREAM_ENVELOPE_BENCHMARK", result.stdout)

    def test_rss_budget_boundary(self):
        for optimized in (False, True):
            with self.subTest(optimized=optimized):
                result = self.invoke("budget", optimized)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("RSS_BUDGET", result.stderr)
                self.assertNotIn("STREAM_ENVELOPE_BENCHMARK", result.stdout)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        run_case(sys.argv[1])
    else:
        unittest.main()
