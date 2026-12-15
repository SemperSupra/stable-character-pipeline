"""Blender-only capture. Every sleeve gets an independent process."""
import json
import math
from pathlib import Path
import sys
import bpy

root, shape, identity, dest = sys.argv[sys.argv.index("--")+1:]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(root)/"native-blender-sew-plane-20261209")]
import design
from robust import experiment
import pattern
import screen

plan = experiment.plan(identity.startswith("fit-"), identity.startswith("match-"))
case, = [c for c in plan(shape) if c["id"] == identity]
scene = screen.fresh((0., 0., -9.81), 72)
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.
rest, faces = design.support(experiment.surface(case, 1))
peak, _ = design.support(experiment.surface(case, 55))
body = screen.mesh_object("Pulsing surface", rest, faces)
body.shape_key_add(name="Basis")
key = body.shape_key_add(name="Pulse")
for i, p in enumerate(peak):
    key.data[i].co = p
for f in range(1,73):
    key.value = (.75 if f <= 36 else 1.) * math.sin(math.pi*((f-1)%36)/36)**2
    key.keyframe_insert(data_path="value", frame=f)
    body.rotation_euler.z = design.rotation(case, f)
    body.keyframe_insert(data_path="rotation_euler", frame=f)
body.modifiers.new("Surface", "COLLISION")
body.collision.thickness_outer = .0015
body.select_set(False)
scene.frame_set(1)
v, q, pins = experiment.shell(case)
cloth = screen.mesh_object("Sleeve",v,q)
if case.get("rim") in ("follow","corrected"):
    # Blender transforms pin targets through the cloth object frame. Evaluate
    # world coordinates after the solve and verify them against support rotation.
    for f, angle in enumerate(experiment.commands(case),1):
        cloth.rotation_euler.z = angle
        cloth.keyframe_insert(data_path="rotation_euler", frame=f)
    scene.frame_set(1)
group = cloth.vertex_groups.new(name="Upper rim")
group.add(pins,1.,"REPLACE")
mod = screen.cloth(cloth,12,False,0.,case["variant"] != "off",72)
p, collision = mod.settings, mod.collision_settings
p.mass = .01
p.vertex_group_mass = group.name
collision.distance_min = .0015
collision.collision_quality = 5


def snapshot(obj, graph, source, triangles=False):
    ev = obj.evaluated_get(graph)
    mesh = ev.to_mesh()
    try:
        if [tuple(face.vertices) for face in mesh.polygons] != source:
            raise ValueError("evaluated topology changed")
        points = [tuple(ev.matrix_world @ w.co) for w in mesh.vertices]
        if triangles:
            mesh.calc_loop_triangles()
            return points, [tuple(t.vertices) for t in mesh.loop_triangles]
        return points
    finally:
        ev.to_mesh_clear()


data = dict(schema="sleeve/1", case=case, blender=list(bpy.app.version),
            fps=scene.render.fps/scene.render.fps_base, units_m=scene.unit_settings.scale_length,
            gravity=tuple(scene.gravity), support_faces=faces, faces=q, frames=[],
            pins=[w.index for w in cloth.data.vertices if any(
                g.group == group.index and g.weight == 1 for g in w.groups)])
for f in range(1,73):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    skin = snapshot(body,graph,faces)
    xyz,tri = snapshot(cloth,graph,q,True)
    row = dict(frame=scene.frame_current, skin=skin, xyz=xyz, triangles=tri)
    data["frames"].append(row)
data.update(settings={k:getattr(p,k) for k in ("mass","quality","vertex_group_mass",
    "tension_stiffness","compression_stiffness","shear_stiffness","bending_stiffness")},
    collision=collision.use_collision, distance_m=collision.distance_min,
    collision_quality=collision.collision_quality, thickness_m=body.collision.thickness_outer,
    collider=any(m.type=="COLLISION" and m.show_viewport for m in body.modifiers))
with Path(dest).open("x") as stream:
    json.dump(data,stream,sort_keys=True,allow_nan=False,separators=(",",":"))
