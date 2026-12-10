"""Certify a sampled plantar witness over independent exact coordinate-error boxes."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import hashlib
import importlib.util
from itertools import product
import json
from pathlib import Path


CHECKPOINT = "9debdc4b52f02d2755ac1f912bb1ebe34d17f9ec"
AUDITOR_BLOB = "b013966751634efdd82ee93b3af290b6bba129cf"
POSES_SEMANTIC_SHA = "78766f8f3417f6c40e6425f62377e2d2cf3cbe1d835c353e4b995052132405a1"
ZERO = (Q(0),) * 3


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_auditor(path):
    raw = path.read_bytes()
    blob = hashlib.sha1(f"blob {len(raw)}".encode() + b"\0" + raw).hexdigest()
    need(blob == AUDITOR_BLOB, "unexpected public footwear auditor blob")
    spec = importlib.util.spec_from_file_location("public_footwear_auditor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def support_corners(point, face, errors):
    ranges = []
    for xyz, axes in zip((point, *face), (errors[0], errors[1], errors[1], errors[1]), strict=True):
        ranges.extend((value - error, value + error) if error else (value,)
                      for value, error in zip(xyz[:2], axes[:2], strict=True))
    for corner in product(*ranges):
        p, a, b, c = zip(corner[::2], corner[1::2], strict=True)
        den = orient(a, b, c)
        nums = orient(p, b, c), orient(a, p, c), orient(a, b, p)
        need(sum(nums) == den, "corner barycentric numerator identity")
        yield den, nums


def certify(point, face, errors):
    need(len(errors) == 2 and all(len(axes) == 3 for axes in errors), "expected independent XYZ bounds")
    if any(error is None for axes in errors for error in axes):
        return dict(status="unknown", reason="missing_coordinate_error", xy_corners=0)
    need(all(isinstance(error, Q) and error >= 0 for axes in errors for error in axes),
         "coordinate error bounds must be exact and nonnegative")
    corners = list(support_corners(point, face, errors))
    denominator = min(den for den, _ in corners), max(den for den, _ in corners)
    info = dict(xy_corners=len(corners), signed_area_twice=list(map(str, denominator)))
    # Oriented determinants are affine in each scalar coordinate separately.
    if denominator[0] <= 0 <= denominator[1]:
        return dict(status="unknown", reason="possible_projected_degeneracy", **info)

    # With nonzero denominator, each weight is linear-fractional and monotone
    # or constant in one coordinate at a time. Extrema lie at box corners.
    weights = [tuple(numerator / den for numerator in nums) for den, nums in corners]
    ranges = [(min(values), max(values)) for values in zip(*weights, strict=True)]
    info["barycentric_ranges"] = [list(map(str, item)) for item in ranges]
    if min(lo for lo, _ in ranges) <= 0:
        return dict(status="unknown", reason="strict_interior_unresolved", **info)

    # Positive weights let us take exact Z extremes at each XY corner. The
    # signed gap is also separately linear-fractional in XY, with the same den.
    skin_z, shoe_z = errors[0][2], errors[1][2]
    vertex_z = [vertex[2] for vertex in face]
    z_plane_min = min(sum(w * z for w, z in zip(bary, vertex_z, strict=True)) for bary in weights)
    z_plane_max = max(sum(w * z for w, z in zip(bary, vertex_z, strict=True)) for bary in weights)
    gap_min = point[2] - z_plane_max - skin_z - shoe_z
    gap_max = point[2] - z_plane_min + skin_z + shoe_z
    info["signed_gap_m"] = [str(gap_min), str(gap_max)]
    if gap_min > 0:
        return dict(status="clear", reason="strict_positive_gap", **info)
    if gap_max < 0:
        return dict(status="overlap", reason="strict_negative_gap", **info)
    if gap_min == gap_max == 0:
        return dict(status="touch", reason="exact_zero_gap", **info)
    return dict(status="unknown", reason="gap_includes_zero", **info)


def symmetric(xy, z):
    return ((xy, xy, z),) * 2


PROFILES = {
    "exact": symmetric(Q(0), Q(0)),
    "small_isotropic": symmetric(Q(1, 2**27), Q(1, 2**27)),
    "xy_only_0p122mm": symmetric(Q(1, 2**13), Q(0)),
    "isotropic_0p122mm": symmetric(Q(1, 2**13), Q(1, 2**13)),
    "isotropic_0p488mm": symmetric(Q(1, 2**11), Q(1, 2**11)),
    "wide_xy": symmetric(Q(1, 2**9), Q(1, 2**13)),
    "missing_shoe_z": (ZERO, (Q(0), Q(0), None)),
}


def controls(auditor):
    p = (Q(1, 32), Q(1, 32), Q(1, 2**20))
    face = ((Q(0), Q(0), Q(0)), (Q(1, 8), Q(0), Q(0)), (Q(0), Q(1, 8), Q(0)))
    z_error = Q(1, 2**19)
    z_profile = symmetric(Q(0), z_error)
    edge = (Q(1, 32), Q(1, 2**18), Q(1, 512))
    xy_error = Q(1, 2**17)
    near_edge = ((xy_error, xy_error, Q(0)), ZERO)
    skinny = (*face[:2], (Q(0), Q(1, 2**18), Q(0)))
    skinny_point = (Q(1, 128), Q(1, 2**19), Q(1, 512))
    collapsed = (*face[:2], (Q(1, 16), Q(0), Q(0)))
    tilted = (face[0], (Q(1, 8), Q(0), Q(1, 16)), (Q(0), Q(1, 8), -Q(1, 32)))
    tilted_point = p[:2] + (Q(5, 512),)
    scenarios = (
        ("near_zero_clear_small_z", p, face, symmetric(Q(0), Q(1, 2**22)), "clear", "strict_positive_gap"),
        ("near_zero_clear_overturned", p, face, z_profile, "unknown", "gap_includes_zero"),
        ("near_zero_overlap_overturned", p[:2] + (-p[2],), face, z_profile, "unknown", "gap_includes_zero"),
        ("strict_edge_supported", edge, face, symmetric(Q(1, 2**23), Q(0)), "clear", "strict_positive_gap"),
        ("near_edge_unsupported", edge, face, near_edge, "unknown", "strict_interior_unresolved"),
        ("exact_edge_not_interior", (edge[0], Q(0), edge[2]), face, (ZERO, ZERO),
         "unknown", "strict_interior_unresolved"),
        ("near_degenerate", skinny_point, skinny, (ZERO, (Q(0), xy_error, Q(0))),
         "unknown", "possible_projected_degeneracy"),
        ("exact_degenerate", skinny_point, collapsed, (ZERO, ZERO), "unknown", "possible_projected_degeneracy"),
        ("sloped_support", tilted_point, tilted, symmetric(Q(1, 2**16), Q(1, 2**16)),
         "clear", "strict_positive_gap"),
        ("reversed_sloped_support", tilted_point, tilted[::-1], symmetric(Q(1, 2**16), Q(1, 2**16)),
         "clear", "strict_positive_gap"),
        ("incomplete", p, face, PROFILES["missing_shoe_z"], "unknown", "missing_coordinate_error"),
    )
    results = {}
    for label, point, triangle, errors, expected, reason in scenarios:
        result = certify(point, triangle, errors)
        need(result["status"] == expected and result["reason"] == reason, f"unexpected control {label}: {result}")
        results[label] = result

    # These are actual admissible realizations, separately checked by the
    # original auditor or exact orientation, not simply wide output intervals.
    signed = []
    for direction in (-1, 1):
        moved = p[:2] + (p[2] + direction * z_error,)
        opposite_face = [xyz[:2] + (xyz[2] - direction * z_error,) for xyz in face]
        gap, _ = auditor.projected_gap(moved, opposite_face)
        signed.append(gap)
    need(signed[0] < 0 < signed[1], "near-zero realizations did not reverse the sign")
    results["near_zero_clear_overturned"]["attained_gaps_m"] = list(map(str, signed))

    moved_off_edge = (edge[0], edge[1] - xy_error, edge[2])
    try:
        auditor.projected_gap(moved_off_edge, face)
    except ValueError as exc:
        need("not interior" in str(exc), "unexpected independent edge-control rejection")
        results["near_edge_unsupported"]["attained_outside_support"] = True
    else:
        raise ValueError("outside-edge counterexample was incorrectly admitted")
    degenerate_realization = (*skinny[:2], (Q(0), Q(0), Q(0)))
    need(orient(*degenerate_realization) == 0 and skinny[2][1] <= xy_error,
         "degeneracy realization not in the assigned box")
    results["near_degenerate"]["attained_zero_area"] = True
    try:
        certify(p, face, (ZERO, (Q(0), Q(0), -Q(1))))
    except ValueError as exc:
        results["negative_error_rejected"] = str(exc)
    else:
        raise ValueError("invalid negative error accepted")
    return results


def witness_positions(receipt, witness):
    sample = receipt["samples"][witness["tick"]]
    side = witness["side"]
    point = sample["world"][f"skin_{side}"][witness["skin_vertex"]]
    lining = sample["world"][f"shoe_{side}"]
    face = receipt["objects"][f"shoe_{side}"]["faces"][witness["shoe_face"]]
    return tuple(map(Q, point)), [tuple(map(Q, lining[index])) for index in face]


def run(args):
    auditor = load_auditor(args.auditor)
    receipt, poses_sha = auditor.load(args.poses)
    # Independently authored scene files can have different hashes with identical observations.
    observed_fixture = {key: value for key, value in receipt.items() if key != "blend_sha256"}
    semantic = json.dumps(observed_fixture, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    need(hashlib.sha256(semantic).hexdigest() == POSES_SEMANTIC_SHA,
         "unexpected public rehearsal observations or source topology")
    baseline = auditor.audit(receipt)
    need(baseline["witness_count"] == 18, "nominal audited cohort changed")
    observations = []
    summaries = {}
    touch_realizations = []
    for profile, errors in PROFILES.items():
        statuses = Counter()
        reasons = Counter()
        surviving_nominal = Counter()
        for witness in baseline["witnesses"]:
            point, face = witness_positions(receipt, witness)
            nominal = witness["kind"]
            certificate = certify(point, face, errors)
            status = certificate["status"]
            need(status == "unknown" or status == nominal, f"certificate excluded nominal realization {witness}")
            if profile == "exact":
                need(status == nominal and certificate["signed_gap_m"] == [witness["signed_gap_m"]] * 2,
                     "exact source-audit gap did not replay")
            statuses[status] += 1
            reasons[certificate["reason"]] += 1
            if status != "unknown":
                surviving_nominal[nominal] += 1
            observations.append(dict(profile=profile, tick=witness["tick"], side=witness["side"],
                                     phase=witness["phase"], nominal=nominal, **certificate))
            if profile == "small_isotropic" and nominal == "touch":
                gaps = [auditor.projected_gap(point[:2] + (point[2] + q * errors[0][2],), face)[0]
                        for q in (-1, 1)]
                need(gaps[0] < 0 < gaps[1] and status == "unknown", "touch range was not fail-closed")
                touch_realizations.append(dict(tick=witness["tick"], side=witness["side"],
                                               attained_gaps_m=list(map(str, gaps))))
        summaries[profile] = dict(
            skin_xyz_m=[None if e is None else str(e) for e in errors[0]],
            each_shoe_vertex_xyz_m=[None if e is None else str(e) for e in errors[1]],
            statuses=statuses, reasons=reasons, surviving_nominal=surviving_nominal,
        )
    need(len(touch_realizations) == 4 and len(observations) == 126, "experiment census")

    results = dict(
        checkpoint=CHECKPOINT, auditor_blob=AUDITOR_BLOB, poses_sha256=poses_sha,
        profiles=summaries, witness_count=baseline["witness_count"], observations=observations,
        near_boundary_controls=controls(auditor), nominal_touch_sign_counterexamples=touch_realizations,
        xy_corner_evaluations=sum(row["xy_corners"] for row in observations),
        observed_offkey_midpoint_m=receipt["diagnostics"]["max_offkey_midpoint_error_m"],
        bounds_scope="hypothetical independent coordinate boxes at one captured pose; not calibrated noise or motion bounds",
        continuous_native_cloth_status="unknown", source_specific_footwear_status="unknown",
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json.dumps(results, sort_keys=True, indent=2, allow_nan=False).encode() + bytes([10]))
    print(json.dumps({tag: result["statuses"] for tag, result in summaries.items()}, sort_keys=True))
    if args.qualify_nominal:
        need(not touch_realizations, "nominal-only touch label fails under admitted nonzero coordinate errors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--auditor", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-nominal", action="store_true", help="Intentionally test the unsafe nominal-only gate")
    run(parser.parse_args())
