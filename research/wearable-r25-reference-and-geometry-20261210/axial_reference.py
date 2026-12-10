#!/usr/bin/env python3
"""Exact 1D hanging chain and ideal binary32 coordinate observation."""
import argparse
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import struct

N, PITCH, BOTTOM = 7, F(".03"), F(".06")
LENGTH = N * PITCH
STRAINS = tuple(map(F, (".0000925", ".000925", ".00925")))
STEPS = tuple(map(F, (".2", ".1", ".05", ".025", ".01", ".001", ".0001", ".00001", ".000001")))
OBSERVERS = {"world": (F(0), F(0)), "translated_world": (F(1), F(0)),
             "translated_bottom_relative": (F(1), 1+BOTTOM)}
PUBLIC_CHECKPOINT = "084b4be7fc4130d0c59de94c4dd120f8411d0fe6"
R24_SHIFT_SCALE = (F("1.521456702844367e-7"), F("1.7776513150380424e-7"))


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def dyadic(power):
    return F(2)**power


def binary32(value):
    """Round a bounded rational directly to finite IEEE binary32, ties to even."""
    if value == 0:
        return F(0), dyadic(-150)
    magnitude = abs(value)
    exponent = magnitude.numerator.bit_length()-magnitude.denominator.bit_length()
    exponent -= magnitude < dyadic(exponent)
    quantum = dyadic(max(-149, exponent-23))
    units = magnitude/quantum
    base, rest = divmod(units.numerator, units.denominator)
    tick = base + (2*rest > units.denominator or
                   (2*rest == units.denominator and base % 2 == 1))
    rounded = tick * quantum
    need(rounded < dyadic(128), "finite binary32 domain")
    return (-rounded if value < 0 else rounded), quantum/2


def hardware_round(value):
    return F(struct.unpack(">f", struct.pack(">f", float(value)))[0])


def equilibrium(multiplier, reference_mean_strain, translation):
    """Index bottom to top, equal hanging nodal loads, base axial rigidity one."""
    load = 2*reference_mean_strain/(N+1)
    coordinates = [BOTTOM+translation+LENGTH]
    for hanging_count in range(N,0,-1):
        tension = hanging_count*load
        coordinates.append(coordinates[-1] - PITCH*(1 + tension/multiplier))
    coordinates.reverse()
    residual = reactions(coordinates, multiplier, load)
    need(all(r == 0 for r in residual), "exact local force balance")
    return coordinates


def reactions(coordinates, multiplier, load):
    forces = [multiplier*((b-a)/PITCH - 1) for a,b in zip(coordinates, coordinates[1:])]
    return [b-a-load for a,b in zip([F(0)]+forces, forces)]


def axial_gauge(positions):
    lengths = [b-a for a,b in zip(positions,positions[1:])]
    need(all(length > 0 for length in lengths), "strict edge order")
    return sum(lengths)/LENGTH-1


def observe(points, origin):
    stored, limits = zip(*(binary32(z-origin) for z in points))
    need(all(abs(x-origin-y) <= b and hardware_round(x-origin)==y
             for x,y,b in zip(points,stored,limits)), "independent binary32 cross-check")
    return axial_gauge(stored), stored, limits


def assay(strain, half_width, observer):
    translation, origin = OBSERVERS[observer]
    plus, minus = [equilibrium(1+s*half_width,strain,translation) for s in (1,-1)]
    analytic = -strain
    central = (axial_gauge(plus)-axial_gauge(minus))/(2*half_width)
    need(central == -strain/(1-half_width**2), "closed-form central difference")
    truncation = central-analytic
    observed_plus, stored_plus, upper = observe(plus, origin)
    observed_minus, stored_minus, lower = observe(minus, origin)
    need(stored_plus[-1] == stored_minus[-1], "shared upper endpoint")
    observed = (observed_plus-observed_minus)/(2*half_width)
    error = observed-central
    # In 1D all interior endpoint errors telescope. The identical top
    # endpoint cancels again between the two perturbation cases.
    bound = (upper[0]+lower[0])/(LENGTH*2*half_width)
    need(abs(error) <= bound, "binary32 storage bound")
    return dict(reference_strain=str(strain), bracket=str(half_width), observer=observer,
                analytic=str(analytic), exact_finite_difference=str(central),
                truncation_error=str(truncation), binary32_finite_difference=str(observed),
                binary32_storage_error=str(error), binary32_error_bound=str(bound),
                binary32_total_error=str(observed-analytic),
                quantized_bottom=[str(stored_minus[0]),str(stored_plus[0])],
                force_balance_residual="0", zero_observed_slope=observed==0)


