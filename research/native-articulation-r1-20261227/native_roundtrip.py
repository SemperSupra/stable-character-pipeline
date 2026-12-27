"""Original source-only bilateral articulated fixture; Blender 5.2.5 only."""
import json
import math
import sys
from pathlib import Path

import bpy

SIDES = {"left": (-0.65, 12.0, -32.0), "right": (0.65, -12.0, 32.0)}
LEVELS = ((0.2, 0.0), (0.8, 0.0), (1.0, 0.5), (1.2, 1.0), (1.8, 1.0))
RING = ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))
EPS = 5e-6


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def source_points(x):
    return [(x+dx, y, z) for y, _ in LEVELS for dx, z in RING]


def faces():
    result = [(0, 1, 2, 3)]
    for j in range(len(LEVELS)-1):
        for k in range(4):
            a, b = 4*j+k, 4*j+(k+1)%4
            result.append((a, a+4, b+4, b))
    return result + [tuple(range(19, 15, -1))]


def rotate_z(v, angle, pivot):
    # Independent analytical scalar oracle (no Blender matrices/evaluation).
    x, y, z = v
    px, py = pivot
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    return (px+c*(x-px)-s*(y-py), py+s*(x-px)+c*(y-py), z)


def expected(side, bent):
    x, upper, lower = SIDES[side]
    pts = source_points(x)
    if not bent:
        return pts
    out = []
    for i, p in enumerate(pts):
        w = LEVELS[i//4][1]
        a = rotate_z(p, upper, (x, 0))
        b = rotate_z(rotate_z(p, lower, (x, 1)), upper, (x, 0))
        out.append(tuple((1-w)*u+w*v for u,v in zip(a,b)))
    return out


def signed_volume(mesh):
    mesh.calc_loop_triangles()
    vol = 0.0
    for tri in mesh.loop_triangles:
        a,b,c = (tuple(mesh.vertices[i].co) for i in tri.vertices)
        vol += (a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2])
                + a[2]*(b[0]*c[1]-b[1]*c[0]))/6.0
    return vol


def bone_name(side, seg):
    return side + "_" + seg


def get_rig():
    return bpy.data.objects["native_fixture_rig"]


def get_mesh(side):
    return bpy.data.objects["native_fixture_"+side]


def pose(bent):
    for side, (_, upper, lower) in SIDES.items():
        for seg, angle in [("upper", upper), ("lower", lower)]:
            p = get_rig().pose.bones[bone_name(side,seg)]
            p.rotation_mode = "XYZ"
            p.rotation_euler = (0,0,math.radians(angle if bent else 0))
    bpy.context.view_layer.update()


def evaluated(side):
    obj = get_mesh(side)
    evaluated_obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated_obj.to_mesh()
    try:
        require(len(mesh.vertices)==20 and len(mesh.polygons)==18, "evaluated topology changed")
        return [tuple(evaluated_obj.matrix_world @ v.co) for v in mesh.vertices]
    finally:
        evaluated_obj.to_mesh_clear()


def delta(expected_points, observed_points):
    require(len(expected_points)==len(observed_points), "point count")
    return max(math.dist(a,b) for a,b in zip(expected_points,observed_points))


