"""Preserve distinct tracking, sampled clearance and pairwise stability tests."""
from pathlib import Path
import tempfile
import unittest
from evidence import decision, verify
import grid


def trial(name="a", peak=10., margin=1., tracking=.5):
    return dict(case={"id":name},hoop_pct=peak,span_pct=peak,p95_pct=peak,
                gap_mm=margin,tracking_um=tracking,eligible=margin>.001 and tracking<10)


class DecisionTests(unittest.TestCase):
    def test_strict_eligibility(self):
        for row in (trial(margin=.001),trial(tracking=10)):
            self.assertFalse(decision.pair(row,row)["passed"])
        self.assertTrue(decision.pair(trial(),trial(peak=15,margin=1.5))["passed"])
        self.assertFalse(decision.pair(trial(),trial(peak=15.001))["passed"])
        self.assertFalse(decision.pair(trial(),trial(margin=1.501))["passed"])
        with self.assertRaises(ValueError):
            decision.pair(trial(),trial(peak=float("nan")))

    def test_all_or_no_ranking(self):
        rows={}
        for lane in grid.ALL_LANES:
            for c in grid.plan(lane):
                r=trial(c["id"])
                r.update(case=c,setting=.01,total_per_area=1.,active_per_area=.9)
                rows[c["id"]]=r
        self.assertEqual(decision.decide(rows)["space"]["passed"],18)
        bad=rows["direct-slim-minimax-2-24-total"]
        bad["gap_mm"]=-1.
        with self.assertRaises(ValueError):
            decision.decide(rows)
        bad["eligible"]=False
        result=decision.decide(rows)
        self.assertEqual(result["space"]["passed"],17)
        self.assertEqual(result["time"]["passed"],17)
        self.assertNotIn("minimax",result["stability"][0]["passing_both_axes"])
        del rows["slim-profile-1-12-total"]
        with self.assertRaises(ValueError):
            decision.decide(rows)

    def test_bad_archive(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            (root/"altered.zip").write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError,"archive mismatch"):
                verify.unpack(root,dict(name="altered",zip_sha256="0"*64),root)
