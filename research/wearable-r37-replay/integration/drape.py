"""Replay a moving-support drape in SI units, using the circumscribed analytic sphere."""
import hashlib
import json
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from attachment import triangle_distance, require, unique
from validation import identical, close, vector, number

VARIANTS = ("visible", "hidden", "sweep", "disabled")
PINS = (0, 10, 110, 120)
REST = [(i*.032-.16, j*.032-.16, .16) for j in range(11) for i in range(11)]
FACES = []
for j in range(10):
    for i in range(10):
        a = j*11 + i
        FACES += ([[a,a+1,a+11],[a+1,a+12,a+11]] if (i+j)%2
                  else [[a,a+1,a+12],[a,a+12,a+11]])
EDGES = sorted({tuple(sorted((i,j))) for tri in FACES for i,j in zip(tri, tri[1:]+tri[:1])})
SLOTS = [int(i%20 in (0,1,18,19)) for i in range(200)]
TOL = 1e-6


def geometry(data, variant, version):
    require(data["schema"] == "spherical-drape/v1" and data["variant"] == variant
            and identical(data["blender"], version), "variant/build")
    require(data["fps"] == 24 and close(data["units"], 1.)
            and vector(data["gravity"], 3) and math.dist(data["gravity"], (0,0,-9.81)) < TOL,
            "units/clock/gravity")
    require(identical(data["faces"], FACES) and identical(data["slots"], SLOTS), "panel topology")
    panel, trim = data["materials"]
    require(panel == ["panel", 1.] and trim[0] == "trim" and close(trim[1], .6), "material binding")
    skin = data["support_initial_m"]
    require(len(skin) == 162 and all(vector(v,3) and close(math.dist(v,[0,0,.01]),.1)
                                      for v in skin), "support geometry")
    # Verify a closed, consistently wound triangular support and bound its inscribed radius.
    faces = data["support_faces"]
    require(len(faces) == 320 and all(len(f) == 3 and all(type(i) is int and 0 <= i < 162
            for i in f) for f in faces), "support face census")
    directed = {(i,j) for f in faces for i,j in zip(f, f[1:]+f[:1])}
    require(len(directed) == 960 and all((j,i) in directed for i,j in directed)
            and {i for i,j in directed} == set(range(162)), "support topology")
    rmin = min(triangle_distance((0,0,.01), *(skin[i] for i in f)) for f in faces)
    require(.097 < rmin <= .100001, "support footprint")
    return .1-rmin


def interval_bound(a, b, d0, d1, depth=0):
    """Lower bound for an affine triangle trajectory in relative coordinates.

    A fixed barycentric combination moves no faster than the fastest vertex.
    In either half interval it lies within half that distance of an endpoint.
    Only refine inconclusive spans. A returned nonpositive bound is not a hit.
    """
    travel = max(map(math.dist, a, b))
    bound = min(d0, d1)-travel/2
    if bound > TOL or min(d0, d1) <= TOL or depth == 8:
        return bound
    mid = [tuple((x+y)/2 for x,y in zip(p,q)) for p,q in zip(a,b)]
    dm = triangle_distance((0,0,0), *mid)-.1
    return min(interval_bound(a, mid, d0, dm, depth+1),
               interval_bound(mid, b, dm, d1, depth+1))


