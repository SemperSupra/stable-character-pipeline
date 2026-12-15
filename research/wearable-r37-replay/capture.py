"""Blender child. Record evaluated data, never decide whether a case passes."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design


def capture(case, screen):
    vertices, faces, pins = design.fixture(case)
    scene = screen.fresh(design.gravity(case, 1), case["frames"])
    scene.render.fps = case["fps"]
    obj = screen.mesh_object("Panel", vertices, faces)
    group = obj.vertex_groups.new(name="Pins")
    group.add(pins, 1.0, "REPLACE")
    mod = screen.cloth(obj, case["quality"], False, 0., False, case["frames"])
    p = mod.settings
    p.vertex_group_mass = group.name
    p.mass = 1/9
    p.air_damping = case["damping"]
    settings = dict(tension_stiffness=1.275, compression_stiffness=1.275,
                    shear_stiffness=.425, bending_stiffness=.0255)
    for key, base in sorted(settings.items()):
        setattr(p, key, base * (2 if case["parameter"] == key else 1))
    # Animate before evaluating. Reassigning gravity during a solve can reset its cache.
    if case["history"] == "ramp":
        for f in range(1, case["frames"] + 1):
            scene.gravity = design.gravity(case, f)
            scene.keyframe_insert(data_path="gravity", frame=f)
    rows = []
    actual = None
    for f in range(1, case["frames"] + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ev.to_mesh()
        try:
            polygons = [tuple(face.vertices) for face in mesh.polygons]
            if polygons != faces or len(mesh.vertices) != len(vertices):
                raise ValueError(f"evaluated topology at {f}")
            if actual is None:
                actual = polygons
            xyz = [tuple(ev.matrix_world @ v.co) for v in mesh.vertices]
        finally:
            ev.to_mesh_clear()
        rows.append([scene.frame_current, tuple(scene.gravity), xyz])
    pin_index = obj.vertex_groups[p.vertex_group_mass].index
    actual_pins = [v.index for v in obj.data.vertices if any(
        g.group == pin_index and g.weight == 1 for g in v.groups)]
    return dict(case=case, blender=list(bpy.app.version), faces=actual,
                fps=scene.render.fps, fps_base=scene.render.fps_base,
                mass=p.mass, damping=p.air_damping, quality=p.quality,
                settings={k: getattr(p, k) for k in settings}, pins=actual_pins,
                gravity_enabled=scene.use_gravity, frames=rows)


if __name__ == "__main__":
    root, lane, identity, output = sys.argv[sys.argv.index("--") + 1:]
    sys.path.insert(0, str(Path(root) / "native-blender-sew-plane-20261209"))
    import screen
    case, = [c for c in design.cases(lane) if c["id"] == identity]
    data = capture(case, screen)
    with open(output, "x") as stream:
        json.dump(data, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
