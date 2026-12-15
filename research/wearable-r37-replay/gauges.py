"""Recompute R36 observables without pooling dimensions or trusting summary flags."""
from hashlib import sha256
import json
import math
from statistics import fmean

import design
from attachment import require
from validation import close, identical, settings, vector

LIMITS = {"dx_m": .0002, "dy_m": .0002, "dz_m": .0002,
          "skew_cos": .0001, "area_skew_cos": .0001, "angle_rad": .0001}
WINDOWS = {"early": (76, 90), "middle": (166, 180), "late": (226, 240)}


def gauge(mode, xyz, rest):
    def bottom(k):
        return fmean(xyz[i][k]-rest[i][k] for i in range(7))
    if mode == "bend":
        centers = [tuple(map(fmean, zip(*xyz[j:j+7]))) for j in (0, 28, 56)]
        directions = []
        for u, v in zip(centers, centers[1:]):
            y, z = v[1]-u[1], v[2]-u[2]
            require(math.hypot(y, z) > 1e-10, "collapsed bending gauge")
            directions.append(math.atan2(y, z))
        angle = math.remainder(directions[1]-directions[0], math.tau)
        return dict(dy_m=bottom(1), angle_rad=angle, dz_m=bottom(2))
    values, weights = [], []
    for i in range(56):
        if i % 7 == 6:
            continue
        a, b, c = xyz[i], xyz[i+1], xyz[i+7]
        denom = math.dist(a, b)*math.dist(a, c)
        require(denom > 1e-14, "collapsed material edge")
        cos = math.fsum((x-z)*(y-z) for x, y, z in zip(b, c, a))/denom
        require(abs(cos) < 1-1e-12, "collinear material edges")
        values.append(cos)
        weights.append((rest[i+1][0]-rest[i][0])*(rest[i+7][2]-rest[i][2]))
    return dict(dx_m=bottom(0), skew_cos=fmean(values),
                area_skew_cos=fmean(values, weights), dz_m=bottom(2))


def diff(a, b):
    return {k: a[k]-b[k] for k in a}


def small(values):
    return all(abs(v) < LIMITS[k] for k, v in values.items())


def window(rows, prior=None):
    cols = {k: [r[k] for r in rows] for k in rows[0]}
    means = {k: fmean(col) for k, col in cols.items()}
    spans = {k: max(col)-min(col) for k, col in cols.items()}
    drift = diff(means, prior["mean"]) if prior else None
    return dict(samples=len(rows), mean=means, span=spans, drift=drift,
                displacement_only=small({k:v for k,v in spans.items() if k.endswith("_m")}),
                within_window=small(spans),
                adjacent_stable=(small(spans) and prior["within_window"] and small(drift))
                                if prior else None)


def inspect(case, raw):
    rest, faces, pins = design.fixture(case)
    require(identical(case, raw["case"]) and identical(faces, raw["faces"])
            and identical(pins, raw["pins"]), "case/topology/pins")
    require(raw["fps"] == case["fps"] and close(raw["fps_base"], 1)
            and raw["gravity_enabled"] is True and close(raw["mass"], 1/9)
            and raw["quality"] == case["quality"]
            and close(raw["damping"], case["damping"]), "clock/solver")
    settings(raw["settings"], .085, case["parameter"])
    rows = raw["frames"]
    require(len(rows) == case["frames"], "frame count")
    measures, peak_pin = [], 0.
    for f, (index, g, xyz) in enumerate(rows, 1):
        require(type(index) is int and f == index and vector(g, 3)
                and math.dist(g, design.gravity(case, f)) < 1e-6, f"frame/load {f}")
        require(len(xyz) == 63 and all(vector(p, 3) for p in xyz), "vertex census")
        if f == 1:
            require(max(map(math.dist, xyz, rest)) < 1e-6, "rest mismatch")
        peak_pin = max(peak_pin, *(math.dist(xyz[i], rest[i]) for i in pins))
        require(peak_pin < 1e-5, f"pin drift at {f}")
        measures.append(gauge(case["mode"], xyz, rest))
    ratio = case["fps"]//24
    windows, prior = {}, None
    for name, (lo, hi) in WINDOWS.items():
        if (hi-1)*ratio >= len(rows):
            break
        sample = measures[(lo-1)*ratio:(hi-1)*ratio+1]
        windows[name] = prior = window(sample, prior)
    return dict(windows=windows, pin_drift_m=peak_pin, trace_sha256=sha256(
        json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()).hexdigest())


def condition(changes):
    # Dimensionless sensitivity matrix after scaling by declared diagnostic limits.
    # Use one skew gauge only, to avoid weighting it twice. Columns are doublings.
    a,b = [[r[k]/LIMITS[k] for k in ("dx_m","skew_cos","dz_m")]
           for r in (changes["shear_stiffness"], changes["tension_stiffness"])]
    area = math.hypot(*(a[i]*b[j]-a[j]*b[i] for i,j in ((0,1),(0,2),(1,2))))
    energy = math.fsum(x*x for x in a+b)
    if area <= 1e-12*energy:
        return None
    return (energy + math.sqrt(max(0., energy**2-4*area**2)))/(2*area)


def analyze(lane, observations):
    groups = {}
    for case, raw in zip(design.cases(lane), observations, strict=True):
        groups.setdefault(case["group"], {})[(case["parameter"], case["load"])] = inspect(case, raw)
    summary = {}
    for name, group in groups.items():
        names = group["baseline", 0]["windows"]
        by_time = {}
        for w in names:
            def data(p, load):
                return group[p, load]["windows"][w]
            signals = {p: diff(data(p, 4)["mean"], data(p, 0)["mean"]) for p,l in group if l == 4}
            changes = {p: diff(v, signals["baseline"]) for p,v in signals.items() if p != "baseline"}
            statuses = [r["windows"][w] for r in group.values()]
            by_time[w] = dict(changes=changes, all_spans_small=all(r["within_window"] for r in statuses),
                              all_displacements_small=all(r["displacement_only"] for r in statuses),
                              adjacent_stable=all(r["adjacent_stable"] for r in statuses)
                              if w != "early" else None,
                              scaled_condition_2=condition(changes) if lane == "shear" else None)
        summary[name] = by_time
    result = dict(summary=summary, limits=LIMITS, reference_windows_24fps=WINDOWS,
                  samples=sum(x["frames"] for x in design.cases(lane)),
                  cases={f"{g}__{p}__{l}": v for g,d in groups.items() for (p,l),v in d.items()})
    if lane == "shear":
        result["quad_exact_repeat"] = all(v["trace_sha256"] == groups["quad_repeat"][k]["trace_sha256"]
                                          for k, v in groups["quad"].items())
    return result
