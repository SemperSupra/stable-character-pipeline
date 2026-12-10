#!/usr/bin/env python3
"""Source-original Blender 5.2.5 LTS capability inventory, not XPBD solver
acceptance, material calibration, or a new garment-control runtime.
"""
import bpy
import hashlib
import json
import math
import sys

def need(ok,message):
    if not ok: raise RuntimeError(message)

def registered_op(operator):
    try:
        operator.get_rna_type()
        return True
    except Exception:
        return False

def run():
    need(bpy.app.version[0:2] == (5,2), "unexpected Blender major/minor")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("R8OriginalProbeMesh")
    mesh.from_pydata([(-.1,-.1,0),(.1,-.1,0),(.1,.1,0),(-.1,.1,0)], [], [(0,1,2,3)])
    mesh.update()
    obj = bpy.data.objects.new("R8OriginalProbe",mesh)
    bpy.context.collection.objects.link(obj)
    obj.modifiers.new("LegacyOriginalCloth","CLOTH")
    obj.modifiers.new("LegacyOriginalCollision","COLLISION")
    mat=bpy.data.materials.new("R8OriginalThinMaterial")
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get("Principled BSDF")
    need(shader is not None, "native Principled shader unavailable")
    shader_sockets=[x.name for x in shader.inputs]
    data_types=dir(bpy.types)
    relevant_types=sorted(x for x in data_types if "XPBD" in x or "Bundle" in x and ("Geometry" in x or "Node" in x))
    geo=bpy.data.node_groups.new("R8OriginalGeometryNodeTree","GeometryNodeTree")
    need(geo.bl_idname=="GeometryNodeTree", "Geometry Nodes tree unavailable")
    alpha=shader.inputs.get("Alpha")
    need(alpha is not None, "Principled Alpha socket unavailable")
    alpha.default_value=.37
    mat.diffuse_color=(.2,.3,.4,.37)
    need(abs(shader.inputs["Alpha"].default_value-.37)<1e-8,"shader alpha failed")
    usd=registered_op(bpy.ops.wm.usd_export)
    gltf=registered_op(bpy.ops.export_scene.gltf)
    need(usd and gltf, "supported native asset IO operator unavailable")
    receipt={
      "scope":"original source-safe Blender API discovery, not experimental XPBD or visual/physics acceptance",
      "blender":bpy.app.version_string,
      "version":list(bpy.app.version),
      "usd_export_available":usd,"gltf_export_available":gltf,
      "native_legacy_cloth_and_collision_modifiers":[m.type for m in obj.modifiers],
      "geometry_nodes_tree_available":True,
      "xpbd_rna_symbols":relevant_types,
      "new_physics_present_by_symbol":bool(relevant_types),
      "principled_shader_sockets":shader_sockets,
      "principled_alpha_test_value":float(shader.inputs["Alpha"].default_value),
      "surface_render_method_choices":[x.identifier for x in mat.bl_rna.properties["surface_render_method"].enum_items]
          if "surface_render_method" in mat.bl_rna.properties else [],
      "xpbd_animated_solver_quality_not_qualified":True,
      "source_original":True
    }
    text=json.dumps(receipt,sort_keys=True,allow_nan=False)
    print("R8_BLENDER_LTS_RECEIPT_BEGIN")
    print(text)
    print("R8_BLENDER_LTS_RECEIPT_END")

if __name__=="__main__":run()