def measure(bent):
    errors = {}
    volumes = {}
    for side in SIDES:
        obj = get_mesh(side)
        require(len(obj.data.vertices)==20 and len(obj.data.polygons)==18, "source topology changed")
        require([tuple(p.vertices) for p in obj.data.polygons] == faces(), "source connectivity/winding changed")
        volumes[side] = signed_volume(obj.data)
        require(abs(volumes[side]-0.064) < EPS, "source signed volume changed")
        errors[side] = delta(expected(side,bent),evaluated(side))
        require(errors[side] < EPS, side+" evaluated landmark/skin oracle failed")
    return {"max_vertex_error_m": errors, "source_signed_volume_m3": volumes}


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = bpy.data.armatures.new("native_fixture_armature")
    rig = bpy.data.objects.new("native_fixture_rig",data)
    bpy.context.collection.objects.link(rig)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for side,(x,_,_) in SIDES.items():
        a=data.edit_bones.new(bone_name(side,"upper"))
        a.head=(x,0,0); a.tail=(x,1,0); a.roll=0
        b=data.edit_bones.new(bone_name(side,"lower"))
        b.head=(x,1,0); b.tail=(x,2,0); b.roll=0
        b.parent=a; b.use_connect=True
    bpy.ops.object.mode_set(mode="OBJECT")
    for side,(x,_,_) in SIDES.items():
        mesh=bpy.data.meshes.new("native_fixture_mesh_"+side)
        mesh.from_pydata(source_points(x), [], faces())
        mesh.update()
        obj=bpy.data.objects.new("native_fixture_"+side,mesh)
        bpy.context.collection.objects.link(obj)
        for seg in ("upper","lower"):
            obj.vertex_groups.new(name=bone_name(side,seg))
        for i in range(20):
            w=LEVELS[i//4][1]
            for seg,weight in (("upper",1-w),("lower",w)):
                if weight:
                    obj.vertex_groups[bone_name(side,seg)].add([i],weight,"REPLACE")
        mod=obj.modifiers.new("native_fixture_skin","ARMATURE")
        mod.object=rig
        mod.use_deform_preserve_volume=False
    bpy.context.view_layer.update()


def make(path):
    build()
    pose(False)
    rest = measure(False)
    # Native geometry negative: unilateral displacement on all left source vertices.
    obj=get_mesh("left")
    for v in obj.data.vertices: v.co.z+=0.002
    obj.data.update()
    bpy.context.view_layer.update()
    lift=delta(expected("left",False),evaluated("left"))
    require(lift>=0.00199, "2mm unilateral displacement not detected")
    for v in obj.data.vertices: v.co.z-=0.002
    obj.data.update()
    bpy.context.view_layer.update()
    require(delta(expected("left",False),evaluated("left"))<EPS,"negative restoration failed")
    # Native source winding negative, with actual Blender mesh not fixture-only count.
    bad=bpy.data.meshes.new("negative_reversed")
    bad.from_pydata(source_points(SIDES["left"][0]),[],[tuple(reversed(f)) for f in faces()])
    bad.update()
    rev=signed_volume(bad)
    require(rev < -0.06399, "reversed winding not detected")
    bpy.data.meshes.remove(bad)
    pose(True)
    articulated=measure(True)
    # Native skin weight negative: temporarily make the right upper segment use wrong bone label.
    wrong=obj.vertex_groups.new(name=bone_name("right","upper"))
    own=obj.vertex_groups[bone_name("left","upper")]
    own.remove([0]); wrong.add([0],1.0,"REPLACE")
    obj.data.update()
    bpy.context.view_layer.update()
    alias=delta(expected("left",True),evaluated("left"))
    require(alias>0.02,"swapped-side skin label not detected")
    obj.vertex_groups.remove(wrong)
    own= obj.vertex_groups[bone_name("left","upper")]
    own.add([0],1.0,"REPLACE")
    obj.data.update()
    bpy.context.view_layer.update()
    measure(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),check_existing=False)
    require(path.is_file() and path.stat().st_size>0,"native scene absent")
    print("SCP_NATIVE_EVIDENCE="+json.dumps({"phase":"create","runtime":bpy.app.version_string,
        "stationary":rest,"articulated":articulated,"negatives":{"lift_m":lift,"reversed_volume_m3":rev,"skin_alias_m":alias},"scene_bytes":path.stat().st_size},sort_keys=True))


def readback(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    bpy.context.view_layer.update()
    articulated=measure(True) # Must retain current pose from the saved scene.
    pose(False)
    stationary=measure(False)
    pose(True)
    restored=measure(True)
    print("SCP_NATIVE_EVIDENCE="+json.dumps({"phase":"fresh_readback","runtime":bpy.app.version_string,
        "stationary":stationary,"articulated":articulated,"restored":restored},sort_keys=True))


if __name__=="__main__":
    require(tuple(bpy.app.version)==(5,2,5),"unadmitted native version")
    phase,path=sys.argv[sys.argv.index("--")+1:]
    require(phase in ("make","readback"),"invalid phase")
    (make if phase=="make" else readback)(Path(path).resolve())
