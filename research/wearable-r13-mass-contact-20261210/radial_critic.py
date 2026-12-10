"""Original synthetic radial critic: static edge or linearly moving vertex.
Not moving-edge, triangle/mesh, finite-cylinder, or Blender qualification.
"""
import argparse
import json
import math


def minimum(a, b, r0, r1):
    """Minimum of |a+t(b-a)|^2 - (r0+t(r1-r0))^2, t in [0,1]."""
    if len(a) != 2 or len(b) != 2 or not all(math.isfinite(x) for x in (*a, *b, r0, r1)) or min(r0, r1) <= 0:
        raise ValueError("invalid finite radial fixture")
    dx, dy = b[0]-a[0], b[1]-a[1]
    dr = r1-r0
    qa = dx*dx+dy*dy-dr*dr
    qb = 2*(a[0]*dx+a[1]*dy-r0*dr)
    if not all(map(math.isfinite, (qa, qb))):
        raise ValueError("nonrepresentable quadratic")
    def evaluate(t):
        # Convex combination avoids overflowing differences in interpolation.
        x, y = (1-t)*a[0]+t*b[0], (1-t)*a[1]+t*b[1]
        r = (1-t)*r0+t*r1
        q = x*x+y*y-r*r
        if not math.isfinite(q):
            raise ValueError("nonrepresentable squared margin")
        return q, t
    endpoints = [evaluate(0.), evaluate(1.)]
    candidates = endpoints.copy()
    if qa > 0 and qb < 0 and -qb/2 < qa:
        candidates.append(evaluate((-qb/2)/qa))
    q, t = min(candidates)
    return {"q_m2": q, "t": t, "endpoint_min_m2": min(x[0] for x in endpoints)}


def classify(q, tol=1e-12):
    if not math.isfinite(q):
        raise ValueError("nonfinite margin")
    return "penetration" if q < -tol else "clear" if q > tol else "boundary_unknown"


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def summarize(rows):
    return {"cases": len(rows), "endpoint_false_clear": sum(r["endpoint"] == "clear" and r["critic"] == "penetration" for r in rows), "boundary_unknown": sum(r["critic"] == "boundary_unknown" for r in rows), "rows": rows}


def edges():
    rows = []
    for r in (.1, .15, .2):
        for ratio in (.95, 1.01, 1.05, 1.2):
            for angle in (15, 30, 45, 60):
                theta = math.radians(angle)
                x, y = r*ratio*math.cos(theta), r*ratio*math.sin(theta)
                got = minimum((x, -y), (x, y), r, r)
                oracle = x*x-r*r  # symmetric chord nearest point is midpoint
                require(abs(got["q_m2"]-oracle) < 1e-14 and abs(got["t"]-.5) < 1e-12, "chord oracle mismatch")
                rows.append({"radius": r, "endpoint_ratio": ratio, "half_angle_deg": angle, "endpoint": classify(got["endpoint_min_m2"]), "critic": classify(got["q_m2"]), **got})
    require(len(rows) == 48, "edge census")
    return summarize(rows)


def temporal():
    rows = []
    for offset in (.05, .12, .18, .24):
        for r0 in (.1, .15, .2):
            for r1 in (.1, .15, .2):
                a, b = (-.3, offset), (.3, offset)
                got = minimum(a, b, r0, r1)
                # Independent grid witness; approximate upper bound on the
                # exact minimum, not a second exact continuous-time solver.
                grid = min((-.3+.6*(i/1000))**2+offset**2-(r0+(r1-r0)*(i/1000))**2 for i in range(1001))
                require(-1e-14 <= grid-got["q_m2"] <= 1e-7, "grid witness disagreement")
                rows.append({"offset": offset, "r0": r0, "r1": r1, "endpoint": classify(got["endpoint_min_m2"]), "critic": classify(got["q_m2"]), **got})
    require(len(rows) == 36, "temporal census")
    # Linear and concave quadratics: endpoints suffice; near tangent abstains.
    require(minimum((.2,0),(.2,0),.1,.2)["t"] == 1, "concave endpoint")
    require(classify(minimum((-.3,.15),(.3,.15),.15,.15)["q_m2"]) == "boundary_unknown", "tangent abstention")
    return summarize(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=("edges", "temporal"))
    args = parser.parse_args()
    for a,b,r0,r1 in [((0,0),(1,1),0,.1), ((math.nan,0),(1,1),.1,.1), ((1e308,0),(-1e308,0),.1,.1)]:
        try:
            minimum(a,b,r0,r1)
        except ValueError:
            pass
        else:
            raise RuntimeError("invalid input accepted")
    result = edges() if args.lane == "edges" else temporal()
    require(result["endpoint_false_clear"] > 0, "negative control did not expose endpoint-only critic")
    print(json.dumps({"lane": args.lane, "scope": "analytic infinite circular cylinder radial surrogate; no triangle or swept-edge acceptance", **result}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
