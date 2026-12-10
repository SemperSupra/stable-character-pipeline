"""Exact material-relative tangential witnesses on a single affine triangle."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
import json
from pathlib import Path


LATERAL_METRES = Q(2, 25)
FRAME_SECONDS = Q(1, 24)
Y = Q(1, 4)
TILT = Q(1, 2)


@dataclass(frozen=True)
class Affine:
    start: Q
    rate: Q = Q(0)

    def at(self, time):
        return self.start + self.rate * time


@dataclass(frozen=True)
class Trial:
    width: Affine
    point_x: Affine
    translate: Affine = Affine(Q(0))
    lift: Affine = Affine(Q(0))
    height: Q = Q(0)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def difference(first, second):
    return tuple(x - y for x, y in zip(first, second, strict=True))


def scaled(vector, amount):
    return tuple(x * amount for x in vector)


def world(x, y, lift):
    return x * LATERAL_METRES, y * LATERAL_METRES, x * LATERAL_METRES * TILT + lift


def vertices(trial, time):
    shift, height = trial.translate.at(time), trial.lift.at(time)
    return (world(shift, Q(0), height), world(shift + trial.width.at(time), Q(0), height),
            world(shift, Q(1), height))


def combination(weights, points):
    return tuple(sum(w * p for w, p in zip(weights, coordinates, strict=True))
                 for coordinates in zip(*points, strict=True))


def point(trial, time):
    x, y, z = world(trial.point_x.at(time), Y, trial.lift.at(time))
    return x, y, z + trial.height


def weights_at(trial, time):
    beta = (trial.point_x.at(time) - trial.translate.at(time)) / trial.width.at(time)
    return 1 - beta - Y, beta, Y


def inspect(trial):
    widths = [trial.width.at(t) for t in (Q(0), Q(1))]
    if min(widths) <= 0:
        return {"predicate": "UNKNOWN", "reason": "positive projected width not established"}
    offsets = [(trial.point_x.at(t) - trial.translate.at(t), trial.width.at(t)) for t in (Q(0), Q(1))]
    if not all(0 <= dx <= (1 - Y) * width for dx, width in offsets):
        return {"predicate": "UNKNOWN", "reason": "whole-interval support not established"}
    if trial.height != 0:
        return {"predicate": "NONZERO_GAP", "signed_vertical_gap_m": str(trial.height)}

    initial_weights = weights_at(trial, Q(0))
    samples = []
    for tick in range(33):
        time = Q(tick, 32)
        weights = weights_at(trial, time)
        current_vertices = vertices(trial, time)
        witness = point(trial, time)
        require(combination(weights, current_vertices) == witness, "support reconstruction")

        # Differentiate the world witness and the material point with its current
        # barycentric weights held fixed. These two paths are individually affine.
        step = Q(1 if time < 1 else -1, 256)
        later = time + step
        witness_velocity = scaled(difference(point(trial, later), witness), 1 / (step * FRAME_SECONDS))
        material_later = combination(weights, vertices(trial, later))
        material_velocity = scaled(difference(material_later, witness), 1 / (step * FRAME_SECONDS))
        relative = difference(witness_velocity, material_velocity)

        # Independent quotient/product rule for derivative of the weights.
        width = trial.width.at(time)
        beta_rate = ((trial.point_x.rate - trial.translate.rate) * width -
                     (trial.point_x.at(time) - trial.translate.at(time)) * trial.width.rate) / width**2
        transport = scaled(difference(current_vertices[1], current_vertices[0]), beta_rate / FRAME_SECONDS)
        require(transport == relative, "barycentric derivative differs from frozen-material velocity")
        require(relative[2] == TILT * relative[0] and relative[1] == 0, "relative vector left the tangent plane")
        drift = difference(witness, combination(initial_weights, current_vertices))
        if tick in (0, 16, 32):
            samples.append({
                "time": str(time), "barycentric_weights": list(map(str, weights)),
                "projected_world_m": list(map(str, witness)),
                "witness_velocity_m_s": list(map(str, witness_velocity)),
                "frozen_material_velocity_m_s": list(map(str, material_velocity)),
                "relative_tangent_velocity_m_s": list(map(str, relative)),
                "drift_from_initial_material_point_m": list(map(str, drift)),
            })
    return {"predicate": "GEOMETRIC_TOUCH", "independent_exact_checks": 33, "samples": samples}


def report():
    fixed = Affine(Q(1, 4))
    expanding = Affine(Q(1), Q(1))
    trials = {
        "fixed_projection_expanding_material": Trial(expanding, fixed),
        "fixed_projection_contracting_material": Trial(Affine(Q(2), Q(-1)), fixed),
        "moving_projection_co_deforms": Trial(expanding, Affine(Q(1, 4), Q(1, 4))),
        "moving_projection_rigid_translation_and_lift": Trial(Affine(Q(1)), Affine(Q(1, 4), Q(1, 4)),
                                                              Affine(Q(0), Q(1, 4)), Affine(Q(0), Q(1, 200))),
        "support_loss": Trial(Affine(Q(1)), Affine(Q(1, 4), Q(1))),
        "projection_collapse": Trial(Affine(Q(1), Q(-1)), fixed),
        "separated": Trial(expanding, fixed, height=Q(1, 1024)),
    }
    outcomes = {name: inspect(trial) for name, trial in trials.items()}
    expand = outcomes["fixed_projection_expanding_material"]["samples"][1]
    contract = outcomes["fixed_projection_contracting_material"]["samples"][1]
    require(expand["witness_velocity_m_s"] == contract["witness_velocity_m_s"] == ["0", "0", "0"],
            "fixed projected world witness")
    require(expand["relative_tangent_velocity_m_s"] == ["-8/25", "0", "-4/25"] and
            contract["relative_tangent_velocity_m_s"] == ["8/25", "0", "4/25"], "opposite relative slip")
    require(outcomes["fixed_projection_expanding_material"]["samples"][0]
            ["drift_from_initial_material_point_m"] == ["0", "0", "0"], "initial anchor coincidence")
    for name in ("moving_projection_co_deforms", "moving_projection_rigid_translation_and_lift"):
        require(all(row["relative_tangent_velocity_m_s"] == ["0", "0", "0"] and
                    row["witness_velocity_m_s"] != ["0", "0", "0"] for row in outcomes[name]["samples"]),
                f"world motion with zero material-relative slip: {name}")
    require(outcomes["support_loss"]["predicate"] == outcomes["projection_collapse"]["predicate"] == "UNKNOWN",
            "support rejection")
    require(outcomes["separated"]["predicate"] == "NONZERO_GAP", "separated witness")
    return {
        "frame_duration_s": str(FRAME_SECONDS), "lateral_scale_m": str(LATERAL_METRES),
        "plane_height_per_world_x": str(TILT), "cases": outcomes,
        "native_contact_and_physical_friction": "UNKNOWN",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--qualify-world-motion-heuristic", action="store_true")
    args = parser.parse_args()
    args.out.write_bytes((json.dumps(report(), indent=2, sort_keys=True) + "\n").encode("utf-8"))
    if args.qualify_world_motion_heuristic:
        raise SystemExit("rejected world-motion heuristic: identical world velocity gives opposite material-relative slip")
