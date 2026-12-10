"""Exact signed-height roots for a restricted affine moving triangle."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
import json
from math import isqrt
from pathlib import Path


LATERAL_METRES = Q(2, 25)
HEIGHT_METRES = Q(1, 1024)
POINT_X = Q(1, 4)
POINT_Y = Q(1, 4)
OWNERS = ((Q(0), Q(1, 2)), (Q(1, 2), Q(1)))


@dataclass(frozen=True)
class Affine:
    start: Q
    delta: Q

    def value(self, time):
        return self.start + self.delta * time


@dataclass(frozen=True)
class Fixture:
    width: Affine
    b_height: Affine
    c_height: Affine
    point_height: Affine


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def manufactured_fixture(width, polynomial):
    p0, p1, p2 = polynomial
    c_height = Affine(Q(1, 8), Q(1, 16))
    relative_start = p0 / width.start
    relative_delta = p2 / width.delta
    b_delta = (width.start * relative_delta + width.delta * relative_start - p1) / POINT_X
    point_height = Affine(relative_start + POINT_Y * c_height.start,
                          relative_delta + POINT_Y * c_height.delta)
    return Fixture(width, Affine(Q(0), b_delta), c_height, point_height)


def signed_numerator(fixture):
    relative_start = fixture.point_height.start - POINT_Y * fixture.c_height.start
    relative_delta = fixture.point_height.delta - POINT_Y * fixture.c_height.delta
    width = fixture.width
    b = fixture.b_height
    return (relative_start * width.start - POINT_X * b.start,
            relative_delta * width.start + relative_start * width.delta - POINT_X * b.delta,
            relative_delta * width.delta)


def plane_height(fixture, time):
    # Independent world-plane equation from the two actual triangle edge vectors.
    bx = fixture.width.value(time) * LATERAL_METRES
    bz = fixture.b_height.value(time) * HEIGHT_METRES
    cy = LATERAL_METRES
    cz = fixture.c_height.value(time) * HEIGHT_METRES
    normal = (-bz * cy, -bx * cz, bx * cy)
    x = POINT_X * LATERAL_METRES
    y = POINT_Y * LATERAL_METRES
    return -(normal[0] * x + normal[1] * y) / normal[2]


def gap(fixture, numerator, time):
    p0, p1, p2 = numerator
    return (p0 + time * (p1 + p2 * time)) / fixture.width.value(time) * HEIGHT_METRES


def roots(coefficients):
    p0, p1, p2 = coefficients
    if not p2:
        if p1:
            return [-p0 / p1], None
        return [], None if p0 else "non-isolated zero interval"
    discriminant = p1 * p1 - 4 * p2 * p0
    if discriminant < 0:
        return [], None
    top = isqrt(discriminant.numerator)
    bottom = isqrt(discriminant.denominator)
    if top * top != discriminant.numerator or bottom * bottom != discriminant.denominator:
        return [], "quadratic roots outside rational isolation scope"
    square_root = Q(top, bottom)
    return [(-p1 - square_root) / (2 * p2), (-p1 + square_root) / (2 * p2)], None


def sign(value):
    if value > 0:
        return "above"
    if value < 0:
        return "below"
    return "touch"


def event_rows(events, fixture, numerator):
    rows = []
    for index, event in enumerate(events):
        previous = events[index - 1] if index else Q(0)
        following = events[index + 1] if index + 1 < len(events) else Q(1)
        before = sign(gap(fixture, numerator, (previous + event) / 2)) if previous < event else None
        after = sign(gap(fixture, numerator, (following + event) / 2)) if event < following else None
        owners = [[str(left), str(right)] for left, right in OWNERS
                  if left <= event < right or right == 1 and event == right]
        require(len(owners) == 1, "unique event ownership")
        if before is None or after is None:
            kind = "boundary_zero"
        else:
            kind = "crossing" if before != after else "tangency"
        rows.append({"time": str(event), "owner": owners[0], "before": before, "after": after, "kind": kind})
    return rows


def calculate(fixture, expected_numerator):
    widths = [fixture.width.value(time) for time in (Q(0), Q(1))]
    if min(widths) <= 0:
        return {"status": "UNKNOWN", "reason": "projected orientation or denominator not positive throughout"}
    if POINT_X > (1 - POINT_Y) * min(widths):
        return {"status": "UNKNOWN", "reason": "whole-interval projected support not established"}
    numerator = signed_numerator(fixture)
    require(numerator == expected_numerator, "independent numerator coefficients differ")
    for tick in range(129):
        time = Q(tick, 128)
        exact_world_gap = fixture.point_height.value(time) * HEIGHT_METRES - plane_height(fixture, time)
        require(exact_world_gap == gap(fixture, numerator, time), f"plane equation mismatch at {time}")
    all_roots, abstain = roots(numerator)
    if abstain:
        return {"status": "UNKNOWN", "reason": abstain, "independent_plane_checks": 129}
    events = sorted({time for time in all_roots if 0 <= time <= 1})
    require(all(gap(fixture, numerator, time) == 0 for time in events), "root verification")
    return {
        "status": "EXACT_DECLARED_WITNESS",
        "numerator_normalized": [str(coefficient) for coefficient in numerator],
        "width_normalized": [str(fixture.width.start), str(fixture.width.delta)],
        "endpoint_labels": [sign(gap(fixture, numerator, time)) for time in (Q(0), Q(1))],
        "independent_plane_checks": 129,
        "events": event_rows(events, fixture, numerator),
    }


def experiment():
    growing = Affine(Q(1), Q(1))
    cases = {
        "two_crossings": (growing, (Q(3, 16), Q(-1), Q(1)), ["1/4", "3/4"]),
        "interior_tangency": (growing, (Q(1, 4), Q(-1), Q(1)), ["1/2"]),
        "start_boundary_zero": (growing, (Q(0), Q(1), Q(1)), ["0"]),
        "final_boundary_zero": (growing, (Q(1), Q(-1), Q(0)), ["1"]),
        "crossing_at_owned_knot": (growing, (Q(-1, 2), Q(1), Q(0)), ["1/2"]),
        "positive_no_root": (growing, (Q(1), Q(0), Q(1)), []),
        "irrational_roots": (growing, (Q(1, 8), Q(-1), Q(1)), "quadratic roots outside rational isolation scope"),
        "zero_plateau": (growing, (Q(0), Q(0), Q(0)), "non-isolated zero interval"),
        "collapsed_projection": (Affine(Q(1), Q(-1)), (Q(1), Q(1), Q(1)),
                                 "projected orientation or denominator not positive throughout"),
        "projection_support_loss": (Affine(Q(1), Q(-3, 4)), (Q(1), Q(1), Q(1)),
                                    "whole-interval projected support not established"),
    }
    outcomes = {}
    for name, (width, coefficients, expected) in cases.items():
        result = calculate(manufactured_fixture(width, coefficients), coefficients)
        if isinstance(expected, str):
            require(result["status"] == "UNKNOWN" and result["reason"] == expected, name)
        else:
            require([event["time"] for event in result["events"]] == expected, name)
        outcomes[name] = result
    double = outcomes["two_crossings"]
    require(double["endpoint_labels"] == ["above", "above"] and
            [event["kind"] for event in double["events"]] == ["crossing", "crossing"],
            "same-endpoint-sign control")
    require(outcomes["interior_tangency"]["events"][0]["kind"] == "tangency", "tangency control")
    require(outcomes["crossing_at_owned_knot"]["events"][0]["owner"] == ["1/2", "1"], "knot control")
    for name in ("start_boundary_zero", "final_boundary_zero"):
        require(outcomes[name]["events"][0]["kind"] == "boundary_zero", name)
    fixture = manufactured_fixture(growing, cases["two_crossings"][1])
    points = [Q(0), Q(1, 2), Q(1)]
    observed = [gap(fixture, signed_numerator(fixture), time) for time in points]
    interpolated_midpoint = (observed[0] + observed[-1]) / 2
    require(observed[1] < 0 < interpolated_midpoint, "linear signed-gap interpolation falsely clears")
    return {
        "fixture": "affine vertex height and projected width, fixed projected witness position",
        "lateral_scale_m": str(LATERAL_METRES), "height_scale_m": str(HEIGHT_METRES),
        "point_xy_normalized": [str(POINT_X), str(POINT_Y)],
        "cases": outcomes,
        "two_crossing_example": {"sample_times": list(map(str, points)),
                                 "actual_gap_m": list(map(str, observed)),
                                 "endpoint_interpolated_midpoint_gap_m": str(interpolated_midpoint)},
        "continuous_native_contact": "UNKNOWN",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-endpoint-signs", action="store_true")
    args = parser.parse_args()
    args.out.write_text(json.dumps(experiment(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
    if args.qualify_endpoint_signs:
        raise SystemExit("rejected endpoint-only qualification: two positive endpoints enclose two crossings")
