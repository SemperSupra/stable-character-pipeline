#!/usr/bin/env python3
"""Source-original legacy vs experimental XPBD Blender 5.2.5 clothing probe.
Expected qualified result requires *actual evaluated deforming vertices* and
physical collider/no-collider contrasts, not mere node registration.
"""
import bpy
import json
import math
import os
import sys
import hashlib

def check(condition,message):
    if not condition:
        raise RuntimeError(message)

def make_grid(n=12,z=1.35):
    vertices=[(-.65+1.3*i/(n-1),-.65+1.3*j/(n-1),z)
              for j in range(n) for i in range(n)]
    faces=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1
            faces.append((a,b,d,c))
    mesh=bpy.data.meshes.new("R9OriginalClothGrid")
    mesh.from_pydata(vertices,[],faces);mesh.update()
    obj=bpy.data.objects.new("R9OriginalCloth",mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    pins=[j*n+i for j in [n-1] for i in range(n)]
    obj.vertex_groups.new(name="Group").add(pins,1.0,"REPLACE")
    return obj,vertices,pins

def data_coords(obj):
    dg=bpy.context.evaluated_depsgraph_get()
    ev=obj.evaluated_get(dg)
    me=ev.to_mesh()
    try:
        coords=[tuple(ev.matrix_world @ v.co) for v in me.vertices]
    finally:
        ev.to_mesh_clear()
    check(all(math.isfinite(x) for p in coords for x in p),"nonfinite evaluated cloth")
    return coords

def attach_solver(obj,sphere,solver):
    if solver=="legacy":
        sphere.modifiers.new("R9LegacyCollider","COLLISION")
        mod=obj.modifiers.new("R9LegacyCloth","CLOTH")
        mod.settings.quality=7
        mod.settings.vertex_group_mass="Group"
        mod.settings.mass=.2
        mod.collision_settings.use_collision=True
        mod.collision_settings.distance_min=.008
        mod.point_cache.frame_start=1
        mod.point_cache.frame_end=32
        return {"source":"legacy-cloth","nodes":0,"asset":None}
    path=os.path.join(bpy.utils.system_resource("DATAFILES"),
                      "assets","nodes","geometry_nodes_dynamics_assets.blend")
    check(os.path.isfile(path),"official Blender bundled XPBD physics assets missing")
    asset_hash=hashlib.sha256(open(path,"rb").read()).hexdigest()
    with bpy.data.libraries.load(path,link=False) as (source,target):
        names=("Cloth Dynamics (Experimental)","Collider")
        check(all(n in source.node_groups for n in names),
              "experimental original bundled dynamics group absent")
        target.node_groups=list(names)
    dynamics,collider=target.node_groups
    check(dynamics is not None and collider is not None,"XPBD group unresolved")
    cm=sphere.modifiers.new("R9XPBDCollider","NODES")
    cm.node_group=collider
    col=bpy.data.collections.new("R9OriginalColliders")
    bpy.context.scene.collection.children.link(col)
    for existing in list(sphere.users_collection):existing.objects.unlink(sphere)
    col.objects.link(sphere)

    tree=bpy.data.node_groups.new("R9OriginalXPBDWrapper","GeometryNodeTree")
    tree.interface.new_socket(name="Geometry",in_out="INPUT",socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Colliders",in_out="INPUT",socket_type="NodeSocketCollection")
    tree.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    gi=tree.nodes.new("NodeGroupInput")
    go=tree.nodes.new("NodeGroupOutput")
    sim=tree.nodes.new("GeometryNodeGroup")
    sim.node_tree=dynamics
    named=tree.nodes.new("GeometryNodeInputNamedAttribute")
    named.data_type="FLOAT"
    named.inputs["Name"].default_value="Group"
    check(tree.links.new(gi.outputs["Geometry"],sim.inputs["Geometry"]) is not None,
          "XPBD geometry link invalid")
    check(tree.links.new(sim.outputs["Geometry"],go.inputs["Geometry"]) is not None,
          "XPBD output link invalid")
    check(tree.links.new(named.outputs["Attribute"],sim.inputs["Pin Group"]) is not None,
          "XPBD pinning link invalid")
    check(tree.links.new(gi.outputs["Colliders"],sim.inputs["Effectors Collection"]) is not None,
          "XPBD colliders link invalid")
    mod=obj.modifiers.new("R9XPBDSolver","NODES")
    mod.node_group=tree
    candidates=[x for x in tree.interface.items_tree
                if x.item_type=="SOCKET" and x.in_out=="INPUT" and x.name=="Colliders"]
    check(len(candidates)==1,"XPBD collection input missing")
    getattr(mod.properties.inputs,candidates[0].identifier).value=col
    obj.update_tag()
    # The high-level asset nests XPBD Simulation rather than exposing the
    # low-level solver at its top level. Audit nested official node groups;
    # neither API registration nor a superficial zero-node count is proof.
    seen=set()
    work=[dynamics]
    solver_groups=[]
    xpbd_nodes=0
    while work:
        tree_candidate=work.pop()
        if tree_candidate.name_full in seen:continue
        seen.add(tree_candidate.name_full)
        solver_groups.append(tree_candidate.name_full)
        for node in tree_candidate.nodes:
            if node.bl_idname=="GeometryNodeXPBDSolver":
                xpbd_nodes+=1
            if node.type=="GROUP" and node.node_tree is not None:
                work.append(node.node_tree)
    check(xpbd_nodes>=1,"official Cloth Dynamics did not contain an actual XPBD Solver")
    return {"source":"official-bundled-experimental-node-group",
            "asset_sha256":asset_hash,
            "nodes":len(tree.nodes),
            "xpbd_nested_node_count":xpbd_nodes,
            "xpbd_source_groups":sorted(solver_groups)}

def setup(solver,with_collider):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1;s.frame_end=32;s.render.fps=24
    s.use_gravity=True;s.gravity=(0,0,-9.81)
    obj,original,pins=make_grid()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,
        radius=.37,location=(0,-.18,.67))
    sphere=bpy.context.object
    sphere.name="R9OriginalColliderSphere"
    original_sphere_center=tuple(sphere.location)
    info={}
    if with_collider:
        info=attach_solver(obj,sphere,solver)
    else:
        if solver=="legacy":
            mod=obj.modifiers.new("R9LegacyCloth","CLOTH")
            mod.settings.quality=7;mod.settings.vertex_group_mass="Group"
            mod.settings.mass=.2;mod.collision_settings.use_collision=True
            mod.point_cache.frame_start=1;mod.point_cache.frame_end=32
            info={"source":"legacy-no-sphere","nodes":0}
        else:
            info=attach_solver(obj,sphere,solver)
            # Remove only collider effectors from collection while retaining
            # identical bundled XPBD constraints, gravity, pinning and clocks.
            col=bpy.data.collections.get("R9OriginalColliders")
            check(col is not None,"control collection missing")
            col.objects.unlink(sphere)
            info["no_collider_control"]="empty original effector collection"
    readings=[]
    for f in range(1,33):
        s.frame_set(f)
        bpy.context.view_layer.update()
        points=data_coords(obj)
        check(len(points)==len(original),"source topology changed in no-tear fixture")
        min_z=min(q[2] for q in points)
        pin_drift=max(math.dist(points[i],original[i]) for i in pins)
        inside=sum(math.dist(q,original_sphere_center)<.37-1e-5 for q in points)
        if f in (1,8,16,24,32):
            readings.append({"frame":f,"min_z_m":min_z,
                             "pin_drift_m":pin_drift,"inside_sphere_vertices":inside})
    return {"solver":solver,"with_collider":with_collider,
            "source_vertices":len(original),"source_pin_count":len(pins),
            "pin_group":"Group","reading_count":len(readings),
            "readings":readings,"solver_metadata":info,
            "final_min_z_m":readings[-1]["min_z_m"],
            "final_inside_sphere_vertices":readings[-1]["inside_sphere_vertices"],
            "max_observed_pin_drift_m":max(r["pin_drift_m"] for r in readings)}

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    check(len(args)==1 and args[0] in ("legacy","xpbd"),"solver selector")
    solver=args[0]
    on=setup(solver,True)
    off=setup(solver,False)
    check(on["source_vertices"]==off["source_vertices"] and
          on["source_pin_count"]==off["source_pin_count"]==12,
          "comparability/source vertex census invalid")
    # We *observe* whether the experimental node group actually simulates and
    # moves against an effector. No optimistic PASS from mere group load.
    contrast=on["final_min_z_m"]-off["final_min_z_m"]
    check(abs(contrast)>.01, "experimental/legacy solver did not exhibit collision contrast")
    check(abs(on["final_min_z_m"]-1.35)>.05,"native cloth source did not deform")
    check(on["max_observed_pin_drift_m"]<.4,
          "pinning unexpectedly lost in native source")
    result={"scope":"original source-safe native deforming cloth vs spherical collision negative control, not wearable or body fitting",
            "blender":bpy.app.version_string,"solver":solver,"cases":[on,off],
            "on_off_final_height_delta_m":contrast,
            "source_original":True,"qualified_for_production":False}
    print("R9_XPBD_LEGACY_RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    print("R9_XPBD_LEGACY_RECEIPT_END")

if __name__=="__main__":
    main()
