#!/usr/bin/env python3
"""R22 fixed-cadence third-resolution coupon and componentwise diagnostics."""
import hashlib
import json
import math
from pathlib import Path
import sys

PATH = Path(__file__).resolve().parent
HEAD = "0318a794e52ca29b9ac223bf822ddf95df6f0062"
DRIVER_BLOB = "7c40dc5f088ace1f7616f568ae6225198c0ae95e"
RAW_SHA = "9506395c50ce689db3c461157e094b4cb8327ebb0fb08340a4b27d3ad83520cf"
RESULT_SHA = "7004e4490c01f5764ea5a3670e6f078c68f210b3e12a1ffb9e067f2cdbda2ebd"
QUALITIES = (10, 20, 40)
STEP = .05


def sequence(values, envelopes):
    previous, latest = (b-a for a,b in zip(values, values[1:]))
    err_prev, err_latest = (a+b for a,b in zip(envelopes, envelopes[1:]))
    report = dict(values=values, empirical_envelopes=envelopes,
                  signed_deltas=[previous,latest], delta_envelopes=[err_prev,err_latest])
    if not any(values) and not any(envelopes):
        return dict(report, status="zero_at_sampled_resolutions")
    if abs(previous) <= err_prev or abs(latest) <= err_latest:
        return dict(report, status="differences_unresolved_by_observed_envelopes")
    if (previous > 0) != (latest > 0):
        return dict(report, status="nonmonotone")
    ratio_min = (abs(previous)-err_prev)/(abs(latest)+err_latest)
    ratio_max = (abs(previous)+err_prev)/(abs(latest)-err_latest)
    if ratio_min <= 1:
        return dict(report, ratio_interval=[ratio_min,ratio_max], status="contraction_unresolved")
    ratio = abs(previous/latest)
    return dict(report, status="conditional_contraction",
                ratio_interval=[ratio_min,ratio_max], apparent_order=math.log2(ratio),
                apparent_order_interval=[math.log2(ratio_min),math.log2(ratio_max)],
                conditional_quality40_error=abs(latest)/(ratio-1),
                conditional_quality40_error_interval=[
                    (abs(latest)-err_latest)/(ratio_max-1), (abs(latest)+err_latest)/(ratio_min-1)],
                conditional_limit=values[-1]+latest/(ratio-1))


def components(cells):
    names = (("axial_edge_strain_per_membrane_multiplier", "axial_edge_strain_per_bend_multiplier"),
             ("oblique_angle_per_membrane_multiplier", "oblique_angle_per_bend_multiplier"))
    nominal = (("axial", "axial_edge_strain"), ("oblique", "oblique_angle_rad"))
    report = {}
    for i, (load, key) in enumerate(nominal):
        report[f"baseline_{key}"] = sequence(
            [cell["baseline_deltas"][i] for cell in cells],
            [sum(cell["case_statistics"][f"baseline/{mode}"][i]["observed_envelope"]
                 for mode in ("zero",load)) for cell in cells])
        for j, name in enumerate(names[i]):
            report[name] = sequence(
                [cell["raw_jacobian"][i][j] for cell in cells],
                [cell["entrywise_observed_envelope"][i][j] * cell["baseline_deltas"][i]
                 for cell in cells])
    return report


def main():
    source = (PATH / "quality_factorial.py").read_bytes()
    blob = hashlib.sha1(f"blob {len(source)}\0".encode()+source).hexdigest()
    if blob != DRIVER_BLOB:
        raise RuntimeError(f"R20 source mismatch: {blob}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PATH))
    import quality_factorial as r20

    # Manufactured controls are evaluated before native results are available.
    contraction = sequence([1.,.5,.25], [0.,0.,0.])
    r20.need(contraction["apparent_order"] == 1. and
             contraction["conditional_quality40_error"] == .25, "first-order diagnostic")
    r20.need(sequence([1.,.5,.75], [0.,0.,0.])["status"] == "nonmonotone",
             "sign-change negative control")
    r20.need(sequence([1.,.5,.25], [.2,.2,.2])["status"] ==
             "differences_unresolved_by_observed_envelopes", "uncertainty negative control")

    raw = json.loads(r20.checked("r20_raw.json", RAW_SHA))
    prior = json.loads(r20.checked("r20_result.json", RESULT_SHA))
    r20.checked("small_bracket.py", r20.R19_BLOB, blob=True)
    import small_bracket as r19

    patched = r20.patch_quality(r20.checked("native_pair.py", r19.R18_BLOB, blob=True).decode())
    r20.need(hashlib.sha256(patched.encode()).hexdigest() == raw["patched_r18_sha256"],
             "R20 native driver transformation mismatch")
    import native_pair as r18
    exec(compile(patched, "native_pair.py (R20 quality argument)", "exec"), r18.__dict__)
    r20.need(r18.bpy.app.build_hash.decode() == raw["build_hash"]
             and (r18.NX,r18.NZ,r18.K) == (7,9,.085), "frozen native inputs")
    r20.need(not prior["checks"]["all_entrywise_contrasts_within_envelope"]
             and not prior["checks"]["all_contrasts_within_frobenius_envelope"],
             "R20 convergence RED")
    for quality in QUALITIES[:2]:
        key = f"q{quality}/p05"
        reconstructed = r20.views(r18, r19, raw["baseline"][str(quality)]+raw["perturbations"][key], STEP)
        r20.need(reconstructed == prior["cells"][key] and
                 all(not reconstructed["windows"][w]["discrimination"] for w in ("early","horizon")),
                 "exact R20 retained-window replay")

    r18.FRAMES, r18.TAIL = 480, 150
    cases = []
    for repeat in (1,2):
        cases.extend(r20.schedule(r18, 40, None, repeat))
        cases.extend(r20.schedule(r18, 40, STEP, repeat))
    r20.need(len(cases) == 23 and {c["native"]["mass"] for c in cases} ==
             {c["native"]["mass"] for quality in ("10","20") for c in raw["baseline"][quality]},
             "same native mass and case census")
    r20.write("raw.json", dict(cases=cases, qualities=QUALITIES, bracket=STEP, fixed_k=r18.K,
                              loads=r18.LOADS, frames=480, windows=r20.WINDOWS,
                              blender=r18.bpy.app.version_string, build_hash=raw["build_hash"],
                              r20_head=HEAD, r20_blob=DRIVER_BLOB, r20_raw_sha256=RAW_SHA,
                              r20_result_sha256=RESULT_SHA, native_driver_sha256=raw["patched_r18_sha256"]))
    q40 = r20.views(r18, r19, cases, STEP)
    cells = {str(q):prior["cells"][f"q{q}/p05"] for q in QUALITIES[:2]}
    cells["40"] = q40
    result = dict(cells=cells, diagnostics={window: components(
                  [cells[str(q)]["windows"][window] for q in QUALITIES]) for window in r20.WINDOWS},
                  assumption="conditional single leading power in nominal step size with other errors fixed")
    r20.write("result.json", result)
    print(json.dumps(dict(quality_40={window: {
                              key:value for key,value in row.items() if key != "case_statistics"}
                              for window,row in q40["windows"].items()},
                          late_diagnostics=result["diagnostics"]["late"]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
