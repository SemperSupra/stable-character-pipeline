"""Original R38 sleeve fixtures. SI units. No measured anatomy or cloth limits."""
import argparse
import json
import math
from statistics import fmean

SHAPES = ("slim", "regular", "full")
HELD_OUT = "full"
METHODS = ("tube", "profile", "adaptive")
SECTORS = 24
HEIGHTS = tuple((30 + 24*j)/1000 for j in range(11))
GORES = tuple(n for n in range(1, SECTORS+1) if SECTORS % n == 0)
HALF = math.pi / SECTORS
COS = math.cos(HALF)
# Ten equal height steps from ankle to cuff. Independent pulse fields are
# unavailable to the fit constructor, which sees neutral radii only.
_NEUTRAL_MM = {
    "slim":    (32, 33, 35, 38, 42, 47, 51, 52, 50, 47, 45),
    "regular": (37, 38, 40, 44, 49, 55, 60, 62, 60, 56, 53),
    "full":    (41, 43, 46, 52, 60, 66, 69, 68, 65, 60, 57),
}
_EXCURSION = {
    "slim":    (0, 0, .04, .11, .33, .64, .89, 1, .69, .26, 0),
    "regular": (0, 0, .03, .14, .42, .69, .92, 1, .71, .29, 0),
    "full":    (0, .02, .10, .33, .66, .90, 1, .80, .56, .19, 0),
}


def neutral(shape):
    if shape not in SHAPES:
        raise ValueError("unknown morphology")
    return [v/1000 for v in _NEUTRAL_MM[shape]]


def profile(shape, frame):
    """Piecewise-linear radius on Z. Frames 37–72 use a larger held-out pulse."""
    if type(frame) is not int or not 1 <= frame <= 72:
        raise ValueError("frame must be 1..72")
    base = neutral(shape)
    phase = (frame-1) % 36
    amp = (.006 if frame <= 36 else .008) * math.sin(math.pi*phase/36)**2
    rings = [(z, r+amp*w) for z, r, w in zip(HEIGHTS, base, _EXCURSION[shape])]
    return [(-.03, base[0]), (0., base[0]), *rings, (.30, base[-1]), (.33, base[-1])]


def fit(radii, method):
    """Return sleeve circumradii. Ease is measured at polygon apothems."""
    if (method not in METHODS or len(radii) != len(HEIGHTS)
            or any(type(r) not in (int, float) or not .01 <= r <= .15 for r in radii)):
        raise ValueError("invalid sleeve request")
    if method == "tube":
        return [(max(radii)+.006)/COS] * len(radii)
    # Equal ring-summed ease budget for both fitted methods. Weight by bulge
    # above the end-to-end taper. Retain at least 4 mm per station and cap at
    # 9 mm. Fall back to uniform when there is no measurable bulge.
    ease = [.006] * len(radii)
    if method == "adaptive":
        weights = [max(0., r - (radii[0] + (radii[-1]-radii[0])*i/(len(radii)-1)))
                   for i, r in enumerate(radii)]
        if sum(weights) > 1e-12:
            ease = [.004] * len(radii)
            unspent = .002 * len(radii)
            active = list(range(len(radii)))
            while active and unspent > 1e-14:
                total = math.fsum(weights[i] for i in active)
                shares = {i: unspent * (weights[i]/total if total > 1e-12 else 1/len(active))
                          for i in active}
                for i, share in shares.items():
                    add = min(.009-ease[i], share)
                    ease[i] += add
                    unspent -= add
                active = [i for i in active if ease[i] < .009-1e-14]
    return [(r+e)/COS for r, e in zip(radii, ease)]


def sleeve(shape, method):
    """Return ordered vertices, outward quads and the fixed upper rim."""
    radii = fit(neutral(shape), method)
    vertices = [(r*math.cos(math.tau*i/SECTORS), r*math.sin(math.tau*i/SECTORS), z)
                for z, r in zip(HEIGHTS, radii) for i in range(SECTORS)]
    faces = []
    for j in range(len(radii)-1):
        for i in range(SECTORS):
            a, b = j*SECTORS+i, j*SECTORS+(i+1) % SECTORS
            faces.append((a, b, b+SECTORS, a+SECTORS))
    return vertices, faces, list(range(len(vertices)-SECTORS, len(vertices)))


