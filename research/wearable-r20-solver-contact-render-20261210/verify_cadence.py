"""Independently verify cadence comparison cohorts and residuals from raw positions."""
import hashlib
import json
import math
from pathlib import Path
import sys


N_VERTICES = {"OriginalAnimatedBodyCylinder": 32, "OriginalClothSleeve": 64}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def verify(summary_path, raw_path, prior_path):
    summary = json.loads(summary_path.read_bytes())
    raw_bytes = raw_path.read_bytes()
    prior_bytes = prior_path.read_bytes()
    require(hashlib.sha256(raw_bytes).hexdigest() == summary["raw_positions_sha256"], "raw digest")
    require(hashlib.sha256(prior_bytes).hexdigest() == summary["r19_positions_sha256"], "R19 raw digest")

    raw = json.loads(raw_bytes)
    native = raw["positions"]
    prior = json.loads(prior_bytes)["positions"]
    r19 = {"r19_24_q7": prior["base"],
           "r19_48_q7": prior["two_x"],
           "r19_96_q7": prior["four_x"]}
    require(len(native) == 6 and len(raw["solver_diagnostics"]) == len(native), "native run census")
    require(len(summary["pairs"]) == 23 and summary["pairs"].keys() == summary["comparisons"].keys(),
            "comparison census")

    poses = 0
    advances = 0
    for label, objects in native.items():
        fps = int(label.split("_")[0])
        ticks = [str(tick) for tick in range(0, 285, 96 // fps)]
        for name, vertex_count in N_VERTICES.items():
            track = objects[name]
            require(set(track) == set(ticks), f"native frames in {label}/{name}")
            require(all(len(row) == vertex_count and all(len(point) == 3 for point in row)
                        for row in track.values()), f"vertex census in {label}/{name}")
        states = raw["solver_diagnostics"][label]
        require(set(states) == set(ticks[1:]), f"diagnostic frames in {label}")
        require(all(row["status"] == ["SUCCESS"] for row in states.values()),
                f"diagnostic status in {label}")
        poses += len(ticks)
        advances += len(states)

    tracks = native | r19
    position_pairs = 0
    for label, cohorts in summary["pairs"].items():
        left, right = cohorts["first"], cohorts["second"]
        first_fps = int(left.removeprefix("r19_").split("_")[0])
        second_fps = int(right.removeprefix("r19_").split("_")[0])
        ticks = list(range(0, 285, 96 // min(first_fps, second_fps)))
        if label.endswith("_original_integers"):
            ticks = [tick for tick in ticks if tick % 4 == 0]
        if label.endswith("_original_midpoints"):
            ticks = [tick for tick in ticks if tick % 4 == 2]
        require(ticks == cohorts["quarter_ticks"], f"common timestamp cohort {label}")
        for name, vertex_count in N_VERTICES.items():
            squared = []
            changed = 0
            maximum = -1.0
            worst = None
            for tick in ticks:
                first = tracks[left][name][str(tick)]
                second = tracks[right][name][str(tick)]
                require(len(first) == len(second) == vertex_count, f"pair census {label}/{name}")
                row = [sum((a - b) ** 2 for a, b in zip(x, y, strict=True))
                       for x, y in zip(first, second, strict=True)]
                if max(row) > maximum:
                    maximum, worst = max(row), tick
                squared.extend(row)
                changed += bool(max(row))
            reported = summary["comparisons"][label][name]
            require(reported["samples"] == len(ticks)
                    and reported["vertex_comparisons"] == len(ticks) * vertex_count
                    and reported["changed_samples"] == changed
                    and reported["worst_model_quarter"] == worst
                    and math.isclose(reported["maximum_m"], math.sqrt(maximum), abs_tol=1e-14)
                    and math.isclose(reported["rms_m"], math.sqrt(math.fsum(squared) / len(squared)), abs_tol=1e-14),
                    f"independent residual or denominator mismatch {label}/{name}")
            position_pairs += len(squared)

    print(json.dumps(dict(comparison_groups=len(summary["pairs"]), native_poses=poses,
                          solver_advances=advances, position_pairs=position_pairs, status="verified"),
                     sort_keys=True))


if __name__ == "__main__":
    verify(*(Path(arg) for arg in sys.argv[1:]))
