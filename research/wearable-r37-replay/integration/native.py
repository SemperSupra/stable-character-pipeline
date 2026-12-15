"""Prescribed moving sphere, simulated triangulated cloth, independent visual variants."""
import json
import math
from pathlib import Path
import sys
import bpy

root, variant, dest = sys.argv[sys.argv.index("--")+1:]
sys.path.insert(0, str(Path(root)/"native-blender-sew-plane-20261209"))
import screen

if variant not in ("visible", "hidden", "sweep", "disabled"):
    raise ValueError("variant")


def material(obj, name, rgba):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    obj.data.materials.append(m)
    return m


def snapshot(obj, graph):
    ev = obj.evaluated_get(graph)
    mesh = ev.to_mesh()
    try:
        return ([tuple(ev.matrix_world @ v.co) for v in mesh.vertices],
                [tuple(p.vertices) for p in mesh.polygons],
                [(m.name, float(m.diffuse_color[3])) for m in mesh.materials],
                [p.material_index for p in mesh.polygons])
    finally:
        ev.to_mesh_clear()


scene = screen.fresh((0., 0., -9.81), 72)
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.1)
body = bpy.context.object
body.name = "Support"
mat = material(body, "guide", (.1, .6, .9, 1.))
body.modifiers.new("Moving support", "COLLISION")
body.collision.thickness_outer = .004
body.hide_render = variant == "hidden"
for f in range(1, 73):
    t = (f-1)/71
    body.location = (.012*math.sin(math.tau*t), 0., .01+.08*math.sin(math.pi*t)**2)
    body.keyframe_insert(data_path="location", frame=f)
    mat.diffuse_color[3] = 0 if variant == "hidden" else (t if variant == "sweep" else 1)
    mat.keyframe_insert(data_path="diffuse_color", frame=f)
body.select_set(False)
scene.frame_set(1)
v, faces = screen.grid(11, -.16, .16, -.16, .16, .16, 0)
panel = screen.mesh_object("Pinned panel", v, faces)
material(panel, "panel", (.15, .55, .4, 1.))
material(panel, "trim", (.8, .25, .1, .6))
for polygon in panel.data.polygons:
    polygon.material_index = int(polygon.index % 20 in (0, 1, 18, 19))
group = panel.vertex_groups.new(name="Corners")
group.add([0, 10, 110, 120], 1., "REPLACE")
mod = screen.cloth(panel, 12, False, 0., variant != "disabled", 72)
mod.settings.vertex_group_mass = group.name
mod.settings.mass = .025
mod.collision_settings.distance_min = .004
mod.collision_settings.collision_quality = 5
raw = dict(schema="spherical-drape/v1", variant=variant, blender=list(bpy.app.version),
           fps=scene.render.fps/scene.render.fps_base, units=scene.unit_settings.scale_length,
           gravity=tuple(scene.gravity), frames=[])
for f in range(1, 73):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    xyz, tri, mats, slots = snapshot(panel, graph)
    skin, source_faces, guide, _ = snapshot(body, graph)
    center = tuple(body.evaluated_get(graph).matrix_world.translation)
    if f == 1:
        raw.update(faces=tri, materials=mats, slots=slots,
                   support_faces=source_faces, support_initial_m=skin)
    if (tri != faces or source_faces != raw["support_faces"] or slots != raw["slots"]
            or mats != raw["materials"] or len(skin) != len(raw["support_initial_m"])):
        raise ValueError(f"topology or material change at {f}")
    # Reconstruct the rigid support only after checking every evaluated vertex.
    shift = [a-b for a,b in zip(center, raw["frames"][0]["center_m"])] if f > 1 else [0.]*3
    error = max(math.dist(x, [p+d for p,d in zip(y, shift)])
                for x,y in zip(skin, raw["support_initial_m"]))
    raw["frames"].append(dict(frame=scene.frame_current, center_m=center, xyz_m=xyz,
            support_residual_m=error, hidden=body.hide_render, guide=guide,
            collider=any(m.type == "COLLISION" and m.show_viewport for m in body.modifiers),
            collision=mod.collision_settings.use_collision, mass_setting=mod.settings.mass,
            pin_group=mod.settings.vertex_group_mass))
with Path(dest).open("x") as out:
    json.dump(raw, out, sort_keys=True, allow_nan=False, separators=(",", ":"))
