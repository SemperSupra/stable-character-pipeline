#!/usr/bin/env python3
"""Actual native Blender source-safe import / save / independent reopen of
rights-attributed public Écorché skeleton/muscles; no donor binary distribution.
This is a static donor witness, NOT anatomical completeness, female anatomy,
individual body fit, skinning, biomechanics, morphing or medical-grade geometry.
"""
import bpy
import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

def need(ok,message):
    if not ok: raise RuntimeError(message)

def census():
    meshes=[o for o in bpy.data.objects if o.type=="MESH"]
    total_vertices=sum(len(x.data.vertices) for x in meshes)
    total_faces=sum(len(x.data.polygons) for x in meshes)
    # glTF uses triangles; Blender may restore some original polygons as
    # quads. Compare triangulation-equivalent indexed faces, not polygon
    # count alone, so a missing section cannot hide behind retessellation.
    equivalent_triangles=sum(max(0,len(poly.vertices)-2)
                             for obj in meshes for poly in obj.data.polygons)
    named=sum(bool(o.get("source")) for o in meshes)
    sided=sum(o.get("side") in ("left","right","midline") for o in meshes)
    bpy.context.view_layer.update()
    bounds_min=[math.inf]*3
    bounds_max=[-math.inf]*3
    for obj in meshes:
        transform=obj.matrix_world
        for vertex in obj.data.vertices:
            world=transform @ vertex.co
            for i in range(3):
                value=float(world[i])
                need(math.isfinite(value),"nonfinite world-space anatomy vertex")
                bounds_min[i]=min(bounds_min[i],value)
                bounds_max[i]=max(bounds_max[i],value)
    bounds={"min_m":[round(x,7) for x in bounds_min],
            "max_m":[round(x,7) for x in bounds_max]}
    return {"mesh_objects":len(meshes),"vertices":total_vertices,
            "faces":total_faces,"triangles_from_polygons":equivalent_triangles,
            "world_bounds_m":bounds,"source_extras_objects":named,
            "sided_extras_objects":sided,"armatures":sum(o.type=="ARMATURE" for o in bpy.data.objects),
            "shape_key_owners":sum(bool(o.data.shape_keys) for o in meshes)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    need("--" in sys.argv,"Blender script boundary missing")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(args.source)
    need(source.exists(),"external source absent")
    original=source.read_bytes()
    need(hashlib.sha1(b"blob "+str(len(original)).encode()+b"\x00"+original).hexdigest() ==
         "4360e0abeed7892e2585f257857b6d2d040af85d",
         "source Git object not pinned")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    need(bpy.app.version[:3]==(5,2,5),"native stable version drift")
    result=bpy.ops.import_scene.gltf(filepath=str(source))
    need("FINISHED" in result,"real Blender glTF import failed")
    first=census()
    print("R014_NATIVE_TRIANGULATION_OBSERVATION",json.dumps(first,sort_keys=True,allow_nan=False))
    need(first["mesh_objects"]==634 and first["vertices"]==486005 and
         first["triangles_from_polygons"]==984688,
         "source geometry/triangulated topology not conserved by Blender import")
    # Do NOT infer non-existing rig/animation from these static meshes.
    with tempfile.TemporaryDirectory(prefix="scp-r014-public-donor-") as workdir:
        outfile=Path(workdir)/"ecorche-ephemeral-original.blend"
        saved=bpy.ops.wm.save_as_mainfile(filepath=str(outfile))
        need("FINISHED" in saved and outfile.stat().st_size>10000,
             "native Blender scene save failed")
        blob_sha=hashlib.sha256(outfile.read_bytes()).hexdigest()
        scene_bytes=outfile.stat().st_size
        bpy.ops.wm.read_factory_settings(use_empty=True)
        loaded=bpy.ops.wm.open_mainfile(filepath=str(outfile))
        need("FINISHED" in loaded,"native Blender independent scene readback failed")
        second=census()
    need(first==second,"source Blender geometry/source census changed on reopen")
    receipt={
      "lane":"native",
      "status":"PASS_NATIVE_STATIC_READBACK_ONLY",
      "blender":bpy.app.version_string,
      "donor":"Charleeh/ecorche",
      "donor_commit":"320805e06aee51e2e6f6b22533eb2a59d43f2d4d",
      "original_glb_sha256":hashlib.sha256(original).hexdigest(),
      "after_import":first,"after_reopen":second,
      "ephemeral_blend_sha256":blob_sha,"ephemeral_blend_bytes":scene_bytes,
      "rights":"CC BY-SA 4.0 with BodyParts3D + Z-Anatomy attribution; no redistributed donor",
      "real_adult_male_skeleton_muscle_reference_only":True,
      "model_registered_to_canonical_character":False,
      "female_and_pediatric_internal_anatomy":"HOLD",
      "native_fitted_skinning_or_rig":"HOLD",
      "photorealistic_quality":"HOLD",
      "release_or_source_admission":"HOLD"
    }
    print("R014_NATIVE_DONOR_RECEIPT_BEGIN")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))
    print("R014_NATIVE_DONOR_RECEIPT_END")

if __name__=="__main__":
    main()
