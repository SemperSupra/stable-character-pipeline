"""After independent measurement, compare the pinned R39 subset with saved receipts."""
import argparse
import json
from math import isclose
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from . import localize as d
else:
    import localize as d


def compare(actual, expected):
    if isinstance(expected, dict):
        d.need(actual.keys() == expected.keys(), "key mismatch")
        for key in expected:
            compare(actual[key], expected[key])
    elif type(expected) is float:
        d.need(isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10), "float mismatch")
    else:
        d.need(type(actual) is type(expected) and actual == expected, "baseline mismatch")


def check(root):
    measured = d.original(root)
    compare(measured, json.loads(Path(__file__).with_name("baseline.json").read_text()))
    agreement = {}
    for case, (lane, digest) in d.BASE.items():
        with ZipFile(root / ("r39-" + lane + ".zip")) as z:
            row = json.loads(z.read("receipt.json"), object_pairs_hook=d.unique)["results"][case]
        d.need(row["sha256"] == digest and row["case"]["id"] == case, "receipt binding")
        samples = row["samples"]
        d.need([r["frame"] for r in samples] == list(range(1, 73)), "receipt clock")
        result = measured[case]
        delta = abs(row["hoop_pct"] - result["extrema"]["hoop_pct"])
        d.need(delta < .001, "peak hoop discrepancy")
        checks = (("hoop25", lambda r: r["hoop_pct"] > 25),
                  ("hoop50", lambda r: r["hoop_pct"] > 50),
                  ("vertex_inside", lambda r: r["gap_mm"] < -.001))
        onsets = {}
        for key, predicate in checks:
            recorded = next((r["frame"] for r in samples if predicate(r)), None)
            onsets[key] = recorded
            observed = (result["first"][key] or {}).get("frame")
            d.need(observed == recorded, "onset differs for " + case + "/" + key)
        agreement[case] = dict(hoop_peak_delta_pp=delta,
                               receipt_first_negative_face_frame=onsets["vertex_inside"],
                               receipt_min_gap_mm=row["gap_mm"])
    return agreement


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    print(json.dumps(check(cli.parse_args().root), sort_keys=True, allow_nan=False))