def flatten(shape, method, gores):
    """One repeated cutting panel. Coordinates are seam lines without allowances.

    At each height the panel width equals its polygonal arc length. Heights
    unfold one trapezoid per ring interval without changing face area. A wider
    panel imposes a shear, even when both seam lengths and total area agree.
    """
    if type(gores) is not int or gores not in GORES:
        raise ValueError("equal panels must exactly tile the circumference")
    radii = fit(neutral(shape), method)
    count = SECTORS // gores
    step = count+1
    pitch = [2*r*math.sin(HALF) for r in radii]
    ys = [0.]
    worst, seam, area = 0., 0., 0.
    for j in range(1, len(radii)):
        dz = HEIGHTS[j]-HEIGHTS[j-1]
        dr = radii[j]-radii[j-1]
        dy = math.hypot(dz, COS*dr)
        ys.append(ys[-1]+dy)
        dp = pitch[j]-pitch[j-1]
        # At offset q cells from the cut center, the affine local map from
        # flat to the 3D face has simple shear -q*dp/dy and unit determinant.
        # The largest singular stretch occurs at the outermost cell.
        gamma = ((count-1)/2)*abs(dp)/dy
        worst = max(worst, math.hypot(1., gamma/2)+gamma/2-1.)
        seam = max(seam, abs(math.hypot(dz, dr)/math.hypot(dy, count*dp/2)-1.))
        area += SECTORS*(pitch[j-1]+pitch[j])*dy/2
    panel = [((i-count/2)*p, y) for p, y in zip(pitch, ys) for i in range(step)]
    faces = [(a, a+1, a+1+step, a+step) for j in range(len(radii)-1)
             for a in range(j*step, j*step+count)]
    # One row of indices per copy. Right endpoints on each copy sew to
    # the next copy's left endpoints, including the final wrap.
    mapping = [[j*SECTORS+(k*count+i) % SECTORS
                for j in range(len(radii)) for i in range(step)] for k in range(gores)]
    metrics = dict(gores=gores, max_principal_stretch_minus_one=worst,
                   max_abs_seam_strain=seam, total_net_area_m2=area)
    return dict(shape=shape, method=method, units="m", net_panel_xy=panel,
                panel_quads=faces, panel_to_mesh=mapping,
                sew_right_to_next_left=[(j*step+count, j*step) for j in range(len(radii))],
                metrics=metrics)


# Geometric illustration of a panel-count trade-off, never a fabric allowance.
DISTORTION_TARGET = .05


def choose(shape, method):
    return next(g for g in GORES if
                flatten(shape, method, g)["metrics"]["max_principal_stretch_minus_one"]
                <= DISTORTION_TARGET)


def screen(shape, method):
    """Rigid rest-sleeve screen. No contact solver or material calibration.

    Each fitted ring is regular, so its closest edge reaches the apothem.
    Between aligned, piecewise-linear body and sleeve knots the radial
    difference is affine. The minimum over height occurs at a knot.
    """
    apo = [r*COS for r in fit(neutral(shape), method)]
    def gaps(frame):
        return [r-b for r, (_, b) in zip(apo, profile(shape, frame)[2:-2])]

    def minimum(lo, hi):
        value, frame, ring = min((v, f, j) for f in range(lo, hi+1)
                                 for j,v in enumerate(gaps(f)))
        return dict(radial_gap_m=value, frame=frame, ring=ring)

    # Counterexample. Move the excursion maximum to a narrow lower station.
    # This synthetic challenge is outside the proposed motion family.
    shifted = gaps(1)[2]-.008
    return dict(shape=shape, method=method, held_out_shape=shape == HELD_OUT,
                initial_min_m=min(gaps(1)), initial_mean_m=fmean(gaps(1)),
                first_pulse=minimum(1,36), larger_pulse=minimum(37,72),
                shifted_peak_ring2_gap_m=shifted, selected_gores=choose(shape,method),
                panels=[flatten(shape,method,g)["metrics"] for g in GORES])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", nargs=2, metavar=("SHAPE", "METHOD"),
                        help="emit repeated flat panel, seam IDs and surface mapping")
    parser.add_argument("--gores", type=int, choices=GORES, help="override geometric selection")
    args = parser.parse_args()
    if args.export:
        shape, method = args.export
        out = flatten(shape, method, args.gores or choose(shape, method))
    else:
        if args.gores:
            parser.error("--gores requires --export")
        out = dict(scope="synthetic stationary sleeve versus prescribed radial motion",
                   distortion_target=DISTORTION_TARGET,
                   cases=[screen(s,m) for s in SHAPES for m in METHODS])
    print(json.dumps(out, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
