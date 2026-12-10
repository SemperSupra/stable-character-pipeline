"""Conservative endpoint uncertainty for the pinned projected classifier."""
from fractions import Fraction

import contact


def classify_bounded(v, w, r, s, coordinate_error, radius_error, depth=12, budget=4096):
    """Use absolute x/y errors at each endpoint and absolute radius errors.

    Coordinate error is measured in already-relative projected coordinates.
    Each admissible vertex and the radius interpolate affinely in time between
    their perturbed endpoints, keeping the input vertex correspondence.
    """
    if not isinstance(coordinate_error, (list, tuple)) or len(coordinate_error) != 2 or any(
        not isinstance(pair, (list, tuple)) or len(pair) != 2 for pair in coordinate_error
    ):
        raise ValueError("expected an x/y error pair for each endpoint")
    if not isinstance(radius_error, (list, tuple)) or len(radius_error) != 2:
        raise ValueError("expected a radius error for each endpoint")
    if any(
        not isinstance(value, Fraction) or value < 0
        for value in (*coordinate_error[0], *coordinate_error[1], *radius_error)
    ):
        raise ValueError("error bounds must be nonnegative exact fractions")

    nominal = contact.classify(v, w, r, s, depth=depth, budget=budget)
    radii = (r, s)
    if any(radius <= error for radius, error in zip(radii, radius_error)):
        raise ValueError("radius intervals must be strictly positive")

    margins = tuple(sum(pair) + error for pair, error in zip(coordinate_error, radius_error))
    if not any(margins):
        return {
            "status": nominal["status"],
            "nominal": nominal,
            "outer": nominal,
            "inner": nominal,
            "margin": ("0", "0"),
            "scale": "1",
        }

    outer_radii = tuple(radius + margin for radius, margin in zip(radii, margins))
    inner_radii = tuple(radius - margin for radius, margin in zip(radii, margins))
    # Common positive scaling keeps the exact subproblems in the source domain.
    scale = max(Fraction(1), *outer_radii)
    v_scaled = [tuple(value / scale for value in point) for point in v]
    w_scaled = [tuple(value / scale for value in point) for point in w]
    outer = contact.classify(
        v_scaled, w_scaled, *(radius / scale for radius in outer_radii), depth=depth, budget=budget
    )
    inner = {"status": "unknown", "reason": "nonpositive_eroded_endpoint"}
    if min(inner_radii) > 0:
        inner = contact.classify(
            v_scaled, w_scaled, *(radius / scale for radius in inner_radii), depth=depth, budget=budget
        )

    status = "unknown"
    if outer["status"] == "clear":
        status = "clear"
    if inner["status"] == "penetration":
        if status == "clear":
            raise RuntimeError("contradictory uncertainty certificates")
        status = "penetration"
    return {
        "status": status,
        "nominal": nominal,
        "outer": outer,
        "inner": inner,
        "margin": tuple(map(str, margins)),
        "scale": str(scale),
    }