def measure(data, variant, version):
    bound = geometry(data, variant, version)
    rows = data["frames"]
    require(len(rows) == 72, "incomplete drape")
    peak_pin = peak_strain = 0.
    minimum = (math.inf, 0, 0)
    first = None
    lower = math.inf
    prior = None
    for frame, r in enumerate(rows, 1):
        t = (frame-1)/71
        center = (.012*math.sin(math.tau*t), 0., .05-.04*math.cos(math.tau*t))
        require(type(r["frame"]) is int and r["frame"] == frame and vector(r["center_m"], 3)
                and math.dist(center, r["center_m"]) < TOL and number(r["support_residual_m"])
                and 0 <= r["support_residual_m"] < TOL, "rigid motion/clock")
        alpha = {"sweep": t, "hidden": 0.}.get(variant, 1.)
        guide, = r["guide"]
        require(guide[0] == "guide" and close(guide[1], alpha) and r["hidden"] is (variant == "hidden"),
                "visual state")
        require(r["collider"] is True and r["collision"] is (variant != "disabled")
                and close(r["mass_setting"], .025) and r["pin_group"] == "Corners", "mechanical state")
        xyz = r["xyz_m"]
        require(len(xyz) == 121 and all(vector(v, 3) for v in xyz), "evaluated coordinates")
        if frame == 1:
            require(max(map(math.dist, REST, xyz)) < TOL, "initial panel")
        peak_pin = max(peak_pin, *(math.dist(xyz[i], REST[i]) for i in PINS))
        require(peak_pin < 1e-5, "pin drift")
        peak_strain = max(peak_strain, *(abs(math.dist(xyz[i],xyz[j])/math.dist(REST[i],REST[j])-1)
                                         for i,j in EDGES))
        relative = [tuple(x-c for x,c in zip(p, r["center_m"])) for p in xyz]
        gaps = [triangle_distance((0,0,0), *(relative[i] for i in f))-.1 for f in FACES]
        gap, face = min((g,k) for k,g in enumerate(gaps))
        if prior is not None and variant != "disabled":
            old, previous = prior
            for k, ids in enumerate(FACES):
                lower = min(lower, interval_bound([old[i] for i in ids], [relative[i] for i in ids],
                                                  previous[k], gaps[k]))
        prior = relative, gaps
        minimum = min(minimum, (gap, frame, face))
        if gap < -TOL and first is None:
            first = frame
    return dict(min_gap_m=minimum[0], frame=minimum[1], triangle=minimum[2],
                first_penetration_frame=first, peak_pin_m=peak_pin, max_abs_edge_strain=peak_strain,
                radial_faceting_m=bound,
                linear_gap_lower_bound_m=None if variant == "disabled" else lower)


def compare(raw, version):
    require(set(raw) == set(VARIANTS), "drape case census")
    result = {k: measure(raw[k], k, version) for k in VARIANTS}
    ref = raw["visible"]
    for k in VARIANTS[1:]:
        require(all(identical(raw[k][field], ref[field]) for field in
                    ("support_faces", "support_initial_m", "materials", "faces", "slots")),
                "unmatched fixture")
    differences = {k:max(math.dist(x,y) for a,b in zip(ref["frames"], raw[k]["frames"])
                         for x,y in zip(a["xyz_m"], b["xyz_m"])) for k in VARIANTS[1:]}
    controls = dict(linear_clear=all(result[k]["linear_gap_lower_bound_m"] > TOL for k in VARIANTS[:3]),
                    clear=all(result[k]["min_gap_m"] > TOL for k in VARIANTS[:3]),
                    visual_invariance=max(differences["hidden"],differences["sweep"]) <= TOL,
                    disabled_negative=result["disabled"]["min_gap_m"] < -.01
                                      and differences["disabled"] > .01)
    return dict(variants=result, peak_position_difference_m=differences, controls=controls,
                frames_per_case=72, fps=24, blender=version,
                scope="sampled native cloth against moving faceted support, analytic 100 mm sphere reference")


def replay(directory, version):
    require(sorted(p.name for p in directory.iterdir()) == sorted(k+".json" for k in VARIANTS),
            "missing or extra case")
    payloads = {k:(directory/(k+".json")).read_bytes() for k in VARIANTS}
    result = compare({k:json.loads(v, object_pairs_hook=unique) for k,v in payloads.items()}, version)
    result["sha256"] = {k:hashlib.sha256(v).hexdigest() for k,v in payloads.items()}
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--compatibility", action="store_true")
    args = parser.parse_args()
    receipt = replay(args.directory, [4,3,2] if args.compatibility else [5,2,5])
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    require(all(receipt["controls"].values()), "drape regression")
