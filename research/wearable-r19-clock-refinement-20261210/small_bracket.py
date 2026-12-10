#!/usr/bin/env python3
"""R19 native sensitivity follow-on using the byte-pinned R18 coupon runner."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

PATH = Path(__file__).resolve().parent
R18_COMMIT = "64d4c488985f4b22ad17a3e6eeaccf5466aeb54c"
R18_BLOB = "0d5c880ae5a19892d25c02dbda06793c87762c9d"
R18_RECEIPT_SHA = "ad35a057637d67a899de44b0dcd187604a901c92043d55ad1579ac9b1beff182"
STEP = .10
WINDOW, EARLY, LATE = 30, 240, 480


def save(name, value):
    (PATH / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def sliced(cases, low, high):
    return [dict(case, tail=[v for v in case["tail"] if low <= v[0] <= high]) for case in cases]


def norm(array):
    return math.hypot(*itertools.chain.from_iterable(array))


def finite_difference_comparison(old, new):
    # Express both likelihood-free evidence envelopes in the historical row units.
    refs = old["baseline_deltas"]
    delta = [[(b - a) / ref for a, b in zip(left, right)] for ref, left, right in
             zip(refs, old["raw_jacobian"], new["raw_jacobian"])]
    bound = [[a + b*new_ref/old_ref for a, b in zip(left, right)]
             for old_ref, new_ref, left, right in zip(refs, new["baseline_deltas"],
                 old["entrywise_observed_envelope"], new["entrywise_observed_envelope"])]
    return dict(raw_delta=[[b - a for a, b in zip(left, right)] for left, right in
                           zip(old["raw_jacobian"], new["raw_jacobian"])],
                delta_in_earlier_row_units=delta, delta_frobenius=norm(delta),
                combined_observed_envelope=norm(bound),
                within_combined_observed_envelope=norm(delta) <= norm(bound))


def main():
    source = (PATH / "native_pair.py").read_bytes()
    blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
    if blob != R18_BLOB:
        raise RuntimeError(f"R18 source mismatch: {blob}")
    historical = (PATH / "r18_receipt.json").read_bytes()
    if hashlib.sha256(historical).hexdigest() != R18_RECEIPT_SHA:
        raise RuntimeError("R18 receipt mismatch")
    prior = json.loads(historical)

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PATH))
    import native_pair as r18

    r18.need(r18.bpy.app.version_string == prior["blender"] and
             r18.bpy.app.build_hash.decode() == prior["build_hash"], "native build mismatch")
    r18.need((r18.NX, r18.NZ, r18.K, r18.STEP, r18.FRAMES, r18.TAIL)
             == (7, 9, .085, .2, EARLY, WINDOW), "R18 fixture constants")
    r18.FRAMES = LATE
    # The unmodified runner saves the final 2*TAIL frames. Retain the full
    # 181..480 interval once, then evaluate the predeclared windows below.
    r18.TAIL = (LATE - EARLY + 2*WINDOW) // 2
    r18.STEP = STEP
    for setting, axis, sign in (("membrane-", 0, -1), ("membrane+", 0, 1),
                                ("bend-", 1, -1), ("bend+", 1, 1)):
        setting_values = [1., 1.]
        setting_values[axis] = 1. + sign*STEP
        r18.SETTINGS[setting] = tuple(setting_values)

    cases = []
    for repeat in (1, 2):
        schedule = [("baseline", "zero"), *itertools.product(r18.SETTINGS, ("axial", "oblique"))]
        if repeat == 2:
            schedule.reverse()
        for setting, load in schedule:
            cases.append(r18.run(setting, load, repeat))
    cases.append(r18.run("baseline", "mirror", 1))
    first = EARLY - 2*WINDOW + 1
    r18.need(len(cases) == 23 and all([x[0] for x in c["tail"]] == list(range(first, LATE+1))
                                    for c in cases), "treatment/frame census")
    save("raw.json", dict(cases=cases, frames=LATE, retained_frames=[first, LATE],
                         step=STEP, loads=r18.LOADS, pinned_r18=R18_COMMIT,
                         pinned_r18_blob=R18_BLOB, comparison_receipt_sha256=R18_RECEIPT_SHA,
                         coupon_parent=r18.PARENT, coupon_blobs=r18.BLOBS,
                         blender=prior["blender"], build_hash=prior["build_hash"]))

    early_cases = sliced(cases, first, EARLY)
    earlier_baseline = {(c["load"], c["repeat"]): c["tail"]
                        for c in prior["cases"] if c["setting"] == "baseline"}
    within_case_repeat = 0.
    paired = {}
    for c in cases:
        key = c["setting"], c["load"]
        if key in paired:
            within_case_repeat = max(within_case_repeat,
                max(abs(a - b) for x, y in zip(paired[key], c["tail"]) for a, b in zip(x[1:], y[1:])))
        paired[key] = c["tail"]
    baseline_prefix = max(abs(a - b) for c in early_cases if c["setting"] == "baseline"
                          for x, y in zip(c["tail"], earlier_baseline[c["load"], c["repeat"]])
                          for a, b in zip(x[1:], y[1:]))
    r18.TAIL = WINDOW
    early = r18.evaluate(early_cases)
    late = r18.evaluate(sliced(cases, LATE - 2*WINDOW + 1, LATE))
    horizon = r18.evaluate(cases)
    comparisons = dict(matched_window_step_change=finite_difference_comparison(prior["result"], early),
                       matched_step_window_change=finite_difference_comparison(early, late))
    result = dict(early_frames=[first, EARLY], late_frames=[LATE - 2*WINDOW + 1, LATE],
                  early=early, late=late, cross_horizon_envelope=horizon,
                  comparisons=comparisons, repeat_max_delta=within_case_repeat,
                  historical_baseline_prefix_max_delta=baseline_prefix,
                  max_pin_m=max(c["max_pin_m"] for c in cases),
                  max_zero_displacement_m=max(c["max_displacement_m"] for c in cases if c["load"] == "zero"))
    save("result.json", result)
    print(json.dumps({key: {k: v for k, v in value.items() if k != "case_statistics"}
                      if isinstance(value, dict) else value for key, value in result.items()},
                     indent=2, sort_keys=True))
    r18.need(baseline_prefix == 0., "extending the simulation changed the historical baseline prefix")
    r18.need(late["discrimination"], "late local stiffness rank unresolved at observed dispersion")


if __name__ == "__main__":
    main()
