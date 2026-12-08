"""Native in-memory factorial screen of the original fictional R03 proxy.

No altered blend is saved; no selected treatment or seal/physical acceptance.
The sampled cap metric is an unsigned diagnostic, not continuous clearance.
"""
import argparse
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from observe_surface import evaluated, nearest, require, tree
from verify_surface import assess, read

LEVELS = ((-.04, 0., .04), (-.025, 0., .025), (-.04, 0., .04))
FACTORS = ("prop_z_m", "prop_y_m", "jaw_x_rad")
ZERO = (0., 0., 0.)


def measure(straw, lips):
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    local, world, faces = evaluated(straw, dep)
    z = max(v.z for v in local)
    cap = [w for v, w in zip(local, world) if abs(v.z-z) <= 1e-6]
    require(len(cap) == 12, "CAP_TOPOLOGY")
    center = sum(cap, Vector((0, 0, 0))) / len(cap)
    st = tree(world, faces)
    result = {}
    for name, obj in lips.items():
        _, verts, faces = evaluated(obj, dep)
        surf = tree(verts, faces)
        d = [nearest(surf, p) for p in cap + [center]]
        result[name] = {"min_m": min(d), "max_m": max(d),
                        "overlap_candidates": len(st.overlap(surf))}
    return center, result


def same(a, b):
    return all(abs(a[name][key]-b[name][key]) <= 1e-6
               for name in ("upper", "lower") for key in ("min_m", "max_m")) and all(
        a[name]["overlap_candidates"] == b[name]["overlap_candidates"]
        for name in ("upper", "lower"))


def run(blend, fixture, witness):
    raw = blend.read_bytes()
    source = fixture.read_bytes()
    packet = read(witness.read_bytes())
    summary = assess(packet, source, raw)
    start, end = summary["lip_phase_start_sample"], summary["lip_phase_end_exclusive_sample"]
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    scene = bpy.context.scene
    require(scene.render.fps == 24 and scene.render.fps_base == 1
            and scene.frame_start == 1 and scene.frame_end == 48, "SCENE_CLOCK")
    straw = bpy.data.objects["R03_Straw"]
    prop = bpy.data.objects["R03_CupAssembly"]
    jaw = bpy.data.objects["R03_FaceRig"].pose.bones["jaw"]
    lips = {n: bpy.data.objects[o] for n, o in
            (("upper", "R03_UpperLip"), ("lower", "R03_LowerLip"))}
    design = list(itertools.product(*LEVELS))
    require(len(design) == len(set(design)) == 27 and ZERO in design, "DESIGN_COVERAGE")
    records = []
    jaw_changed = False
    for sample in range(start, end, 2000):
        scene.frame_set(sample//2000+1)
        pos, rot = prop.location.copy(), jaw.rotation_euler.copy()
        center0, baseline = measure(straw, lips)
        expected = {}
        for name, value in packet["observations"][sample//2000]["lip_observations"].items():
            expected[name] = {"min_m": value["sampled_cap_min_distance_m"],
                              "max_m": value["sampled_cap_max_distance_m"],
                              "overlap_candidates": value["triangle_overlap_candidate_count"]}
        require(same(baseline, expected), "BASELINE_WITNESS_DISAGREEMENT")
        try:
            for dz, dy, da in design:
                prop.location = pos + Vector((0, dy, dz))
                jaw.rotation_euler = rot
                jaw.rotation_euler.x = rot.x + da
                center, metrics = measure(straw, lips)
                require((center-center0-Vector((0, dy, dz))).length <= 1e-6,
                        "PROP_TRANSLATION_ORACLE")
                if (dz, dy, da) == ZERO:
                    require(same(metrics, baseline), "ZERO_TREATMENT_DRIFT")
                if dz == dy == 0 and da != 0:
                    require(abs(metrics["upper"]["min_m"]-baseline["upper"]["min_m"]) <= 1e-6,
                            "JAW_UPPER_NEGATIVE_CONTROL")
                    jaw_changed |= abs(metrics["lower"]["min_m"]-baseline["lower"]["min_m"]) > 1e-6
                records.append({"sample": sample, "factors": [dz, dy, da],
                                "lips": metrics})
        finally:
            prop.location = pos
            jaw.rotation_euler = rot
            _, restored = measure(straw, lips)
            require(same(restored, baseline), "RESTORATION_DRIFT")
    require(jaw_changed, "JAW_NO_OBSERVED_RESPONSE")
    require(len(records) == 27*summary["lip_phase_frames"], "RECORD_COVERAGE")
    require(hashlib.sha256(blend.read_bytes()).digest() == hashlib.sha256(raw).digest(),
            "INPUT_BLEND_MUTATED")
    report = []
    for factors in design:
        rows = [r for r in records if r["factors"] == list(factors)]
        report.append({"factors": list(factors),
                       "worst_sampled_min_m": {
                           name: max(r["lips"][name]["min_m"] for r in rows)
                           for name in lips},
                       "overlap_candidate_frames": {
                           name: sum(r["lips"][name]["overlap_candidates"] > 0 for r in rows)
                           for name in lips}})
    return {"schema": "scp.r03.bilateral_factor_screen.v0",
            "source_fixture_sha256": hashlib.sha256(source).hexdigest(),
            "blend_sha256": hashlib.sha256(raw).hexdigest(),
            "witness_sha256": hashlib.sha256(witness.read_bytes()).hexdigest(),
            "factors": FACTORS, "levels": LEVELS, "records": records,
            "summary": report, "treatment_selected": False,
            "physical_contact": "UNKNOWN", "physical_or_activity_acceptance": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("blend", "fixture", "witness", "out"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    report = run(args.blend, args.fixture, args.witness)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print("R03_BILATERAL_FACTOR_SCREEN", len(report["summary"]), len(report["records"]),
          "CONTACT_UNKNOWN")
    print(json.dumps(report["summary"], allow_nan=False))


if __name__ == "__main__":
    main()
