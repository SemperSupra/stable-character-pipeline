#!/usr/bin/env python3
"""Actual native Blender Geometry Bundle authored support elevation
with physical cloth contact. Typed field != measured stiffness or armor FEM.
"""
import bpy
import hashlib
import importlib.util
import json
import math
from pathlib import Path

def need(ok,message):
    if not ok: raise RuntimeError(message)

def source_bundle():
    repo=Path(__file__).resolve().parents[2]
    p=repo/"research/blender-r9-xpbd-hybrid-materials-20261210/geometry_bundles.py"
    source_hash=hashlib.sha256(p.read_bytes()).hexdigest()
    spec=importlib.util.spec_from_file_location("r9_source_bundle",str(p))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module,source_hash

def points(obj):
    dg=bpy.context.evaluated_depsgraph_get()
    ev=obj.evaluated_get(dg)
    me=ev.to_mesh()
    try:out=[tuple(ev.matrix_world @ q.co) for q in me.vertices]
    finally:ev.to_mesh_clear()
    need(bool(out) and all(math.isfinite(x) for q in out for x in q),
         "native evaluated mesh invalid")
    return out

def case(bundle,signal,hidden,contact):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1;s.frame_end=42;s.render.fps=24
    s.use_gravity=True;s.gravity=(0,0,-9.81)
    mesh=bpy.data.meshes.new("R10OriginalSupportPlane")
    mesh.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
    mesh.update()
    ground=bpy.data.objects.new("R10OriginalSupport",mesh)
    bpy.context.collection.objects.link(ground)
    ground.hide_render=hidden
    ground["mechanical_contact_enabled"]=contact
    ground["design_hidden"]=hidden
    ground["original_source"]=True
    tree,meta=bundle.group()
    gn=ground.modifiers.new("R10TypedSupportHeight","NODES")
    gn.node_group=tree
    matched=[i for i in tree.interface.items_tree
             if i.item_type=="SOCKET" and i.in_out=="INPUT" and i.name=="Stiffness"]
    need(len(matched)==1,"source bundle signal not typed")
    getattr(gn.properties.inputs,matched[0].identifier).value=signal
    if contact:
        # Modifier ordering is deliberate: collision must observe the actual
        # evaluated GN geometry, not an original rest plane with no offset.
        ground.modifiers.new("R10ActualCollider","COLLISION")
        if ground.collision:ground.collision.thickness_outer=.008
    bpy.context.view_layer.update()
    expected=signal*.025
    actual_support_z=sum(p[2] for p in points(ground))/4
    need(abs(actual_support_z-expected)<1e-5,
         "source bundle did not modify native collider geometry")
    n=8
    verts=[(-.18+.36*i/(n-1),-.18+.36*j/(n-1),.31)
           for j in range(n) for i in range(n)]
    faces=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1
            faces.append((a,b,d,c))
    fabric_mesh=bpy.data.meshes.new("R10OriginalFallingFabric")
    fabric_mesh.from_pydata(verts,[],faces);fabric_mesh.update()
    fabric=bpy.data.objects.new("R10OriginalCloth",fabric_mesh)
    bpy.context.collection.objects.link(fabric)
    bpy.context.view_layer.objects.active=fabric
    fabric.select_set(True)
    cloth=fabric.modifiers.new("R10LegacyClothAgainstBundle","CLOTH")
    st=cloth.settings;col=cloth.collision_settings
    st.quality=7;st.mass=.2;st.tension_stiffness=15.;st.compression_stiffness=15.
    st.shear_stiffness=5.;st.bending_stiffness=.3
    col.use_collision=True;col.use_self_collision=False;col.distance_min=.008
    col.collision_quality=3
    cloth.point_cache.frame_start=1;cloth.point_cache.frame_end=42
    rows=[]
    for frame in range(1,43):
        s.frame_set(frame)
        bpy.context.view_layer.update()
        zs=[p[2] for p in points(fabric)]
        if frame in (1,10,20,30,42):
            rows.append({"frame":frame,"min_fabric_z_m":min(zs)})
    need(rows[0]["min_fabric_z_m"]>.30,
         "source fixture wrong initial fabric height")
    return {"bundle_signal":signal,"support_evaluated_z_m":actual_support_z,
            "hidden":hidden,"collider":contact,"rows":rows,
            "final_min_fabric_z_m":rows[-1]["min_fabric_z_m"],
            "bundle_source_meta":meta,
            "collision_modifier_present":any(m.type=="COLLISION" for m in ground.modifiers),
            "gn_modifier_precedes_collider":[m.type for m in ground.modifiers]==(
                  ["NODES","COLLISION"] if contact else ["NODES"])}

def main():
    source,source_sha=source_bundle()
    test=[
        (0.,False,True),
        (1.,False,True),
        (1.,True,True),
        (1.,True,False),
    ]
    rows=[case(source,*params) for params in test]
    low,high,hidden,negative=rows
    need(all(r["gn_modifier_precedes_collider"] for r in rows),
         "source modifier ordering invalid")
    hidden_diff=abs(high["final_min_fabric_z_m"]-hidden["final_min_fabric_z_m"])
    height_effect=high["final_min_fabric_z_m"]-low["final_min_fabric_z_m"]
    need(hidden_diff<.004,"render invisibility altered native collision")
    need(height_effect>.010,"typed Geometry Bundle did not transmit to actual collision")
    need(negative["final_min_fabric_z_m"]<-.1,"no-collider negative control not adverse")
    need(hidden["final_min_fabric_z_m"]>0,
         "GN-moved hidden support did not prevent penetration")
    print("R10_BUNDLE_CONTACT_RECEIPT_BEGIN")
    print(json.dumps({"scope":"original native Blender geometry-bundle-driven collider contact, NOT armor material stiffness or load units",
        "blender":bpy.app.version_string,"source_r9_bundle_sha256":source_sha,
        "cases":rows,"hidden_visible_final_difference_m":hidden_diff,
        "signal_0_to_1_final_cloth_height_change_m":height_effect,
        "source_original":True,
        "true_soft_rigid_armor_certification":False},sort_keys=True,allow_nan=False))
    print("R10_BUNDLE_CONTACT_RECEIPT_END")

if __name__=="__main__":
    main()
