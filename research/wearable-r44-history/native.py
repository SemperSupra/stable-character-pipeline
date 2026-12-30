"""R40 Blender capture. Bind evaluated coordinates, triangulation and native settings."""
import json
import math
from pathlib import Path
import struct
import sys
import bpy

root, lane, identity, dest = sys.argv[sys.argv.index("--")+1:]
sys.path[:0] = [str(Path(__file__).resolve().parent.parent/'wearable-r40-isolation'), str(Path(root)/"native-blender-sew-plane-20261209")]
import factors
import grid
from grid import design, experiment, require
import screen

case, = [c for c in factors.plan(lane) if c["id"] == identity]
import os
plan = os.environ["HISTORY"]
require(plan in ("68","68r","88","08","66","86"),"plan")
a,b = map(int,plan[:2])
frames = 72 if a else 36
case.update(plan=plan, pid=os.getpid(), rim="corrected" if case["quality"]==12 and case["forces"]=="111" else "direct")
require(bpy.app.version == (5,2,5) and bpy.app.build_hash == b"5f2fd03c4701","build")
scene = screen.fresh(factors.gravity(case), frames)
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.
rest, faces = design.support(factors.surface(case, 1))
peak, _ = design.support(factors.surface(case, 55))
body = screen.mesh_object("Pulsing surface", rest, faces)
body.shape_key_add(name="Basis")
key = body.shape_key_add(name="Pulse")
for i, p in enumerate(peak):
    key.data[i].co = p
for f in range(1,frames+1):
    key.value = ((a if a and f <= 36 else b)/8) * math.sin(math.pi*((f-1)%36)/36)**2
    key.keyframe_insert(data_path="value", frame=f)
    body.rotation_euler.z = factors.rotation(case, f)
    body.keyframe_insert(data_path="rotation_euler", frame=f)
body.modifiers.new("Surface", "COLLISION")
body.collision.thickness_outer = .0015
body.select_set(False)
scene.frame_set(1)
v, q, pins = factors.mesh(case)
cloth = screen.mesh_object("Sleeve",v,q)
if case.get("rim") in ("direct","corrected"):
    # Blender transforms pin targets through the cloth object frame. Evaluate
    # world coordinates after the solve and verify them against support rotation.
    for f, angle in enumerate(factors.commands(case),1):
        cloth.rotation_euler.z = angle
        cloth.keyframe_insert(data_path="rotation_euler", frame=f)
    scene.frame_set(1)
group = cloth.vertex_groups.new(name="Upper rim")
group.add(pins,1.,"REPLACE")
mod = screen.cloth(cloth,case["quality"],False,0.,case.get("collision",True),frames)
p, collision = mod.settings, mod.collision_settings
p.mass = factors.mass(case)
p.vertex_group_mass = group.name
collision.distance_min = .0015
collision.collision_quality = case.get("contact_iterations",5)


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


info = p.bl_rna.properties["mass"]
header = dict(schema="sleeve/2",case=case,blender=list(bpy.app.version),
    build=bpy.app.build_hash.decode(),fps=scene.render.fps/scene.render.fps_base,
    units_m=scene.unit_settings.scale_length,gravity=tuple(scene.gravity),use_gravity=scene.use_gravity,
    support_faces=faces, faces=q, mass_property=[info.name, info.description, info.hard_min, info.hard_max],
    pins=[w.index for w in cloth.data.vertices if any(
        g.group == group.index and g.weight == 1 for g in w.groups)],
    settings={k:getattr(p,k) for k in ("mass","quality","vertex_group_mass",
    "time_scale","tension_stiffness","compression_stiffness","shear_stiffness","bending_stiffness")},
    collision=collision.use_collision, distance_m=collision.distance_min,
    collision_quality=collision.collision_quality, thickness_m=body.collision.thickness_outer,
    collider=any(m.type=="COLLISION" and m.show_viewport for m in body.modifiers))


def pack(points):
    values=[x for point in points for x in point]
    data=struct.pack("<%df"%len(values), *values)
    require(tuple(values)==struct.unpack("<%df"%len(values),data),"lossy position")
    return data


with Path(dest).open("xb") as stream:
    stream.write((json.dumps(header,sort_keys=True,allow_nan=False)+"\n").encode())
    for f in range(1,frames+1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        skin=snapshot(body,graph,faces)
        xyz,tri=snapshot(cloth,graph,q,True)
        require(len(tri)==2*len(q),"triangle count")
        mask=bytearray()
        for j,(a,b,c,d) in enumerate(q):
            pair=tuple(tri[2*j:2*j+2])
            mask.append((((a,b,c),(a,c,d)),((a,b,d),(b,c,d))).index(pair))
        stream.write(struct.pack("<I",scene.frame_current))
        stream.write(pack(skin))
        stream.write(pack(xyz))
        stream.write(mask)
