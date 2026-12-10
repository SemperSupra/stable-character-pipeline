#!/usr/bin/env python3
"""R20 bracket and solver-quality factorial on the byte-pinned native coupon."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

PATH = Path(__file__).resolve().parent
R19_HEAD = "b957b79c81eae3d7a00e633f43a7bc6a32eb7271"
R19_BLOB = "6e8d47e5a3a6a426dd6e3b571fe1a381492225b8"
RAW_SHA = "781a1226fe839c4b688f227d8fecf9cfee352c0fbc5ef84f7e0b2ab2f67da22c"
RESULT_SHA = "9309b798937138386f5580a303976c398684da1bc61c8081038f65fe65df49cf"
QUALITIES = (10, 20)
BRACKETS = (.10, .05)
WINDOWS = {"early": (181, 240), "late": (421, 480), "horizon": (181, 480)}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def checked(name, digest, blob=False):
    data = (PATH / name).read_bytes()
    actual = (hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
              if blob else hashlib.sha256(data).hexdigest())
    need(actual == digest, f"source integrity: {name} has {actual}")
    return data


def write(name, data):
    (PATH / name).write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


def patch_quality(source):
    edits = (("clamp_rows=2):", "clamp_rows=2, quality=10):"),
             ("source.c.cloth(obj, 10,", "source.c.cloth(obj, quality,"),
             ("cloth.quality == 10", "cloth.quality == quality"))
    for before, after in edits:
        need(source.count(before) == 1, f"unique native runner edit: {before}")
        source = source.replace(before, after)
    return source


def schedule(r18, quality, step, repeat):
    labels = ["baseline"] if step is None else ["membrane-", "membrane+", "bend-", "bend+"]
    if step is not None:
        r18.SETTINGS = {
            "baseline": (1., 1.), "membrane-": (1.-step, 1.), "membrane+": (1.+step, 1.),
            "bend-": (1., 1.-step), "bend+": (1., 1.+step),
        }
    loads = ("zero", "axial", "oblique") if step is None else ("axial", "oblique")
    cells = list(itertools.product(labels, loads))
    if step is None and repeat == 1:
        cells.append(("baseline", "mirror"))
    if repeat == 2:
        cells.reverse()
    cases = []
    for setting, load in cells:
        case = r18.run(setting, load, repeat, quality=quality)
        scene = r18.bpy.context.scene
        settings = r18.bpy.data.objects["NativeR18Coupon"].modifiers["NativeCloth"].settings
        clock = dict(fps=scene.render.fps, fps_base=scene.render.fps_base,
                     map_old=scene.render.frame_map_old, map_new=scene.render.frame_map_new,
                     cloth_time_scale=settings.time_scale, steps_per_frame=settings.quality)
        need(tuple(clock.values()) == (24, 1., 100, 100, 1., quality), "fixed native clock")
        need([row[0] for row in case["tail"]] == list(range(181, 481)), "frame census")
        cases.append(dict(case, clock=clock, bracket=step))
    return cases


def views(r18, r19, cases, step):
    r18.STEP = step
    r18.TAIL = 30
    answer = {key: r18.evaluate(r19.sliced(cases, low, high)) for key, (low, high) in WINDOWS.items()}
    duplicates = {}
    repeat_deviation = 0.
    for case in cases:
        key = case["setting"], case["load"]
        if key in duplicates:
            repeat_deviation = max(repeat_deviation, max(abs(x-y) for a,b in
                zip(case["tail"], duplicates[key]) for x,y in zip(a[1:],b[1:])))
        duplicates[key] = case["tail"]
    need(len(cases) == 23 and len(duplicates) == 12, "matrix census")
    return dict(windows=answer, repeat_max_delta=repeat_deviation,
                max_pin_m=max(c["max_pin_m"] for c in cases),
                max_rest_m=max(c["max_displacement_m"] for c in cases if c["load"] == "zero"))


def compare(r19, left, right):
    delta = r19.finite_difference_comparison(left, right)
    left_refs, right_refs = left["baseline_deltas"], right["baseline_deltas"]
    limits = [[el*lr + er*rr for el,er in zip(a,b)] for lr,rr,a,b in
              zip(left_refs, right_refs, left["entrywise_observed_envelope"],
                  right["entrywise_observed_envelope"])]
    beyond = [[abs(d) > bound for d,bound in zip(row, allowed)]
              for row,allowed in zip(delta["raw_delta"], limits)]
    base_delta, base_limit = [], []
    for field, load in enumerate(("axial", "oblique")):
        base_delta.append(right_refs[field]-left_refs[field])
        base_limit.append(sum(c["case_statistics"][f"baseline/{mode}"][field]["observed_envelope"]
                              for c in (left,right) for mode in ("zero",load)))
    return dict(delta, raw_entrywise_envelope=limits, raw_delta_beyond_entrywise_envelope=beyond,
                baseline_gauge_delta=base_delta, baseline_gauge_envelope=base_limit)


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PATH))
    checked("small_bracket.py", R19_BLOB, blob=True)
    import small_bracket as r19

    r18_source = checked("native_pair.py", r19.R18_BLOB, blob=True).decode()
    previous = json.loads(checked("r19_raw.json", RAW_SHA))
    previous_result = json.loads(checked("r19_result.json", RESULT_SHA))
    need(previous["step"] == .10 and previous["frames"] == 480
         and not previous_result["cross_horizon_envelope"]["discrimination"], "R19 frozen RED")
    patched = patch_quality(r18_source)
    import native_pair as r18
    exec(compile(patched, "native_pair.py (R20 quality argument)", "exec"), r18.__dict__)
    need(r18.bpy.app.build_hash.decode() == previous["build_hash"]
         and (r18.NX, r18.NZ, r18.K) == (7, 9, .085)
         and all(tuple(value) == r18.LOADS[key] for key, value in previous["loads"].items()),
         "frozen native inputs")
    baseline, perturbations = {}, {}
    run_steps = {10: (.05,), 20: BRACKETS}
    r18.FRAMES, r18.TAIL = 480, 150
    for quality in QUALITIES:
        baseline[quality] = []
        for step in run_steps[quality]:
            perturbations[(quality, step)] = []
        for repeat in (1, 2):
            steps = run_steps[quality] if repeat == 1 else tuple(reversed(run_steps[quality]))
            baseline[quality].extend(schedule(r18, quality, None, repeat))
            for step in steps:
                perturbations[(quality, step)].extend(schedule(r18, quality, step, repeat))
        print(f"Recorded steps/frame={quality} through frame 480", flush=True)

    def label(quality, step):
        return f"q{quality}/p{round(step*100):02}"
    patched_sha = hashlib.sha256(patched.encode()).hexdigest()
    new_count = sum(map(len, baseline.values())) + sum(map(len, perturbations.values()))
    need(new_count == 62, "native treatment census")
    write("raw.json", dict(baseline=baseline,
                           perturbations={label(*key): value for key,value in perturbations.items()},
                           native_cases=new_count, frames_per_case=480, windows=WINDOWS,
                           blender=r18.bpy.app.version_string, build_hash=previous["build_hash"],
                           coupon_parent=r18.PARENT, coupon_blobs=r18.BLOBS,
                           r19_head=R19_HEAD, r19_blob=R19_BLOB, r18_blob=r19.R18_BLOB,
                           r19_raw_sha256=RAW_SHA, r19_result_sha256=RESULT_SHA,
                           patched_r18_sha256=patched_sha))
    old_baseline = {(c["load"],c["repeat"]): c["tail"]
                    for c in previous["cases"] if c["setting"] == "baseline"}
    baseline_exact = all(c["tail"] == old_baseline[c["load"],c["repeat"]] for c in baseline[10])
    need(baseline_exact, "R19 quality-10 baseline waveform mismatch")

    data = {label(10, .10): views(r18, r19, previous["cases"], .10)}
    for (quality, step), treated in perturbations.items():
        data[label(quality,step)] = views(r18, r19, baseline[quality] + treated, step)
    prior = data[label(10, .10)]["windows"]
    need(prior["late"] == previous_result["late"]
         and prior["horizon"] == previous_result["cross_horizon_envelope"], "exact R19 replay")
    tests = {
        "bracket_at_10": ((10, .10), (10, .05)),
        "bracket_at_20": ((20, .10), (20, .05)),
        "quality_at_10_percent": ((10, .10), (20, .10)),
        "quality_at_5_percent": ((10, .05), (20, .05)),
    }
    comparisons = {key: compare(r19, *(data[label(*pair)]["windows"]["late"] for pair in contrast))
                   for key,contrast in tests.items()}
    checks = dict(quality_10_baseline_exact=baseline_exact,
                  all_late_resolve=all(cell["windows"]["late"]["discrimination"] for cell in data.values()),
                  all_contrasts_within_frobenius_envelope=all(
                      row["within_combined_observed_envelope"] for row in comparisons.values()),
                  all_entrywise_contrasts_within_envelope=not any(
                      any(row) for c in comparisons.values() for row in c["raw_delta_beyond_entrywise_envelope"]))
    write("result.json", dict(cells=data, comparisons=comparisons, checks=checks))
    print(json.dumps(dict(checks=checks, comparisons=comparisons,
                          windows={key: {w: {name: val for name,val in a.items() if name != "case_statistics"}
                                         for w,a in cell["windows"].items()} for key,cell in data.items()}),
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
