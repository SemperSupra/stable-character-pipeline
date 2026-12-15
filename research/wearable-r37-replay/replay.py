"""Recompute a complete lane from observations. Scientific misses remain visible."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from attachment import replay as check_layer, require, unique
from cohort import plan
import design
from validation import number, vector, close, identical, settings


def observation(data, case):
    require(identical(data["case"], case), "experiment binding")
    r, p = data["observation"], data["settings"]
    nx, nz, layout, spacing = case["grid"]
    require(identical([r["nx"], r["nz"], r["layout"], r["spacing"]], case["grid"])
            and identical(r["load"], case["load"]), "grid/load")
    geo = r["geometry"]
    require(geo["vertices"] == nx*nz and geo["faces"] == 2*(nx-1)*(nz-1)
            and close(geo["area"], .0288, 1e-12), "footprint")
    settings(p, case["k"])
    require(close(p["mass"], 7/(nx*nz)) and p["mass"] == r["mass"]
            and p["quality"] == 10 and p["air_damping"] == 5, "solver")
    require(vector(data["gravity"], 3) and data["gravity"] == [0, 0, -case["load"]]
            and data["fps"] == 24 and data["end_frame"] == 90, "clock/gravity")
    require(vector(r["mean"], 4) and vector(r["span"], 4) and min(r["span"]) >= 0
            and number(r["pin_drift"]) and 0 <= r["pin_drift"] <= 1e-5
            and number(r["max_displacement"]) and r["max_displacement"] >= 0, "R21 gauges")
    if case["load"] == 0:
        require(r["max_displacement"] <= 1e-5 and max(map(abs, r["mean"])) <= 1e-5, "rest")
    settled = max(r["span"])*.24 <= .0002
    require(r["settled"] is settled, "R21 settlement flag")
    return r["mean"][0], settled


def transfer(rows):
    observed = {}
    conditions = list(plan())
    require(len(rows) == len(conditions) == 38, "transfer census")
    for case, data in zip(conditions, rows):
        key = (tuple(case["grid"]), case["variant"], case["load"])
        require(key not in observed, "duplicate condition")
        observed[key] = observation(data, case)
    (z, ok0), (a, ok4) = list(observed.values())[:2]
    slope = (a-z)/4
    require(ok0 and ok4 and math.isfinite(slope) and slope > 0, "invalid reference")
    out = {}
    for case in conditions[2:]:
        g, variant, load = tuple(case["grid"]), case["variant"], case["load"]
        if load == 0:
            continue
        zero, ready = observed[g, variant, 0]
        area, settled = observed[g, variant, load]
        target = slope*load
        relative = abs((area-zero)/target-1)
        key = case["cohort"]+"_"+variant
        out.setdefault(key, []).append(dict(grid=g, load_m_s2=load, k=case["k"],
                    area_strain=area-zero, target=target, relative_error=relative,
                    settled=ready and settled, within_5pct=ready and settled and relative <= .05))
    summary = {k: dict(passed=sum(r["within_5pct"] for r in v), total=len(v),
                       worst_relative_error=max(r["relative_error"] for r in v),
                       unsettled=sum(not r["settled"] for r in v)) for k, v in out.items()}
    return dict(training_slope=slope, rows=out, summary=summary, frames=38*90,
                scope="R21 area-strain summaries, R33 regression and independent new grid/load pairs")


def replay(lane, directory, version):
    if lane == "attachment":
        names = ["attachment"]
    else:
        sequence = plan() if lane == "transfer" else design.cases(lane)
        names = [c["id"] for c in sequence]
    require(sorted(p.name for p in directory.iterdir()) == sorted(n+".json" for n in names),
            "missing or extra case")
    digests = {}
    def load():
        for name in names:
            data = (directory/(name+".json")).read_bytes()
            digests[name] = hashlib.sha256(data).hexdigest()
            obj = json.loads(data, object_pairs_hook=unique)
            require(identical(obj["blender"], version), "runtime mismatch")
            yield obj
    if lane == "attachment":
        result = check_layer(next(load()))
    elif lane == "transfer":
        result = transfer(list(load()))
    else:
        from gauges import analyze
        result = analyze(lane, load())
    return dict(schema="wearable-observation-replay/v1", lane=lane, blender=version,
                target_build=version == [5, 2, 5], sha256=digests, result=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=["attachment", "transfer", "shear", "bend"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--compatibility", action="store_true", help="explicit 4.3.2 pilot only")
    args = parser.parse_args()
    version = [4, 3, 2] if args.compatibility else [5, 2, 5]
    print(json.dumps(replay(args.lane, args.directory, version), allow_nan=False, sort_keys=True))
