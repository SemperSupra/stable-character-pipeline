"""Frozen before native solves, all dimensions SI. Original synthetic motion."""
import math

SHAPES = ("slim", "regular", "full")
METHODS = ("tube", "profile", "adaptive")
VARIANTS = ("on", "off", "still", "repeat", "shift")
N = 48


def plan(shape):
    if shape not in SHAPES:
        raise ValueError("unrecognized shape")
    # Same solver settings and two-pulse clock across all comparisons.
    pairs = [(m, "on") for m in METHODS] + [("profile", "off")]
    if shape == "full":
        pairs += [("adaptive", "shift"), ("profile", "shift")]
    if shape == "regular":
        pairs += [("adaptive", "still"), ("adaptive", "repeat")]
    return [dict(shape=shape, method=m, variant=v, id=f"{shape}-{m}-{v}") for m,v in pairs]


def rotation(case, f):
    return 0. if case["variant"] == "still" else .08*math.sin(math.tau*(f-1)/36)


def support(profile):
    pts = [(r*math.cos(math.tau*i/N),r*math.sin(math.tau*i/N),z)
           for z,r in profile for i in range(N)]
    faces = []
    for j in range(len(profile)-1):
        for i in range(N):
            a, b = j*N+i, j*N+(i+1)%N
            faces.append((a,b,b+N,a+N))
    return pts, faces


def body(case, frame):
    import pattern
    base = pattern.profile(case["shape"], frame)
    if case["variant"] != "shift":
        return base
    # Lower peak at station 2, both pulses unchanged in amplitude and time.
    pulse = max(r-s for (z,r),(_,s) in zip(base, pattern.profile(case["shape"], 1)))
    return [(z, r+pulse*max(0, 1-abs(j-4)/2))
            for j,(z,r) in enumerate(pattern.profile(case["shape"], 1))]
