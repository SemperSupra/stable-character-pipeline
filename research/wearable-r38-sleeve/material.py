"""R38. Replay directional loop loads with independent textile recovery evidence.

Numeric subsets under CC BY 4.0, transcribed into SI load and fractional strain.
See MATERIAL.md for attribution, test protocol, design and limitations.
"""
import json
import math
from statistics import fmean

# Mohd Idris et al. (2024), DOI 10.3993/jfbim03141, control samples, Table 5.
# (10% force, 20% force) in N. The interpolation cannot inspect the 15% rows.
ENDPOINTS = {
    ("S1", "wale"): (2.60, 4.53),
    ("S1", "course"): (2.31, 3.43),
    ("R1", "wale"): (5.11, 10.60),
    ("R1", "course"): (1.02, 1.89),
}
WITHHELD = {("S1", "wale"): 3.66, ("S1", "course"): 3.35,
            ("R1", "wale"): 7.81, ("R1", "course"): 1.49}
AXES = ("wale", "course")


def loop_load_n(fabric, axis, strain):
    """Estimate the study's loop load within the tabulated range only."""
    if type(fabric) is not str or type(axis) is not str or (fabric, axis) not in ENDPOINTS:
        raise ValueError("unbound construction or direction")
    if type(strain) not in (int, float) or not .1 <= strain <= .2:
        raise ValueError("expected fractional strain in [0.10, 0.20]")
    lo, hi = ENDPOINTS[fabric, axis]
    return lo + (hi-lo)*((strain-.1)/.1)


def benchmark():
    rows = []
    for (fabric, axis), observed in WITHHELD.items():
        predicted = loop_load_n(fabric, axis, .15)
        pooled = fmean(loop_load_n(fabric, a, .15) for a in AXES)
        rows.append(dict(fabric=fabric, axis=axis, observed_n=observed,
                         directional_n=round(predicted, 6), pooled_n=round(pooled, 6),
                         directional_error_n=round(abs(predicted-observed), 6),
                         pooled_error_n=round(abs(pooled-observed), 6),
                         directional_relative_error=round(abs(predicted/observed-1), 8)))
    errors = {mode: round(math.fsum(r[mode+"_error_n"] for r in rows)/len(rows), 6)
              for mode in ("directional", "pooled")}
    # Jovanović et al. (2022), DOI 10.3390/ma15196512, Tables 6 and 7.
    # This independent plated weft knit is not pooled with S1 or R1.
    recovery = dict(doi="10.3390/ma15196512", sample="WE14", cycle=5,
                    unrecovered_elongation_fraction=dict(wale=.138, course=.055))
    return dict(doi="10.3993/jfbim03141", table=5, treatment="control",
                protocol=dict(specimen_width_mm=75, rate_mm_min=500, cycles=5,
                              repeats_per_level=5, response="maximum loop load, N"),
                calibration_strains=[.10, .20], held_out_strain=.15,
                split="retrospective interpolation of published central values",
                rows=rows, mean_absolute_error_n=errors,
                directional_wins=sum(r["directional_error_n"] < r["pooled_error_n"] for r in rows),
                independent_recovery=recovery,
                allowable_strain=None, blender_mapping=None, fatigue_life_cycles=None)


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True, allow_nan=False))
