#!/usr/bin/env python3
"""Measure binary32 write and transform order on pinned exact axial poses."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys

import bpy

HEAD = "b8e0c49949eb809a5ac73f153b9f6278c6198279"
BLOB = "7a92d68627fbef2090a8d7e5ab2cf0bc140e0de7"
BUILD = "5f2fd03c4701"
HALF = F(".05")
STRAIN = F(".000925")
ROLES = {"original_world": (0, "direct"), "shifted_world": (1, "direct"),
         "shifted_prewrite": (1, "pre"), "shifted_postwrite": (1, "post"),
         "stress_prewrite": (1024, "pre"), "stress_postwrite": (1024, "post")}
EDGES = tuple(zip(range(7), range(1, 8)))


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")


def numbers(values):
    return [str(value) for value in values]


def inputs(ref, role, sign):
    translation, order = ROLES[role]
    points = ref.equilibrium(1+sign*HALF, STRAIN, F(translation))
    origin = F(0) if order == "direct" else ref.BOTTOM+translation
    return points, origin, order


def quantized(ref, values):
    return [ref.binary32(v)[0] for v in values]


def read_z(mesh):
    need(len(mesh.vertices)==8 and len(mesh.polygons)==0, "mesh census")
    keys = [tuple(e.vertices) for e in mesh.edges]
    need(keys==list(EDGES), "exact edge IDs/order")
    need(all(v.index==i and v.co.x==v.co.y==0 for i,v in enumerate(mesh.vertices)),
         "indexed axial coordinates")
    return [F.from_float(v.co.z) for v in mesh.vertices]


def create(ref, role, sign):
    points, origin, order = inputs(ref, role, sign)
    initial = [z-origin for z in points] if order=="pre" else points
    name = f"R26_{role}_{sign:+d}"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0.,0.,float(z)) for z in initial], EDGES, [])
    mesh.update()
    saved = read_z(mesh)
    need(saved==quantized(ref, initial), "first binary32 mesh write")
    if order=="post":
        for v,z in zip(mesh.vertices, saved):
            v.co.z = float(z-origin)
        mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location.z = float(origin)
    obj["r26_role"] = role
    obj["r26_sign"] = sign
    obj["r26_first_write"] = json.dumps(numbers(saved))


def capture(ref):
    poses, slopes = {}, {}
    objects = {(o.get("r26_role"), o.get("r26_sign")):o for o in bpy.context.scene.objects}
    keys = set(itertools.product(ROLES, (-1,1)))
    need(set(objects)==keys and len(bpy.context.scene.objects)==len(keys), "pose census")
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for role,sign in sorted(keys):
        obj = objects[role,sign]
        points,origin,order = inputs(ref,role,sign)
        expected_first = quantized(ref, [z-origin for z in points] if order=="pre" else points)
        first = list(map(F,json.loads(obj["r26_first_write"])))
        need(first==expected_first, f"first-write evidence {role}/{sign}")
        expected_local = quantized(ref,[z-origin for z in first]) if order=="post" else first
        raw = read_z(obj.data)
        need(raw==expected_local and len(obj.modifiers)==0, f"authored pose {role}/{sign}")
        ev = obj.evaluated_get(graph)
        mesh = ev.to_mesh()
        try:
            local = read_z(mesh)
            transform = tuple(tuple(row) for row in ev.matrix_world)
            offset = ref.binary32(origin)[0]
            pure_translation = ((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,float(offset)),(0.,0.,0.,1.))
            need(transform==pure_translation, f"translation matrix {role}/{sign}")
            world = [F.from_float((ev.matrix_world @ v.co).z) for v in mesh.vertices]
        finally:
            ev.to_mesh_clear()
        exact_transform = [z+offset for z in local]
        need(local==raw and world==quantized(ref,exact_transform), f"native readback {role}/{sign}")
        after_world_subtract = [z-offset for z in world]
        poses[role,sign] = dict(translation_m=str(origin), stored_transform_z=str(offset),
                               exact_source_z=numbers(points), first_write_z=numbers(first),
                               datablock_z=numbers(raw), evaluated_local_z=numbers(local),
                               matrix_world_z=numbers(world), exact_transform_z=numbers(exact_transform),
                               after_world_subtract_z=numbers(after_world_subtract),
                               gauges={key:str(ref.axial_gauge(z)) for key,z in
                                       (("exact",points),("first_write",first),("eval_local",local),
                                        ("matrix_world",world),("exact_transform",exact_transform),
                                        ("after_world_subtract",after_world_subtract))})
    for role in ROLES:
        a,b = (poses[role,s]["gauges"] for s in (-1,1))
        slopes[role] = {k:str((F(b[k])-F(a[k]))/(2*HALF)) for k in a}
        r = slopes[role]
        need(r["exact"]==str(-STRAIN/(1-HALF**2)) and r["eval_local"]==r["exact_transform"]
             and r["matrix_world"]==r["after_world_subtract"], "gauge invariants")
    low = slopes["stress_postwrite"]
    restored = slopes["stress_prewrite"]
    stress = [poses["stress_postwrite",s] for s in (-1,1)]
    survivors = [i for i,(a,b) in enumerate(zip(stress[0]["first_write_z"], stress[1]["first_write_z"]))
                 if a != b]
    need(0 not in survivors and 7 not in survivors, "stress must erase both gauge endpoint differences")
    need(low["first_write"]==low["eval_local"]==low["matrix_world"]=="0",
         "loss before readback must survive rebasing")
    need(restored["eval_local"]==slopes["shifted_prewrite"]["eval_local"]!="0"
         and restored["matrix_world"]=="0", "local retained vs native world transform negative")
    need(slopes["shifted_world"]["eval_local"]==slopes["shifted_postwrite"]["eval_local"],
         "rebasing a stored pose cannot add a measurement")
    need(abs(F(slopes["shifted_prewrite"]["eval_local"])-F(slopes["shifted_prewrite"]["exact"])) <
         abs(F(slopes["shifted_world"]["eval_local"])-F(slopes["shifted_world"]["exact"])),
         "prewrite observation should discriminate")
    return dict(checkpoint=HEAD, ref_blob=BLOB, blender=bpy.app.version_string, build=BUILD,
                poses={f"{role}/{sign:+d}":pose for (role,sign),pose in poses.items()},
                binary32_edges=list(map(list,EDGES)), fixed_half_width=str(HALF), nominal_strain=str(STRAIN),
                stress_first_write_surviving_vertex_ids=survivors,
                exact_slopes=slopes, measured_slopes={role:{k:float(F(v)) for k,v in row.items()}
                                                    for role,row in slopes.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--phase", choices=("write","reopen"), required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    reference = Path(__file__).with_name("axial_reference.py")
    source = reference.read_bytes()
    blob = hashlib.sha1(f"blob {len(source)}\0".encode()+source).hexdigest()
    need(blob==BLOB, "R25 source blob")
    need(bpy.app.build_hash.decode()==BUILD and tuple(bpy.app.version)==(5,2,5), "Blender build")
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(reference.parent))
    import axial_reference as ref

    out = args.out_dir.resolve(strict=True)
    blend = out/"axial_snapshots.blend"
    before = out/"before.json"
    if args.phase=="write":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for role,sign in itertools.product(ROLES, (-1,1)):
            create(ref,role,sign)
        record = capture(ref)
        bpy.context.preferences.filepaths.save_version = 0
        need(bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)=={"FINISHED"},"save")
        record["blend_sha256"] = hashlib.sha256(blend.read_bytes()).hexdigest()
        write_json(before,record)
    else:
        expected = json.loads(before.read_bytes())
        observed_sha = hashlib.sha256(blend.read_bytes()).hexdigest()
        need(observed_sha==expected["blend_sha256"], "snapshot hash")
        need(bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)=={"FINISHED"}, "reopen")
        record = capture(ref)
        record["blend_sha256"] = observed_sha
        need(record==expected, "saved/reopened indexed pose difference")
        write_json(out/"reopened.json",record)
    print(json.dumps(dict(phase=args.phase, indexed_poses=len(record["poses"]),
                          measured_slopes=record["measured_slopes"]), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
