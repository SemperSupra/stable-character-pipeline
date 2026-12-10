"""Exercise bounded nonlinear VF/EE motion on the pinned affine R20 probe."""
from collections import Counter
import csv
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
R20_CHECKPOINT = "0318a794e52ca29b9ac223bf822ddf95df6f0062"
PROBE_BLOB = "8d6459719a2e500d88d7f017e8e6219ab7da9aa3"
LIBRARY_PIN = "ad973f2f7c8c1eedede754cd8b57e474fbed6d20"
TOLERANCE = Q(1, 2**20)
MODES = ("endpoint", "max_per_object", "max_per_source", "sum")


@dataclass(frozen=True)
class Fixture:
    label: str
    gap: Q
    curve_a: Q = -Q(3, 32)
    curve_b: Q = Q(1, 32)
    error_a: Q = Q(1, 64)
    error_b: Q = Q(3, 64)
    bias_a: Q = -Q(1, 64)
    bias_b: Q = Q(3, 64)
    center: Q = Q(1, 2)
    separation: Q = Q(0)
    missing: str = ""
    partitions: tuple = (1, 2)


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def fixtures():
    total = Q(3, 16)
    h = Q(1, 32)
    yield Fixture("center_cross", Q(5, 32))
    yield Fixture("center_tangent", total)
    yield Fixture("center_clear", Q(13, 64))
    yield Fixture("off_center_cross", Q(5, 32), center=Q(3, 8))
    yield Fixture("off_center_tangent", total, center=Q(3, 8))
    yield Fixture("near_tangent_clear", total + Q(1, 2**28))
    yield Fixture("positive_separation_hit", total + h - Q(1, 128), separation=h)
    yield Fixture("positive_separation_tangent", total + h, separation=h)
    yield Fixture("positive_separation_clear", total + h + Q(1, 128), separation=h)
    yield Fixture("common_mode_clears_after_split", Q(3, 32), curve_a=-Q(1, 16), curve_b=-Q(1, 16),
                  error_a=Q(1, 64), error_b=Q(1, 64), bias_a=Q(1, 64), bias_b=Q(1, 64),
                  partitions=(1, 2, 4))
    yield Fixture("clear_with_cancelled_position_bias", Q(5, 32), error_a=Q(1, 32), error_b=Q(1, 32),
                  bias_a=Q(1, 32), bias_b=Q(1, 32))
    yield Fixture("missing_motion_bound", Q(5, 32), missing="curve_b")
    yield Fixture("missing_position_bound", total, missing="position_a")
    yield Fixture("missing_vertex_identity", Q(5, 32), missing="vertex_correspondence")


def parabola(time, center):
    return 1 - 4 * (time - center)**2


def nominal_motion(fixture):
    # Constants plus parabolic translations, with separate x, y and z components.
    return ((Q(1, 32), -Q(1, 64), fixture.curve_a),
            (-Q(1, 64), Q(1, 64), fixture.curve_b))


def primitives(kind):
    if kind == "vf":
        return ((Q(0), Q(0), Q(0)),), ((-Q(1), -Q(1), Q(0)), (Q(1), -Q(1), Q(0)), (Q(0), Q(1), Q(0)))
    return ((-Q(1), Q(0), Q(0)), (Q(1), Q(0), Q(0))), ((Q(0), -Q(1), Q(0)), (Q(0), Q(1), Q(0)))


def positions(kind, fixture, t):
    curve = parabola(t, fixture.center)
    parts = primitives(kind)
    return tuple(
        tuple(tuple(x + velocity * curve + origin for x, velocity, origin in zip(vertex, shift, base))
              for vertex in vertices)
        for vertices, shift, base in zip(parts, nominal_motion(fixture),
                                        ((Q(0), Q(0), fixture.gap), (Q(0), Q(0), Q(0))))
    )


def reference(fixture, left, right):
    """Exact 3D distance extrema for these overlapping projected primitives."""
    times = (left, right, fixture.center) if left < fixture.center < right else (left, right)
    arch = [parabola(t, fixture.center) for t in times]
    shift_a, shift_b = nominal_motion(fixture)
    # This verifies VF lies in the triangle's central square and EE crosses in XY.
    require(
        all(max(abs((a - b) * v) for v in arch) < Q(1, 4)
            for a, b in zip(shift_a[:2], shift_b[:2], strict=True)),
        "reference projection overlap precondition",
    )
    # The reference realizes independent signed constant biases within both endpoint bounds.
    require(abs(fixture.bias_a) <= fixture.error_a and abs(fixture.bias_b) <= fixture.error_b,
            "reference endpoint error precondition")
    true_gaps = [
        fixture.gap + fixture.bias_a - fixture.bias_b + (fixture.curve_a - fixture.curve_b) * value
        for value in arch
    ]
    lower, upper = min(true_gaps), max(true_gaps)
    min_distance = Q(0) if lower <= 0 <= upper else min(abs(lower), abs(upper))
    if fixture.separation == 0:
        truth = "hit" if lower < 0 < upper else "tangent" if min_distance == 0 else "clear"
    else:
        truth = "hit" if min_distance < fixture.separation else "tangent" if min_distance == fixture.separation else "clear"
    return dict(truth=truth, signed_gap_interval=(str(lower), str(upper)), minimum_distance=str(min_distance))


