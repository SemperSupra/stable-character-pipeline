"""Prespecified extension to the frozen R38 design. All distances in metres."""
import math
import design
import pattern
from robust import fit

MOTIONS = ("on", "shift", "challenge")
CUTS = ("profile", "adaptive", "minimax")


def cases(shape):
    if shape not in design.SHAPES:
        raise ValueError("shape")
    # Keep the new motion out of the optimizer. Match the first two cuts and
    # compare the same third cut with either world-fixed or body-following rim.
    return [dict(shape=shape, method=m, variant=v, rim=r, id=f"fit-{shape}-{m}-{v}-{r}")
            for v in MOTIONS for m in CUTS
            for r in (("fixed", "follow", "corrected") if m == "minimax" else ("fixed",))]


def commands(case):
    """Empirical inverse of a one-substep angular lead with quality fixed at 12.

    This is a falsifiable observation model for the keyed transform. It does
    not assert how the solver works. Recheck using evaluated world positions.
    """
    prior = 0.
    for f in range(1,73):
        target = design.rotation(case, f)
        prior = (12*target+prior)/13 if case["rim"]=="corrected" else target
        yield prior


def surface(case, f):
    if case["variant"] == "challenge":
        return fit.challenge(case["shape"], f, station=4)
    return design.body(case, f)


def shell(case):
    if case["method"] == "minimax":
        return fit.sleeve(case["shape"])
    return pattern.sleeve(case["shape"], case["method"])


def error(points, rest, pins, theta):
    """Discrepancy to material coordinates carrying the original rim offset."""
    c,s = math.cos(theta), math.sin(theta)
    return max(math.dist(points[i], (x*c-y*s, y*c+x*s, z))
               for i in pins for x,y,z in (rest[i],))


def comparisons(delta):
    return {f"{v}_rim_delta_m": delta(f"minimax-{v}-fixed", f"minimax-{v}-follow")
            for v in MOTIONS}


def matched(shape):
    """Same corrected rim on all cuts. Repeat the two-motion cut as a control."""
    if shape not in design.SHAPES:
        raise ValueError("shape")
    return [dict(shape=shape, method=m, variant=v, rim="corrected",
                 id=f"match-{shape}-{m}-{v}-corrected")
            for v in MOTIONS for m in CUTS]


def plan(fit_trial, matched_trial):
    if fit_trial and matched_trial:
        raise ValueError("choose one experiment")
    return matched if matched_trial else cases if fit_trial else design.plan
