"""Sampled sphere vs layer replay. No continuum, collision-solver or anatomy claim."""
import hashlib
import json
import math
from pathlib import Path
import sys

# Absolute replay tolerances for this sub-metre synthetic test only.
EPS_M = 1e-6
ANCHOR_LIMIT_M = 2e-4
FACES = [[i, i+a, i+b] for i in range(12) if i % 4 != 3 for a, b in ((1, 5), (5, 4))]
LAYERS = ('intact', 'lift', 'dent')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite(v):
    return type(v) in (float, int) and abs(v) < math.inf


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def dot(a, b):
    return math.fsum(x*y for x, y in zip(a, b))


def triangle_distance(p, a, b, c):
    """Orthogonal projection onto the closed triangle, including its boundary."""
    u, v, w = sub(b, a), sub(c, a), sub(p, a)
    uu, uv, vv = dot(u, u), dot(u, v), dot(v, v)
    det = uu*vv - uv*uv
    require(det > 1e-12, 'collapsed/ill-conditioned triangle')
    s, t = dot(w, u), dot(w, v)
    x, y = (vv*s-uv*t)/det, (uu*t-uv*s)/det
    if min(x, y, 1-x-y) >= 0:
        return math.hypot(*(z-x*du-y*dv for z, du, dv in zip(w, u, v)))

    def edge(r, q):
        d, h = sub(q, r), sub(p, r)
        alpha = min(1., max(0., dot(d, h)/dot(d, d)))
        return math.hypot(*(z-alpha*dz for z, dz in zip(h, d)))
    return min(edge(a, b), edge(b, c), edge(c, a))


def read_mesh(data, support=False):
    faces, count = ([], 6) if support else (FACES, 16)
    indices = data['triangles']
    require(indices == faces and all(type(i) is int for f in indices for i in f), 'ordered topology')
    points = data['xyz_m']
    require(isinstance(points, list) and len(points) == count and
            all(isinstance(v, list) and len(v) == 3 and all(finite(x) for x in v)
                for v in points), 'vertex census or nonfinite coordinate')
    return points


def support_pose(frame, poles):
    # Compare measured support to an analytic motion oracle, then reconstruct
    # the attachment frame from the measured poles, never from patch positions.
    phase = (frame-1)*math.pi/36
    angle = .3*math.sin(phase)
    origin = (.04*math.sin(phase), .02*math.cos(phase), .8)
    basis = ((math.cos(angle), 0, -math.sin(angle)), (0, 1, 0), (math.sin(angle), 0, math.cos(angle)))
    for i, pole in enumerate(poles):
        expected = [x+(-1)**i*.1*y for x, y in zip(origin, basis[i//2])]
        require(math.dist(pole, expected) <= EPS_M, f'support pose at {frame}')
    center = tuple(math.fsum(axis)/6 for axis in zip(*poles))
    axes = [tuple(x/.2 for x in sub(poles[i], poles[i+1])) for i in (0, 2, 4)]
    radius = math.fsum(math.dist(center, pole) for pole in poles)/6
    return center, axes, radius


def nominal(i):
    return (.06*(i%4)-.08, .06*(i//4)-.10, .102)


def measure(points, center, axes, radius):
    local = [tuple(dot(sub(v, center), axis) for axis in axes) for v in points]
    anchor = max(math.dist(local[i], nominal(i)) for i in (0, 3, 12, 15))
    vertex_gap = min(math.dist(p, center) for p in points) - radius
    gap, face = min((triangle_distance(center, *(points[j] for j in f))-radius, i)
                    for i, f in enumerate(FACES))
    return local, dict(anchor_error_m=anchor, gap_m=gap, closest_face=face,
                       vertex_gap_m=vertex_gap, detached=anchor > ANCHOR_LIMIT_M,
                       penetrated=gap < -EPS_M)


def replay(raw):
    require(raw['schema'] == 'moving-layer/v1' and raw['fps'] == 24 and len(raw['frames']) == 72,
            'schema or frame census')
    version = raw['blender']
    require(isinstance(version, list) and len(version) == 3 and
            all(type(v) is int and v >= 0 for v in version), 'version')
    rows = {name: [] for name in LAYERS}
    for i, frame in enumerate(raw['frames'], 1):
        require(type(frame['frame']) is int and frame['frame'] == i and finite(frame['time_s'])
                and abs(frame['time_s']-(i-1)/24) < 1e-10, f'clock at {i}')
        require(set(frame['layers']) == set(LAYERS), f'layer census at {i}')
        pose = support_pose(i, read_mesh(frame['support'], support=True))
        for name in LAYERS:
            local, metrics = measure(read_mesh(frame['layers'][name]), *pose)
            # Known oracle is separate from measurement. A wrong displacement
            # or stale frame must not count as successful fault detection.
            lift, dent = name == 'lift' and i == 25, name == 'dent' and i == 37
            for j, p in enumerate(local):
                x, y, z = nominal(j)
                z += .012*lift - .003*(dent and j in (5, 6, 9, 10))
                require(math.dist(p, (x, y, z)) < EPS_M, f'{name} point {j} at {i}')
            require(metrics['detached'] == lift and metrics['penetrated'] == dent
                    and metrics['vertex_gap_m'] > EPS_M
                    and abs(metrics['gap_m']-(.002+.012*lift-.003*dent)) < EPS_M
                    and abs(metrics['anchor_error_m']-.012*lift) < EPS_M,
                    f'{name} contact or attachment at {i}')
            rows[name].append(dict(frame=i, **metrics))
    summary = {}
    for name, samples in rows.items():
        summary[name] = dict(min_gap_m=min(r['gap_m'] for r in samples),
                             max_anchor_error_m=max(r['anchor_error_m'] for r in samples),
                             faults=[r for r in samples if r['penetrated'] or r['detached']])
    return dict(scope='sampled prescribed spherical support and layers only', blender=version,
                frames=72, fps=24, replay_tolerance_m=EPS_M, anchor_limit_m=ANCHOR_LIMIT_M,
                layers=summary)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON key')
    return result


if __name__ == '__main__':
    source, = sys.argv[1:]
    payload = Path(source).read_bytes()
    receipt = replay(json.loads(payload, object_pairs_hook=unique))
    receipt['raw_sha256'] = hashlib.sha256(payload).hexdigest()
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
