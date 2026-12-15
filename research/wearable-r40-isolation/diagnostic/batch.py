"""Aggregate the R40 factorial captures. Run from R40 with python -m diagnostic.batch ROOT."""
import argparse
import json
from math import cos, dist, sin
from pathlib import Path
import struct

import factors
from .localize import inspect, need, unique


def binding(path, case):
    """Check G and the observed E/R controls. Full native settings belong to audit.py."""
    n = case["mesh"]
    cloth_bytes = 12 * (10*n+1) * 24*n + 10*n * 24*n
    with path.open("rb") as f:
        h = json.loads(f.readline(), object_pairs_hook=unique)
        need(h["schema"] == "sleeve/2" and
             json.dumps(h["case"], sort_keys=True) == json.dumps(case, sort_keys=True),
             "case identity")
        g = h["gravity"]
        need(len(g) == 3 and all(type(x) in (float, int) for x in g)
             and dist(g, factors.gravity(case)) < 1e-6, "gravity")
        for frame in range(1, 73):
            need(f.read(4) == struct.pack("<I", frame), "frame")
            raw = f.read(720*12)
            need(len(raw) == 720*12, "short support")
            angle = factors.rotation(case, frame)
            a, b = cos(angle), sin(angle)
            # inspect() independently checks all 48 samples per ring for coherence.
            for j, (z, r) in enumerate(factors.surface(case, frame)):
                actual = struct.unpack_from("<fff", raw, j*48*12)
                need(dist(actual, (a*r, b*r, z)) < 1e-6, "expansion or rotation")
            f.seek(cloth_bytes, 1)


def one(path, case):
    binding(path, case)
    result = inspect(path)
    need(result["case"] == case["id"] and result["mesh"] == case["mesh"], "identity")
    return {key: result[key] for key in ("first", "extrema")}


def batch(root):
    jobs = {}
    for lane in factors.ALL_LANES:
        folder = Path(root) / ("r40-" + lane) / "raw"
        cases = factors.plan(lane)
        expected = sorted(c["id"] + ".bin" for c in cases)
        need(sorted(p.name for p in folder.iterdir()) == expected, "census " + lane)
        for case in cases:
            key = case["id"]
            need(key not in jobs, "duplicate case " + key)
            jobs[key] = (folder / (key + ".bin"), case)
    need(len(jobs) == 80, "expected 80 R40 cases")
    results = {}
    for key, (path, case) in jobs.items():
        try:
            results[key] = one(path, case)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise ValueError(f"{key} — {exc}") from exc
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    print(json.dumps(batch(cli.parse_args().root), sort_keys=True,
                     allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
