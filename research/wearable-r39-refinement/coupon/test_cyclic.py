"""Independent controls using a known piecewise-linear hysteresis loop."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
if __package__:
    from . import cyclic, closure
else:
    import cyclic
    import closure


def fixture(change=0):
    # 10 mm excursion. Loading y=x and unloading y=max(0,2x-10)
    # for displacement x from the 50 mm lower endpoint.
    rows = ["time [s] extension [mm] force [N]", "0 50 0"]
    for i in range(5):
        d = change if i==4 else 0
        for x,y in [(10,10+d),(5,d),(0,0)]:
            rows.append(f"{len(rows)-1} {x+50} {y}")
    return ("\n".join(rows)+"\n").encode()


class CyclicTests(unittest.TestCase):
    def test_force_and_signed_work(self):
        r = cyclic.score(fixture())
        self.assertEqual(len(r["grid_mm"]),19)
        self.assertEqual(r["predicted_n"][0][9],5)
        self.assertEqual(r["predicted_n"][1][9],0)
        self.assertEqual(r["branch_mae_n"],0)
        self.assertGreater(r["pooled_mae_n"],1)
        self.assertEqual(r["complete_path_mj"],[25]*5)
        self.assertAlmostEqual(r["observed_interior_mj"],24.75)
        self.assertAlmostEqual(cyclic.loss_mj(r["grid_mm"],r["predicted_n"][::-1]),-24.75)

    def test_unseen_cycle(self):
        a,b = cyclic.score(fixture()),cyclic.score(fixture(4))
        for key in ("predicted_n","predicted_interior_mj","grid_mm","mean_first_four_mj"):
            self.assertEqual(a[key],b[key])
        self.assertGreater(b["branch_mae_n"],0)
        with self.assertRaises(ValueError):
            cyclic.fit([a["observed_cycle5_n"]]*5)

    def test_time_domain_and_bounds(self):
        raw = fixture()
        self.assertEqual(cyclic.score(raw.replace(b"0 50 0",b"0 50 0\n0 50 .1"))["equal_time_pairs"],1)
        for data in (raw.replace(b"[N]",b"[kN]"),raw.replace(b"1 60 10",b"0 60 10"),
                     raw.replace(b"1 60 10",b"-1 60 10"),raw.replace(b"1 60 10",b"1 60 nan"),
                     b"\n".join(raw.splitlines()[:-3])):
            with self.assertRaises(ValueError):
                cyclic.score(data)
        with self.assertRaises(ValueError):
            cyclic.sample([(1,10,2),(2,20,4)], [20.1])

    def test_byte_pins(self):
        with TemporaryDirectory() as work:
            for name in cyclic.PINS:
                (Path(work)/name).write_bytes(fixture())
            with self.assertRaises(ValueError):
                cyclic.replay(Path(work))

    def test_inconsistent_target_held_apart(self):
        r = closure.audit()
        self.assertEqual(len(r["rows"]),14)
        flagged = {(x["sample"],x["axis"]): x["residual_points"]
                   for x in r["rows"] if x["quarantine"]}
        self.assertEqual(flagged,{("WE16","wale"):14.78, ("WE16","course"):8.4,
                                  ("WE17","wale"):-16.24, ("WE17","course"):-8.4})
        self.assertFalse(r["used_in_fit"])
