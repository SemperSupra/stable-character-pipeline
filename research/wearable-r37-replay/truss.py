"""Small-strain truss challenger for the original pinned R21 triangle grid.

R33 (d380e975392161c14e9b39b564dfc7b69bf6f942, directional.py) imposed a
uniform axial strain to estimate spring energy. Here we solve for the free
in-plane displacements under distributed load. Common inverse mean edge
length was selected retrospectively from four variants on R33. It remains
a hypothesis about transfer, not Blender source or material calibration.
"""
import math

ANCHOR = (7, 9, "alternating", "uniform")
BASE = 0.085
W, H = 0.12, 0.24


def _grid(nx, nz, layout, spacing):
    if any(type(n) is not int or not 2 <= n <= 17 for n in (nx, nz)):
        raise ValueError("outside bounded grid")
    if layout not in ("single", "mirror", "alternating") or spacing not in ("uniform", "x", "z"):
        raise ValueError("unsupported triangle grid")
    if (spacing == "x" and nx % 2 == 0) or (spacing == "z" and nz % 2 == 0):
        raise ValueError("spacing would move a boundary")
    points, edges = [], []
    for j in range(nz):
        for i in range(nx):
            x = W * (i + (0.25 if spacing == "x" and i % 2 else 0)) / (nx - 1)
            z = H * (j + (0.25 if spacing == "z" and j % 2 else 0)) / (nz - 1)
            p = len(points)
            points.append((x, z))
            if i:
                edges.append((p - 1, p))
            if j:
                edges.append((p - nx, p))
            if i and j:
                flip = layout == "mirror" or (layout == "alternating" and (i + j) % 2)
                edges.append((p - nx, p - 1) if flip else (p - nx - 1, p))
    return points, edges


def _solve(a, b, bandwidth):
    """Eliminate free unknowns of the symmetric positive definite band."""
    n = len(b)
    for k in range(n):
        if not a[k][k] > 1e-12:
            raise ValueError("singular truss")
        stop = min(n, k + bandwidth + 1)
        for i in range(k + 1, stop):
            if a[i][k]:
                scale = a[i][k] / a[k][k]
                for j in range(k + 1, stop):
                    a[i][j] -= scale * a[k][j]
                b[i] -= scale * b[k]
    for i in reversed(range(n)):
        end = min(n, i + bandwidth + 1)
        b[i] = (b[i] - math.fsum(a[i][j] * b[j] for j in range(i + 1, end))) / a[i][i]
    return b


def compliance(nx, nz, layout, spacing):
    """Return a comparative axial response, valid only for this parameterization."""
    pts, edges = _grid(nx, nz, layout, spacing)
    n = 2 * nx * (nz - 1)  # x and z per node except the pinned top
    a = [[0.] * n for _ in range(n)]
    weight = 7. / len(pts)  # same per-node setting as R33
    force = [0., -weight] * (n // 2)
    lengths = [math.dist(pts[i], pts[j]) for i, j in edges]
    mean = math.fsum(lengths) / len(edges)
    rows = []
    for (i, j), length in zip(edges, lengths):
        dx, dz = [(q - p) / length for p, q in zip(pts[i], pts[j])]
        row = [(2*i, -dx), (2*i+1, -dz), (2*j, dx), (2*j+1, dz)]
        rows.append(row)
        for p, x in row:
            for q, y in row:
                if p < n and q < n:
                    a[p][q] += x * y / mean
    u = _solve(a, force.copy(), 2 * nx + 3) + [0.] * (2 * nx)
    internal = [0.] * len(u)
    energy2 = 0.
    for row in rows:
        extension = math.fsum(u[p] * x for p, x in row)
        energy2 += extension**2 / mean
        for p, x in row:
            internal[p] += extension * x / mean
    residual = max(abs(x - y) for x, y in zip(internal[:n], force))
    work = math.fsum(x * y for x, y in zip(u[:n], force))
    if not residual <= 1e-9 or not math.isclose(work, energy2, rel_tol=1e-9):
        raise ValueError("truss balance")
    # Area mean of du_z/dz by the boundary integral. Top displacement is zero.
    strain = -math.fsum((pts[i+1][0] - pts[i][0]) * (u[2*i+1] + u[2*i+3]) / 2
                        for i in range(nx - 1)) / (W * H)
    if not math.isfinite(strain) or strain <= 0:
        raise ValueError("invalid axial response")
    return strain


def setting(nx, nz, layout, spacing):
    """Scale R21's common stiffness multiplier from geometry only, before solving cloth."""
    return BASE * (compliance(nx, nz, layout, spacing) / compliance(*ANCHOR))
