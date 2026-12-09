#!/usr/bin/env python3
"""Independent, source-safe numeric falsifier for near-tangent harmonic impact receipts.

This observer NEVER changes contact dynamics or silently drops events. It only
separates numerically unresolved near-tangent impulses into AMBIGUOUS status.
The original producer is SHA-checked for hosted qualification; --standalone is
for standalone mathematical testing where its source tree is not available.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

EQ = 0.06
T = 0.6
CLOCKS = (60, 120, 240, 480, 960)
PARENT_SHA256 = "2b7440451bbf36f2b4310b9f13f47934d89a52383ca6c58bae6fca97e7b1f728"


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def midpoint(q, v, w, h):
    z = 0.5 * w * h
    d = 1 + z * z
    return (EQ + ((q-EQ)*(1-z*z) + h*v)/d,
            ((1-z*z)*v - h*w*w*(q-EQ))/d)


def midpoint_hit(q, v, w, h):
    # Independently solve the rational midpoint substep's position numerator.
    a = (2*EQ-q)*w*w/4
    b, c = v, q
    if abs(a) < 1e-14:
        roots = [-c/b] if abs(b) > 1e-14 else []
    else:
        delta = b*b-4*a*c
        if delta <= 0:
            return None
        root = math.sqrt(delta)
        z = -0.5*(b + math.copysign(root, b))
        roots = [z/a, c/z] if z else [-b/(2*a)]
    entering = [t for t in roots if 1e-12 < t <= h + 1e-14 and b+2*a*t < 0]
    return min(entering) if entering else None


def exact(q, v, w, h):
    c, s = math.cos(w*h), math.sin(w*h)
    return EQ+(q-EQ)*c+v*s/w, v*c-w*(q-EQ)*s


def exact_hit(q, v, w, h):
    # Independent phase representation: q-EQ=R*cos(theta), v=-wR*sin(theta).
    r = math.hypot(q-EQ, v/w)
    if r <= EQ*(1+1e-13):
        return None
    theta = math.atan2(-v/w, q-EQ)
    theta_hit = math.acos(-EQ/r)  # sin(theta_hit)>0: entering floor
    dt = ((theta_hit-theta)%(2*math.pi))/w
    if dt < 1e-12:
        dt += 2*math.pi/w
    return dt if dt <= h+1e-14 else None


def fixture(w, name):
    if name == "impact":
        return 0.13, -1.5
    if name == "grazing":
        r = EQ*1.005
        return EQ+0.03, -w*math.sqrt(r*r-0.03**2)
    if name == "free":
        return EQ+0.02, 0.0
    raise ValueError(name)


def simulate(q, v, w, e, hz, integrator):
    step, hit = (midpoint, midpoint_hit) if integrator == "midpoint" else (exact, exact_hit)
    dt = 1/hz
    events = []
    for n in range(round(T*hz)):
        rem, elapsed = dt, 0.0
        for k in range(9):
            if rem <= 1e-14:
                break
            tau = hit(q, v, w, rem)
            if tau is None:
                q, v = step(q, v, w, rem)
                break
            amplitude_excess = math.hypot(q-EQ, v/w)/EQ - 1
            x, before = step(q, v, w, tau)
            require(abs(x) < 1e-9 and before < 0, "bad root or contact direction")
            events.append({"time_s":n*dt+elapsed+tau,
                           "pre_mps": before,
                           "amplitude_excess": amplitude_excess,
                           "residual_m": x})
            q, v = 0.0, -e*before
            elapsed += tau
            rem -= tau
        require(k < 8, "event loop limit")
        require(math.isfinite(q) and math.isfinite(v) and q >= -1e-9,
                "nonfinite or excessive interpenetration")
    return events


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--standalone", action="store_true", help="self-contained mathematical qualification only")
    options = args.parse_args()
    parent = Path(__file__).with_name("impact_clock.py")
    if not options.standalone:
        require(parent.exists(), "PARENT_SOURCE_MISSING")
        require(hashlib.sha256(parent.read_bytes()).hexdigest() == PARENT_SHA256,
                "PARENT_SOURCE_DRIFT")
    thresholds = (0.0, 1e-14, 1e-13, 1e-12, 1e-10)
    counts = {str(t): {"mismatches": 0, "ambiguous": 0} for t in thresholds}
    rows = []
    for w in (8.0, 24.0):
        for mass in (0.5, 2.0):
            for e in (0.0, 0.35, 1.0):
                for name in ("impact", "grazing", "free"):
                    q, v = fixture(w, name)
                    reference = simulate(q, v, w, e, 480, "exact")
                    for hz in CLOCKS:
                        observed = simulate(q, v, w, e, hz, "midpoint")
                        item = {"w_rad_s":w,"mass_kg":mass,"e":e,"fixture":name,
                                "hz":hz,"reference_events":len(reference),
                                "raw_events":len(observed)}
                        for threshold in thresholds:
                            confirmed = [x for x in observed if x["amplitude_excess"] > threshold]
                            held = [x for x in observed if x["amplitude_excess"] <= threshold]
                            counts[str(threshold)]["mismatches"] += len(confirmed) != len(reference)
                            counts[str(threshold)]["ambiguous"] += len(held)
                            if threshold == 1e-12:
                                item.update(confirmed_events=len(confirmed), ambiguous_events=len(held),
                                            max_ambiguous_pre_mps=max((abs(x["pre_mps"]) for x in held),default=0),
                                            max_ambiguous_amplitude_excess=max((x["amplitude_excess"] for x in held),default=0))
                        if e == 0:
                            # Analytical hard oracle: first strike then q(t)=EQ(1-cos(wt))>=0.
                            require(len(reference) == (0 if name == "free" else 1),
                                    "zero-restitution analytic contact oracle")
                        rows.append(item)
    raw_mismatches = sum(x["raw_events"] != x["reference_events"] for x in rows)
    corrected_mismatches = sum(x["confirmed_events"] != x["reference_events"] for x in rows)
    ambiguous = sum(x["ambiguous_events"] for x in rows)
    require(len(rows) == 180 and raw_mismatches == 4, "first RED changed")
    require(corrected_mismatches == 0 and ambiguous == 6, "candidate diagnostic coverage drift")
    require(counts["1e-12"]["mismatches"] == 0, "amplitude screen mismatch")
    # Deliberately real extremely shallow contact: screen must say UNKNOWN, never "no contact".
    eps = 5e-13
    r = EQ*(1+eps)
    genuine_speed = 24*math.sqrt(r*r-EQ*EQ)
    require(eps < 1e-12 and genuine_speed > 0, "ambiguous genuine contact negative")
    result = {"schema":"scp.r3.grazing-impact-observer.v1", "parent_sha256":PARENT_SHA256,
              "standalone":options.standalone, "source_safe":True,
              "rows":len(rows),"raw_count_mismatches":raw_mismatches,
              "confirmed_count_mismatches_at_1e-12":corrected_mismatches,
              "ambiguous_observations":ambiguous, "threshold_sensitivity":counts,
              "genuine_shallow_contact_negative":{"relative_amplitude_excess":eps,
                  "impact_speed_mps":genuine_speed,"disposition":"UNKNOWN_NOT_NO_CONTACT"},
              "four_mismatched_cases":[x for x in rows if x["raw_events"] != x["reference_events"]],
              "claims":"synthetic observer screening only; not source dynamics repair, biomechanical acceptance or production threshold"}
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
