"""Analyze render-call routing from the accepted R20 and R22 public receipts."""
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys


PINNED = {
    "cuda": ("summary.json", "0e0d697dbd29fe1ba963e38b0f54d00c70f9afcdb5b1cfc14315aa5c6e8c5b9a"),
    "metal": ("summary-final.json", "c9084ea8a3a708dc0383892c060598671f4ec85c1939ce968cbaf8acbd168c40"),
}
TIMES = re.compile(r"Total render time: (\d+(?:\.\d+)?)")
UNSYNCED = re.compile(r"Render time \(without synchronization\): (\d+(?:\.\d+)?)")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def crossover(cost, saving):
    return math.floor(cost / saving) + 1 if saving > 0 else None


def analyze(folder, backend):
    name, expected = PINNED[backend]
    raw = (folder / name).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "benchmark receipt bytes changed")
    result = json.loads(raw)
    require(result["paired_images"] == 8 and result["max_rmse"] <= result["rmse_limit"],
            "parity or pairing mismatch")
    warmups = result["cold_warmup_wall_s"]
    warmup = {}
    for rep in (1, 2):
        gpu = warmups[f"{backend.upper()}-{rep}"]
        cpu = warmups[f"CPU-{rep}"]
        require(math.isfinite(gpu) and math.isfinite(cpu) and gpu > cpu >= 0,
                "unexpected warm-up ordering")
        warmup[rep] = dict(gpu_s=gpu, cpu_s=cpu, gpu_extra_s=gpu - cpu)
    profiles = {}
    for name, profile in result["profiles"].items():
        pairs = profile["pairs"]
        require(len(pairs) == 4 and {(x["rep"], x["frame"]) for x in pairs}
                == {(1, 1), (1, 12), (2, 1), (2, 12)}, "incomplete matched observations")
        differences = [row["cpu_wall_s"] - row[f"{backend}_wall_s"] for row in pairs]
        require(all(math.isfinite(value) for value in differences), "nonfinite paired time difference")
        minimum, maximum = min(differences), max(differences)
        median = statistics.median(differences)
        require(minimum > 0 or maximum < 0, "observed speed difference changes sign")
        profiles[name] = dict(
            per_pair_gpu_savings_s=differences,
            median_gpu_savings_s=median,
            one_process_crossover={
                rep: dict(median_frames=crossover(row["gpu_extra_s"], median),
                          observed_range_frames=[crossover(row["gpu_extra_s"], value)
                                                 for value in (maximum, minimum)])
                for rep, row in warmup.items()
            },
        )

    log = (folder / f"{backend.upper()}-1.log").read_text(encoding="utf-8")
    totals = TIMES.findall(log)
    unsynced = UNSYNCED.findall(log)
    require(len(totals) == len(unsynced) == 5, "unexpected Cycles timing census")
    first = dict(total_s=float(totals[0]), without_synchronization_s=float(unsynced[0]))
    require(first["total_s"] >= first["without_synchronization_s"], "invalid Cycles timing fields")
    return dict(observed_warmups=warmup, profiles=profiles, first_cycles_render=first)


if __name__ == "__main__":
    require(len(sys.argv) == 3, "usage: batch_routing.py R20_CUDA_DIR R22_METAL_DIR")
    require(crossover(2, 1) == 3 and crossover(2, -1) is None,
            "strict crossover or slower GPU control failed")
    print(json.dumps({backend: analyze(Path(directory), backend)
                      for backend, directory in zip(PINNED, sys.argv[1:])},
                     sort_keys=True, indent=2, allow_nan=False))
