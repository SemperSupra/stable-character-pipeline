"""Native free-fall control for Blender cloth clock settings."""
import json
import math
from pathlib import Path
import statistics
import sys

import bpy


def check(value, message):
    if not value:
        raise RuntimeError(message)


def measure(fps, scale, quality, gravity):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    factor, remainder = divmod(fps, 24)
    check(factor > 0 and not remainder, "nonintegral factor")
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.use_gravity = True
    scene.gravity = (0, 0, gravity)
    scene.frame_start, scene.frame_end = 1, 1 + 12 * factor

    vertices = [(0.2 * col, 0.2 * row, 0) for row in range(4) for col in range(4)]
    corners = [4 * row + col for row in range(3) for col in range(3)]
    mesh = bpy.data.meshes.new("BallisticPatch")
    mesh.from_pydata(vertices, [], [(a, a + 1, a + 5, a + 4) for a in corners])
    mesh.update()
    patch = bpy.data.objects.new("BallisticPatch", mesh)
    scene.collection.objects.link(patch)

    cloth = patch.modifiers.new("FreeCloth", "CLOTH")
    cloth.settings.air_damping = 0.0
    cloth.settings.quality = quality
    cloth.settings.time_scale = scale
    cloth.settings.mass = 0.2
    cloth.collision_settings.use_collision = False
    cloth.collision_settings.use_self_collision = False
    cloth.point_cache.frame_start, cloth.point_cache.frame_end = scene.frame_start, scene.frame_end
    settings = dict(fps=scene.render.fps, fps_base=scene.render.fps_base,
                    gravity=tuple(scene.gravity), time_scale=cloth.settings.time_scale,
                    quality=cloth.settings.quality, baked=cloth.point_cache.is_baked)
    check(settings["fps"] == fps and settings["time_scale"] == scale
          and settings["quality"] == quality and not settings["baked"], "native setting drift")
    rows = []
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        check(scene.frame_current_final == frame and scene.frame_subframe == 0, "integer clock drift")
        evaluated = patch.evaluated_get(bpy.context.evaluated_depsgraph_get())
        native = evaluated.to_mesh()
        try:
            check(len(native.vertices) == 16, "native vertex census")
            points = [tuple(evaluated.matrix_world @ vertex.co) for vertex in native.vertices]
        finally:
            evaluated.to_mesh_clear()
        check(all(math.isfinite(v) for point in points for v in point), "nonfinite cloth state")
        tick, remainder = divmod(frame - 1, factor)
        if not remainder:
            z = statistics.mean(point[2] for point in points)
            solver_time = (frame - 1) * scale
            solver_dt = scale / quality
            solver_prediction = 0.0005 * gravity * solver_time * (solver_time + solver_dt)
            rows.append(dict(time=tick/24, z=z, source_solver_z=solver_prediction,
                             depth_spread=max(abs(p[2]-z) for p in points),
                             xy_drift=max(math.dist(p[:2], v[:2]) for p, v in zip(points, vertices)),
                             analytic_z=0.5 * gravity * (tick/24)**2))
    check(len(rows) == 13, "wrong shared clock denominator")
    return dict(settings=settings, native_frames=scene.frame_end, shared=rows)


def main(output):
    check(bpy.app.version_string.startswith("5.2.5"), "pinned native version")
    configs = {
        "base": (24, 1.0, 8, -9.81), "repeat": (24, 1.0, 8, -9.81),
        "zero_gravity": (24, 1.0, 8, 0.0), "matched_48": (48, 0.5, 4, -9.81),
        "matched_96": (96, 0.25, 2, -9.81), "finer_96": (96, 0.25, 8, -9.81),
        "fps_only_negative": (96, 1.0, 8, -9.81),
    }
    cases = {label: measure(*config) for label, config in configs.items()}
    reference = cases["base"]["shared"]
    z = reference[-1]["z"]
    check(z < -1e-3, "free fall not observed")
    deltas = {key: max(abs(x["z"] - y["z"]) for x, y in zip(reference, case["shared"], strict=True))
              for key, case in cases.items()}
    ratios = {key: case["shared"][-1]["z"]/z for key, case in cases.items()}
    prediction_error = max(abs(row["z"] - row["source_solver_z"])
                           for case in cases.values() for row in case["shared"])
    result = dict(blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
                  poses=sum(case["native_frames"] for case in cases.values()),
                  largest_source_solver_prediction_error_m=prediction_error,
                  base_final_m=z, reference_ballistic_final_m=reference[-1]["analytic_z"],
                  shared_max_delta_from_base_m=deltas, shared_final_ratio_to_base=ratios,
                  cases=cases)
    output.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + chr(10), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}, sort_keys=True))
    check(deltas["repeat"] < 1e-6 and abs(ratios["zero_gravity"]) < 1e-6, "repeat or zero-force changed")
    check(max(deltas["matched_48"], deltas["matched_96"]) < 0.02 * abs(z), "compensated clock mismatch")
    check(ratios["fps_only_negative"] > 4, "FPS-only mismatch was not exposed")
    check(prediction_error < 1e-4, "source-derived free-fall diagnostic failed")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    check(len(args) == 1, "usage: -- OUTPUT_JSON")
    main(Path(args[0]))