def errors(fixture, left, right):
    # On a subinterval, any component of the quadratic minus its secant is
    # c (t-left)(t-right). The max absolute parabolic deviation is at its midpoint.
    width_squared = (right - left)**2
    shifts = nominal_motion(fixture)
    motion = tuple(max(map(abs, vector)) * width_squared for vector in shifts)
    return (fixture.error_a, fixture.error_b), motion


def swept_candidate(a_left, a_right, b_left, b_right, radius_a, radius_b, separation):
    # Independently expand the two swept hulls before comparing their exact intervals.
    a_axes = tuple(zip(*(a_left + a_right)))
    b_axes = tuple(zip(*(b_left + b_right)))
    return all(
        max(a) + radius_a + separation >= min(b) - radius_b
        and max(b) + radius_b + separation >= min(a) - radius_a
        for a, b in zip(a_axes, b_axes, strict=True)
    )


def to_double(value):
    binary = float(value)
    require(Q.from_float(binary) == value, f"binary64 representation lost a bound or coordinate: {value}")
    return repr(binary)


def make_requests():
    queries = []
    treatments = []
    for kind in ("vf", "ee"):
        for fixture in fixtures():
            truth = reference(fixture, Q(0), Q(1))
            if fixture.missing:
                treatments.append(dict(kind=kind, fixture=fixture.label, mode="withheld", partitions=0,
                                       analytic=truth, missing=fixture.missing, status="unknown", count=0))
                continue
            for n in fixture.partitions:
                for mode in MODES:
                    sections = []
                    for i in range(n):
                        left, right = Q(i, n), Q(i + 1, n)
                        a_left, b_left = positions(kind, fixture, left)
                        a_right, b_right = positions(kind, fixture, right)
                        position, motion = errors(fixture, left, right)
                        groups = tuple(p + m for p, m in zip(position, motion, strict=True))
                        margin = fixture.separation + {
                            "endpoint": Q(0),
                            "max_per_object": max(groups),
                            "max_per_source": sum(map(max, zip(position, motion, strict=True))),
                            "sum": sum(groups),
                        }[mode]
                        expected_candidate = swept_candidate(
                            a_left, a_right, b_left, b_right, *groups, fixture.separation
                        )
                        expected_mode_candidate = swept_candidate(
                            a_left, a_right, b_left, b_right, Q(0), Q(0), margin
                        )
                        require(mode != "sum" or expected_candidate == expected_mode_candidate,
                                "moving-primitive AABB expansion did not compose")
                        section_truth = reference(fixture, left, right)
                        require(section_truth["truth"] == "clear" or expected_candidate,
                                "exact inflated swept box omitted actual nonlinear contact")
                        name = f"{kind}:{fixture.label}:{mode}:{n}:{i}"
                        coord = (a_left + b_left + a_right + b_right)
                        fields = [name, kind, to_double(margin), to_double(TOLERANCE), "50000"]
                        fields.extend(to_double(value) for point in coord for value in point)
                        queries.append(" ".join(fields))
                        sections.append(dict(name=name, exact_aabb=expected_mode_candidate,
                                             sum_expanded_aabb=expected_candidate,
                                             interval=(str(left), str(right)),
                                             position_error=tuple(map(str, position)), motion_error=tuple(map(str, motion)),
                                             physical_margin=str(fixture.separation), delivered_margin=str(margin),
                                             analytic=section_truth, method=mode))
                    treatments.append(dict(kind=kind, fixture=fixture.label, mode=mode, partitions=n,
                                           analytic=truth, sections=sections, count=n))
    return treatments, queries


