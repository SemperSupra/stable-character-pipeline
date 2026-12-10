"""Independently recompute the comparisons from the recorded world coordinates."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(summary_path, positions_path):
    summary = json.loads(summary_path.read_bytes())
    raw_bytes = positions_path.read_bytes()
    require(hashlib.sha256(raw_bytes).hexdigest() == summary["raw_positions_sha256"], "raw checksum")
    raw = json.loads(raw_bytes)
    positions = raw["positions"]
    fields = {
        "base_vs_original": ("base", "original", 4, 0),
        "playback_vs_original_integers": ("frozen_playback", "original", 4, 0),
        "four_repeat": ("four_x", "four_x_repeat_reverse_reads", 1, None),
        "four_vs_base_integers": ("four_x", "base", 4, 0),
        "four_vs_frozen_off_keys": ("four_x", "frozen_playback", 4, None),
        "four_vs_affine_off_keys": ("four_x", "base_affine", 4, None),
        "four_vs_two_at_shared_base": ("four_x", "two_x", 4, 0),
        "four_vs_two_at_midpoints": ("four_x", "two_x", 4, 2),
        "fps_only_vs_four": ("fps_only_negative", "four_x", 1, None),
        "two_vs_base_integers": ("two_x", "base", 4, 0),
        "two_vs_frozen_midpoints": ("two_x", "frozen_playback", 4, 2),
    }
    recorded = {key: summary["comparisons"][key] for key in fields}
    for quarter in (1, 2, 3):
        key = f"subframe_{quarter}"
        fields[key] = ("four_x", "frozen_playback", 4, quarter)
        recorded[key] = summary["comparisons"]["four_vs_frozen_by_offset"][str(quarter / 4)]

    total_pairs = 0
    for label, (first, last, period, offset) in fields.items():
        ticks = [tick for tick in range(285)
                 if period == 1 or (tick % period != 0 if offset is None else tick % period == offset)]
        for object_name, expected_count in (("OriginalAnimatedBodyCylinder", 32), ("OriginalClothSleeve", 64)):
            squared = []
            changed_ticks = 0
            for tick in ticks:
                left = positions[first][object_name][str(tick)]
                right = positions[last][object_name][str(tick)]
                require(len(left) == len(right) == expected_count, "vertex census")
                row = [sum((a - b) ** 2 for a, b in zip(a_coord, b_coord, strict=True))
                       for a_coord, b_coord in zip(left, right, strict=True)]
                changed_ticks += int(any(row))
                squared.extend(row)
            reported = recorded[label][object_name]
            computed_max = math.sqrt(max(squared))
            computed_rms = math.sqrt(math.fsum(squared) / len(squared))
            require(reported["samples"] == len(ticks)
                    and reported["vertex_comparisons"] == len(squared)
                    and reported["changed_samples"] == changed_ticks,
                    f"coverage {label} {object_name}")
            require(math.isclose(computed_max, reported["maximum_m"], abs_tol=1e-14)
                    and math.isclose(computed_rms, reported["rms_m"], abs_tol=1e-14),
                    f"residual {label} {object_name}")
            total_pairs += len(squared)

    all_advances = 0
    for key, frame_count in (("base", 72), ("two_x", 143), ("four_x", 285),
                             ("four_x_repeat_reverse_reads", 285), ("fps_only_negative", 285)):
        rows = raw["solver_diagnostics"][key]
        factor = (frame_count - 1) // 71
        require(set(map(int, rows)) == set(range(4 // factor, 285, 4 // factor)), f"clock census {key}")
        require(all(row["status"] == ["SUCCESS"] for row in rows.values()), f"actual solver status {key}")
        all_advances += len(rows)

    for name in positions["base"]:
        # Pack exact float values so comparative zeros also have identical byte representation.
        for first, last in (("base", "original"), ("four_x", "four_x_repeat_reverse_reads")):
            packed = [
                b"".join(struct.pack("<ddd", *point) for tick in sorted(positions[key][name], key=int)
                         for point in positions[key][name][tick])
                for key in (first, last)
            ]
            require(packed[0] == packed[1], f"bitwise repeat {name}")
    print(json.dumps({"comparison_groups": len(fields), "position_pairs_recomputed": total_pairs,
                      "solver_advances_checked": all_advances, "status": "verified"}, sort_keys=True))


if __name__ == "__main__":
    verify(*(Path(arg) for arg in sys.argv[1:]))
