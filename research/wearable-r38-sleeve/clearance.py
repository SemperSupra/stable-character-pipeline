"""Minimum signed radial gap in metres for a sampled triangulated surface.

The support is the solid of revolution of a positive piecewise linear
radius r(z). Minimize hypot(x,y)-r(z), not normal distance or pressure.
Inside a triangle between profile knots, every non-axis point lies on a
line in the triangle whose XY projection is radial (possibly stationary).
On either side of the axis the objective is affine on this line. Its
minimum is attained on a triangle edge, a knot chord, or the axis.
An axis segment also attains its minimum at a boundary or a knot.
"""

from bisect import bisect_left, bisect_right
from math import hypot, isfinite, sqrt


def _vector(v, n):
    if not isinstance(v, (list, tuple)) or len(v) != n or any(
            type(x) not in (int, float) for x in v):
        raise ValueError("coordinate shape or type")
    try:
        values = tuple(map(float, v))
    except OverflowError as exc:
        raise ValueError("coordinate overflow") from exc
    if not all(map(isfinite, values)):
        raise ValueError("nonfinite coordinate")
    return values


def _nondegenerate(a, b, c):
    u = [b[i]-a[i] for i in range(3)]
    v = [c[i]-a[i] for i in range(3)]
    scale = max(map(abs, u+v))
    if not scale or not isfinite(scale):
        raise ValueError("collapsed or unrepresentable face")
    x, y, z = (s/scale for s in u)
    i, j, k = (s/scale for s in v)
    if hypot(y*k-z*j, z*i-x*k, x*j-y*i) <= 1e-12:
        raise ValueError("degenerate or ill-conditioned face")


def _radius(z, heights, radii):
    if not heights[0] <= z <= heights[-1]:
        raise ValueError("point outside supported heights")
    i = bisect_right(heights, z)-1
    if heights[i] == z:
        return radii[i]
    t = (z-heights[i]) / (heights[i+1]-heights[i])
    return (1-t)*radii[i] + t*radii[i+1]


def _cut(a, b, z, radius):
    t = (z-a[2]) / (b[2]-a[2])
    return ((1-t)*a[0]+t*b[0], (1-t)*a[1]+t*b[1], z, radius)


def _segment(a, b):
    """Minimize along one segment with affine radius, including the cusp."""
    x, y, z, radius = a
    dx, dy, dz, dr = b[0]-x, b[1]-y, b[2]-z, b[3]-radius
    length = hypot(dx, dy)
    if not isfinite(length):
        raise ValueError("unrepresentable projection")
    best = min((hypot(x,y)-radius, a[:3]), (hypot(b[0],b[1])-b[3], b[:3]))
    if length <= abs(dr):
        return best
    # In projected arclength coordinates, rho(t)^2 = (u+t*length)^2+h^2.
    ex, ey, slope = dx/length, dy/length, dr/length
    u, h = x*ex + y*ey, abs(x*ey - y*ex)
    t = (slope*h/sqrt((1-slope)*(1+slope))-u)/length
    if 0 < t < 1:
        p = x+t*dx, y+t*dy, z+t*dz
        best = min(best, (hypot(p[0], p[1])-(radius+t*dr), p))
    return best


def _axis(a, b, c, heights, radii):
    # A unique crossing is possible only if the projection spans the origin.
    if any(min(a[i], b[i], c[i]) > 0 or max(a[i], b[i], c[i]) < 0 for i in (0,1)):
        return None
    scale = max(abs(p[i]) for p in (a,b,c) for i in (0,1))
    ax, ay, bx, by, cx, cy = (p[i]/scale for p in (a,b,c) for i in (0,1))
    u, v, w = bx*cy-by*cx, cx*ay-cy*ax, ax*by-ay*bx
    if not (min(u,v,w) > 0 or max(u,v,w) < 0):
        return None  # Edge and non-unique crossings are covered by segments.
    total = u+v+w
    z = (u/total)*a[2] + (v/total)*b[2] + (w/total)*c[2]
    z = max(a[2], min(c[2], z))  # Keep a convex combination within its endpoints.
    return -_radius(z, heights, radii), (0., 0., z)


def measure(points, triangles, profile):
    """Return the minimum, signed vertex-only comparator and face/point witness.

    Supply lists or tuples of xyz positions, ordered index triples and (z,r)
    pairs in metres. Reject uncovered vertices, malformed topology and
    extrapolation. Compare ordered topology to its expected source upstream.
    """
    if any(not isinstance(s, (list,tuple)) or not s for s in (points,triangles,profile)):
        raise ValueError("missing geometry")
    heights, radii = zip(*(_vector(p, 2) for p in profile))
    if (len(heights) < 2 or min(radii) <= 0 or not isfinite(heights[-1]-heights[0])
            or any(a >= b for a,b in zip(heights, heights[1:]))):
        raise ValueError("profile must have increasing heights and positive radii")
    vertices = []
    for raw in points:
        p = _vector(raw, 3)
        if not isfinite(hypot(p[0],p[1])):
            raise ValueError("unrepresentable radius")
        vertices.append((*p, _radius(p[2], heights, radii)))
    vertex_gap = min(hypot(x,y)-r for x,y,z,r in vertices)
    used = set()
    best = (float("inf"),)
    for index, face in enumerate(triangles):
        if (not isinstance(face, (list,tuple)) or len(face) != 3
                or any(type(i) is not int or not 0 <= i < len(vertices) for i in face)
                or len(set(face)) != 3):
            raise ValueError("invalid face indices")
        used.update(face)
        a,b,c = sorted((vertices[i] for i in face), key=lambda p:p[2])
        _nondegenerate(a,b,c)
        # Split every edge, including the one passing through the middle height.
        for start,end in ((a,b),(b,c),(a,c)):
            prev = start
            for k in range(bisect_right(heights,start[2]), bisect_left(heights,end[2])):
                hit = _cut(start, end, heights[k], radii[k])
                gap, pos = _segment(prev, hit)
                best = min(best, (gap, index, pos))
                prev = hit
            gap, pos = _segment(prev, end)
            best = min(best, (gap, index, pos))
        for k in range(bisect_right(heights,a[2]), bisect_left(heights,c[2])):
            z, r = heights[k], radii[k]
            p = _cut(a,c,z,r)
            q = _cut(a,b,z,r) if z <= b[2] else _cut(b,c,z,r)
            gap, pos = _segment(p, q)
            best = min(best, (gap, index, pos))
        crossing = _axis(a,b,c,heights,radii)
        if crossing is not None:
            best = min(best, (crossing[0], index, crossing[1]))
    if len(used) != len(vertices):
        raise ValueError("unreferenced vertex")
    gap, index, pos = best
    if not isfinite(gap) or not all(map(isfinite,pos)):
        raise ValueError("invalid witness")
    return dict(gap_m=gap, vertex_gap_m=vertex_gap, triangle=index, witness_m=pos)
