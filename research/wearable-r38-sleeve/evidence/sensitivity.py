"""Sensitivity of the original sleeve captures. Authenticate ZIP digests upstream.

Alternate diagonals change the observation surface without rerunning physics.
The nominal faceting screen is sampled, with no inference about solver substeps.
"""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clearance
import design
import observe
from attachment import require, unique


def _normal(a, b, c):
    x, y, z = (j-i for i, j in zip(a, b))
    p, q, r = (j-i for i, j in zip(a, c))
    return y*r-z*q, z*p-x*r, x*q-y*p


def _alternate(quads, triangles):
    # observe.summarize already bound each pair to the two valid windings.
    other = []
    for j, (a, b, c, d) in enumerate(quads):
        if triangles[2*j][2] == c:
            other.extend(((a,b,d), (b,c,d)))
        else:
            other.extend(((a,b,c), (a,c,d)))
    return other


def _case(case, data, version):
    obs = observe.summarize(case, data, version)
    rows = data["frames"]
    initial = rows[0]["xyz"]
    area = math.fsum(math.hypot(*_normal(*(initial[i] for i in t)))/2
                     for t in rows[0]["triangles"])
    conservative, changed, inward = [], [], 0
    peak_delta, rim_error, max_deficit = 0., 0., 0.
    peak_frame = 1
    tol = observe.TOL
    for sample, row in zip(obs["samples"], rows, strict=True):
        f, xyz, tri = row["frame"], row["xyz"], row["triangles"]
        profile = design.body(case, f)
        # Each nominal support ring is an inscribed regular N-gon. The
        # smallest radius in its cross-section is r(z)*cos(pi/N).
        deficit = max(r for z,r in profile)*(1-math.cos(math.pi/design.N))
        max_deficit = max(max_deficit, deficit)
        gap = sample["gap_m"]
        if gap < -deficit-tol:
            conservative.append(f)
        alternate = clearance.measure(xyz, _alternate(data["faces"], tri), profile)["gap_m"]
        if min(gap, alternate) < -tol and max(gap, alternate) > tol:
            changed.append(f)
        delta = abs(gap-alternate)
        if delta > peak_delta:
            peak_delta, peak_frame = delta, f
        # Compare with a hypothetical co-rotating rim, retaining its initial
        # radial offset. The actual solver pins are fixed in the world frame.
        theta = design.rotation(case, f)
        co, si = math.cos(theta), math.sin(theta)
        for i in data["pins"]:
            x, y, z = initial[i]
            target = (x*co-y*si, x*si+y*co, z)
            rim_error = max(rim_error, math.dist(xyz[i], target))
        for i,j,k in tri:
            a,b,c = xyz[i], xyz[j], xyz[k]
            nx,ny,_ = _normal(a,b,c)
            inward += nx*(a[0]+b[0]+c[0]) + ny*(a[1]+b[1]+c[1]) < 0
    return dict(negative_frames=obs["negative_frames"],
                conservative_negative_frames=len(conservative),
                max_nominal_faceting_m=max_deficit, tolerance_m=tol,
                alternate_sign_changes=len(changed), sign_change_frames=changed,
                max_gap_delta_m=peak_delta, max_gap_delta_frame=peak_frame,
                peak_world_pin_error_m=obs["peak_pin_m"],
                peak_corotating_pin_error_m=rim_error, inward_triangles=inward,
                rest_area_m2=area, mass_setting=data["settings"]["mass"],
                mass_area_note="Equal vertex count and mass setting across different rest areas "
                               "do not establish equal textile areal density.")


def audit(raw_directory_path, shape, *, version=(5,2,5)):
    """Return one row per frozen geometry/variant, with explicit pilot opt-in."""
    directory = Path(raw_directory_path)
    cases = design.plan(shape)
    require(tuple(version) in ((5,2,5), (4,3,2)), "unsupported native build")
    names = {case["id"]+".json" for case in cases}
    require({p.name for p in directory.iterdir()} == names, "incomplete or unexpected cohort")
    output = {}
    for case in cases:
        key = case["id"]
        raw = json.loads((directory/(key+".json")).read_bytes(), object_pairs_hook=unique)
        output[key] = _case(case, raw, list(version))
    return output
