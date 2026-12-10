"""Independently compare selected bounds with brute-force full 12D pointwise oracles."""
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

import witness_intervals as interval


def verify(poses, auditor_path, summary_path):
    auditor = interval.load_auditor(auditor_path)
    receipt, poses_sha = auditor.load(poses)
    result = json.loads(summary_path.read_bytes())
    interval.need(poses_sha == result["poses_sha256"], "summary source digest")
    source_truth = {(w["tick"], w["side"]): w for w in receipt["truth"]}
    source_bounds = {(w["profile"], w["tick"], w["side"]): w for w in result["observations"]}
    labels = [("small_isotropic", 2, "l"), ("isotropic_0p122mm", 0, "l"), ("wide_xy", 0, "r")]
    cases = {}
    for profile, tick, side in labels:
        point, face = interval.witness_positions(receipt, source_truth[tick, side])
        cases[f"{profile}/{tick}/{side}"] = point, face, interval.PROFILES[profile], source_bounds[profile, tick, side]

    tilted = ((Q(0), Q(0), Q(0)), (Q(1, 8), Q(0), Q(1, 16)), (Q(0), Q(1, 8), -Q(1, 32)))
    point = (Q(1, 32), Q(1, 32), Q(5, 512))
    errors = interval.symmetric(Q(1, 2**16), Q(1, 2**16))
    for label, triangle in (("sloped_support", tilted), ("reversed_sloped_support", tilted[::-1])):
        cases[label] = point, triangle, errors, result["near_boundary_controls"][label]

    checked = {}
    for label, (point, face, errors, target) in cases.items():
        axes = []
        for vertex, radius in zip((point, *face), (errors[0], errors[1], errors[1], errors[1]), strict=True):
            for value, amount in zip(vertex, radius, strict=True):
                axes.append((value - amount, value + amount) if amount else (value,))
        gaps, weights = [], []
        for corner in product(*axes):
            vertices = [tuple(corner[i:i + 3]) for i in range(0, len(corner), 3)]
            gap, bary = auditor.projected_gap(vertices[0], vertices[1:])
            gaps.append(gap)
            weights.append(bary)
        exact_z = [str(min(gaps)), str(max(gaps))]
        exact_bary = [[str(min(row)), str(max(row))] for row in zip(*weights, strict=True)]
        interval.need(exact_z == target["signed_gap_m"] and exact_bary == target["barycentric_ranges"],
                      f"full corner comparison differs {label}")
        checked[label] = len(gaps)
    print(json.dumps(dict(cases=checked, total_full_corner_checks=sum(checked.values()),
                          summary_sha256=hashlib.sha256(summary_path.read_bytes()).hexdigest()), sort_keys=True))


if __name__ == "__main__":
    verify(*(Path(arg) for arg in sys.argv[1:]))