def controls(rows):
    need(binary32(1+dyadic(-24))[0] == 1 and
         binary32(1+3*dyadic(-24))[0] == 1+dyadic(-22), "opposite parity ties to even")
    subnormal = dyadic(-149)
    need(binary32(subnormal/2)[0] == 0 and
         binary32(-3*subnormal/2)[0] == -2*subnormal, "signed subnormal ties")
    midpoint_plus = 1+dyadic(-24)+dyadic(-80)
    need(binary32(midpoint_plus)[0] == 1+dyadic(-23) and
         hardware_round(midpoint_plus) == 1, "binary64 staging negative")
    identity = equilibrium(F(1),F(0),F(0))
    need(axial_gauge(identity) == 0, "zero force equilibrium")
    wrong = equilibrium(F(1),STRAINS[1],F(0))
    wrong[3] += PITCH/100
    need(max(map(abs,reactions(wrong,F(1),STRAINS[1]/4))) == F(".02"),
         "deliberately wrong equilibrium must have a residual")
    targets = [row for row in rows if row["reference_strain"] == str(STRAINS[1])]
    need(any(row["zero_observed_slope"] and F(row["analytic"]) != 0
             for row in targets if row["observer"] == "translated_world"),
         "erased physical response negative")
    need(all(not row["zero_observed_slope"] for row in rows
             if row["observer"] == "translated_bottom_relative"), "relative observer control")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="write the exact JSON receipt here")
    args = parser.parse_args()
    rows = [assay(*cell) for cell in itertools.product(STRAINS,STEPS,OBSERVERS)]
    controls(rows)
    focus = [row for row in rows if row["reference_strain"] == str(STRAINS[1])]
    scope = dict(model="seven axial spring edges, identical rest lengths, equal fixed gravity-equivalent "
                       "nodal loads, clamped upper endpoint, one axial displacement per free node",
                 datum_note="The middle axial strain is a declared R24-scale input.",
                 nominal_reference_strain=str(STRAINS[1]), edge_pitch_m=str(PITCH), active_length_m=str(LENGTH),
                 reference_bottom_m=str(BOTTOM), observers={k:list(map(str,v)) for k,v in OBSERVERS.items()},
                 published_context_checkpoint=PUBLIC_CHECKPOINT, r24_shift_scale=list(map(str,R24_SHIFT_SCALE)))
    nominal = []
    for row in focus:
        error = F(row["binary32_storage_error"])
        nominal.append(dict(bracket=float(F(row["bracket"])), observer=row["observer"],
                            exact_fd=float(F(row["exact_finite_difference"])),
                            truncation=float(F(row["truncation_error"])), observed_fd=float(F(row["binary32_finite_difference"])),
                            storage_error=float(error), storage_bound=float(F(row["binary32_error_bound"])),
                            storage_to_r24_shift=[float(abs(error)/shift) for shift in R24_SHIFT_SCALE]))
    zero_counts = {k:sum(r["zero_observed_slope"] for r in rows if r["observer"]==k)
                   for k in OBSERVERS}
    exact_by_step = {r["bracket"]:F(r["exact_finite_difference"]) for r in focus if r["observer"]=="world"}
    width_change = exact_by_step["1/20"]-exact_by_step["1/10"]
    data = dict(scope=scope,cases=rows,census=len(rows),nominal=nominal,zero_counts=zero_counts,
                analytic_half_width_change_exact=str(width_change),
                analytic_half_width_change=float(width_change), residual_max="0")
    args.out.write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(dict(census=len(rows), residual_max="0", zero_counts=zero_counts,
                          analytic_half_width_change=float(width_change),
                          nominal_at_5_percent=[r for r in nominal if r["bracket"]==.05]),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
