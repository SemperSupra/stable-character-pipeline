"""Post hoc minimax rest fit for R38. No dynamic equilibrium or textile limit."""
from fractions import Fraction as Q
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design
import pattern

# Exact arithmetic in millimetres. Float conversion only at fixture boundaries.
N, LO, HI, BUDGET = 11, 4, 9, 66


def solve(loads):
    """Maximize g = min_i(ease_i - loads_i), with fixed total ease.

    The k most demanding stations need their loads plus k*g, the rest
    at least LO each. Every such prefix bounds g, as does each upper cap.
    The minimum bound is achievable by max(LO, load_i + g) and distributing
    any unused budget in proportion to remaining headroom.
    """
    if len(loads) != N or any(type(v) not in (int,Q) or v < 0 for v in loads):
        raise ValueError("expected eleven nonnegative rational excursions in mm")
    ordered = sorted(map(Q, loads), reverse=True)
    bounds = [(HI-ordered[0], "individual_cap")]
    for k in range(1, N+1):
        bounds.append(((BUDGET-(N-k)*LO-sum(ordered[:k]))/k, f"top_{k}"))
    gap, active = min(bounds)
    allocated = [max(Q(LO), d+gap) for d in loads]
    spare = BUDGET-sum(allocated)
    result = [e+spare*(HI-e)/(N*HI-sum(allocated)) for e in allocated]
    if (sum(result) != BUDGET or min(result) < LO or max(result) > HI
            or min(e-d for e,d in zip(result, loads)) != gap):
        raise ArithmeticError("primal or bound mismatch")
    return result, gap, active


def feasible(loads, gap):
    minimum = [max(LO, d+gap) for d in loads]
    return max(minimum) <= HI and sum(minimum) <= BUDGET


def envelope(shape):
    """Use only the two observed motion families. The larger pulse peaks at f55."""
    base = pattern.neutral(shape)
    peak = [design.body(dict(shape=shape, variant=v), 55)[2:-2] for v in ("on","shift")]
    result = []
    for i, r in enumerate(base):
        mm = 1000*(max(rows[i][1] for rows in peak)-r)
        exact = Q(round(mm*1000), 1000)
        if abs(mm-float(exact)) > 1e-10:
            raise ValueError("peak exceeds micrometre grid precision")
        result.append(exact)
    return result


def ease(shape):
    """Station apothem clearances, in metres."""
    return [float(v/1000) for v in solve(envelope(shape))[0]]


def radii(shape):
    return [(b+e)/pattern.COS for b,e in zip(pattern.neutral(shape), ease(shape))]


def sleeve(shape):
    """Static sleeve mesh with the original vertex, face and rim correspondence."""
    _, faces, pins = pattern.sleeve(shape, "profile")
    v = [(r*math.cos(math.tau*i/24), r*math.sin(math.tau*i/24), z)
         for z,r in zip(pattern.HEIGHTS, radii(shape)) for i in range(24)]
    return v, faces, pins


def challenge(shape, frame, station=4):
    """Relocate the pulse after fitting. Sleeve station 0 is body station 2."""
    if type(station) is not int or not 0 <= station < N:
        raise ValueError("invalid challenge station")
    base = pattern.profile(shape,1)
    pulse = max(b-a for (_,a),(_,b) in zip(base, pattern.profile(shape,frame)))
    return [(z,r+pulse*max(0.,1-abs(j-2-station)/2)) for j,(z,r) in enumerate(base)]


def audit(shape):
    loads = envelope(shape)
    selected, gap, bound = solve(loads)
    # A 1 µm lower minimax loss is the same as a 1 µm larger gap.
    if not feasible(loads,gap) or feasible(loads,gap+Q(1,1000)):
        raise ArithmeticError("incorrect optimality certificate")
    single = [8*max(Q(0),1-Q(abs(j-4),2)) for j in range(N)]
    outside = min(e-d for e,d in zip(selected,single))
    return dict(shape=shape, ease_m=ease(shape), excursion_mm=list(map(float,loads)),
                active_bound=bound, best_gap_mm=float(gap), exact_gap_mm=str(gap),
                one_um_lower_loss_feasible=False, station4_gap_mm=float(outside),
                any_station_this_fit_mm=float(min(selected)-8))


def main():
    report = dict(scope="post hoc, fixed rest polygons, aligned station radial gaps only",
                  cases=[audit(s) for s in pattern.SHAPES],
                  any_station_best_gap_mm=float(solve([8]*N)[1]),
                  interior_station_best_gap_mm=float(solve([4]+[8]*9+[4])[1]),
                  any_station_min_budget_zero_gap_mm=8*N)
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