def run(label, qualify_naive=False):
    probe_root = HERE / "public_r20"
    raw_probe = (probe_root / "probe.cpp").read_bytes()
    blob = hashlib.sha1(f"blob {len(raw_probe)}".encode() + b"\0" + raw_probe).hexdigest()
    require(blob == PROBE_BLOB, "probe source pin")
    checkout = subprocess.check_output(["git", "-C", str(probe_root / "upstream"), "rev-parse", "HEAD"], text=True).strip()
    require(checkout == LIBRARY_PIN, "Tight Inclusion checkout pin")
    treatments, queries = make_requests()
    input_bytes = (chr(10).join(queries) + chr(10)).encode()
    output_bytes = subprocess.run([probe_root / "probe"], input=input_bytes, stdout=subprocess.PIPE,
                                  check=True).stdout
    (HERE / f"{label}-requests.txt").write_bytes(input_bytes)
    (HERE / f"{label}-results.tsv").write_bytes(output_bytes)
    results = csv.reader(io.StringIO(output_bytes.decode()), delimiter=chr(9))
    totals = Counter()
    by_mode = {mode: Counter() for mode in (*MODES, "withheld")}
    by_kind = {kind: Counter() for kind in ("vf", "ee")}
    for treatment in treatments:
        mode = treatment["mode"]
        if mode != "withheld":
            unknown_sections = 0
            for section in treatment["sections"]:
                name, kind, aabb, padded, possible, toi, achieved, err = next(results)
                require(name == section["name"] and kind == treatment["kind"], "paired request and receipt")
                predicted, is_padded, possible = [value == "1" for value in (aabb, padded, possible)]
                require(predicted == section["exact_aabb"], f"exact swept comparison mismatch {name}")
                require(not predicted or is_padded, f"padding shrank swept candidate set {name}")
                achieved, err = float(achieved), float(err)
                toi = None if toi == "inf" else float(toi)
                require((possible and toi is not None and 0 <= toi <= 1) or (not possible and toi is None),
                        f"invalid library time {name}")
                # Exact swept separation is an independent clearance certificate.
                # Otherwise the bounded classifier may clear only on a negative oracle
                # result at the requested precision.
                unknown = predicted and (possible or achieved > float(TOLERANCE))
                if mode == "sum" and section["analytic"]["truth"] != "clear":
                    require(unknown, f"composed contract falsely cleared {name}")
                unknown_sections += unknown
                section.update(aabb=predicted, padded_aabb=is_padded, possible=possible, candidate_time=toi,
                               achieved_tolerance=achieved, numerical_error=err, accepted_clear=not unknown)
                for counter in (totals, by_mode[mode], by_kind[kind]):
                    counter["library_calls"] += 1
                    counter["swept_candidates"] += predicted
                    counter["possible"] += possible
                    counter["above_tolerance"] += achieved > float(TOLERANCE)
            treatment["status"] = "unknown" if unknown_sections else "clear"
        for counter in (totals, by_mode[mode], by_kind[treatment["kind"]]):
            counter["treatments"] += 1
            counter[treatment["status"]] += 1
            counter["reference_" + treatment["analytic"]["truth"]] += 1
            counter["false_clear"] += treatment["status"] == "clear" and treatment["analytic"]["truth"] != "clear"

    require(next(results, None) is None, "surplus library receipts")
    for kind in ("vf", "ee"):
        lookup = {(g["fixture"], g["mode"], g["partitions"]): g["status"]
                  for g in treatments if g["kind"] == kind}
        # Discriminating controls require both unsafe aggregation policies to fail.
        for mode in ("endpoint", "max_per_object", "max_per_source"):
            require(lookup["center_cross", mode, 1] == "clear", f"missing false-clear witness {kind} {mode}")
        require(lookup["center_cross", "sum", 1] == lookup["center_tangent", "sum", 1] == "unknown",
                f"composed crossing/tangency not withheld {kind}")
        require(lookup["center_clear", "sum", 1] == "clear", f"composed clear missing {kind}")
        require(lookup["common_mode_clears_after_split", "sum", 1] == "unknown"
                and lookup["common_mode_clears_after_split", "sum", 2] == "clear"
                and lookup["common_mode_clears_after_split", "sum", 4] == "clear",
                f"subdivision did not recover clearance {kind}")
    require(by_mode["sum"]["false_clear"] == by_mode["withheld"]["false_clear"] == 0,
            "conservative classifier false clear")

    summary = dict(r20_checkpoint=R20_CHECKPOINT, probe_blob=PROBE_BLOB, tight_inclusion_commit=LIBRARY_PIN,
                   executable_sha256=hashlib.sha256((probe_root / "probe").read_bytes()).hexdigest(),
                   input_sha256=hashlib.sha256(input_bytes).hexdigest(),
                   output_sha256=hashlib.sha256(output_bytes).hexdigest(),
                   target_tolerance=str(TOLERANCE), outer_minimum_separation_metric="componentwise L-infinity",
                   native_continuous_status="unknown", totals=totals, by_mode=by_mode, by_kind=by_kind,
                   treatments=treatments)
    (HERE / f"{label}-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + chr(10))
    print(json.dumps(dict(totals=totals, by_mode=by_mode, by_kind=by_kind), sort_keys=True))
    if qualify_naive:
        require(not by_mode["endpoint"]["false_clear"] and not by_mode["max_per_object"]["false_clear"]
                and not by_mode["max_per_source"]["false_clear"], "unsafe endpoint/max-only modes falsely cleared nonlinear contact")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "receipt", "--qualify-naive" in sys.argv[2:])
