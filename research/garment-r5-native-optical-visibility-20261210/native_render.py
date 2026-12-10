#!/usr/bin/env python3
"""Native original-only Blender visible/transparent/fictional-hide comparison.
A basic emissive/transparent RGB scene; NOT real-world spectroscopic,
metamaterial, wearable invisibility, shadow/thermal or skin rendering.
"""
import bpy
import hashlib
import json
import math
import os
import sys
import tempfile
from pathlib import Path

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def make_shader(name,color=None,transparent=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nd=m.node_tree.nodes
    nd.clear()
    output=nd.new("ShaderNodeOutputMaterial")
    shader=nd.new("ShaderNodeBsdfTransparent" if transparent else "ShaderNodeEmission")
    if not transparent:
        shader.inputs["Color"].default_value=tuple(color)+(1.0,)
        shader.inputs["Strength"].default_value=1.0
        socket=shader.outputs["Emission"]
    else:
        socket=shader.outputs["BSDF"]
    m.node_tree.links.new(socket,output.inputs["Surface"])
    return m

def base_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES"
    s.cycles.samples=8
    # Debian/Ubuntu Blender 4.0.2 is compiled without OpenImageDenoiser.
    # This fixture uses low-cost original emission/transparent shaders and
    # must not require optional denoising hardware or runtime libraries.
    if hasattr(s.cycles,"use_denoising"):
        s.cycles.use_denoising=False
    if hasattr(s.cycles,"use_preview_denoising"):
        s.cycles.use_preview_denoising=False
    for layer in s.view_layers:
        if hasattr(layer,"cycles") and hasattr(layer.cycles,"use_denoising"):
            layer.cycles.use_denoising=False
    s.render.resolution_x=64
    s.render.resolution_y=64
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGBA"
    s.render.film_transparent=False
    s.view_settings.view_transform="Standard"
    s.render.threads_mode="FIXED"
    s.render.threads=2
    cam=bpy.data.cameras.new("OriginalCamera")
    co=bpy.data.objects.new("OriginalCamera",cam)
    bpy.context.collection.objects.link(co)
    co.location=(0,0,3)
    cam.type="ORTHO"
    cam.ortho_scale=2
    s.camera=co
    bpy.ops.mesh.primitive_plane_add(size=6,location=(0,0,0))
    background=bpy.context.object
    background.name="OriginalBackground"
    background.data.materials.append(make_shader("EmissiveSyntheticBackground",(.1,.65,.14)))
    bpy.ops.mesh.primitive_plane_add(size=1.4,location=(0,0,.2))
    garment=bpy.context.object
    garment.name="OriginalGarmentSquare"
    garment.data.materials.append(make_shader("OpaqueSyntheticPigment",(.92,.08,.08)))
    garment.modifiers.new("RetainedMechanicalCollider","COLLISION")
    garment["source_class"]="original_synthetic"
    garment["physics_material_state"]="original_unqualified"
    need(len(garment.data.vertices)==4 and len(garment.data.polygons)==1,"source fixture topology")
    return s,garment

def render(label,scene,garment,mode,dirpath):
    garment.hide_render=(mode=="fictional_hidden" or mode=="background")
    garment.data.materials.clear()
    if mode=="transparent":
        garment.data.materials.append(make_shader("TransparentOpticalSurrogate",transparent=True))
        garment["reality_class"]="bounded_optical_proxy"
    elif mode=="fictional_hidden":
        garment.data.materials.append(make_shader("OpaqueStillPresent",(.92,.08,.08)))
        garment["reality_class"]="fictional_world_override"
        garment["fictional_exception_id"]="original-scifi-scene-invisibility"
    else:
        garment.data.materials.append(make_shader("OpaqueReference",(.92,.08,.08)))
        garment["reality_class"]="bounded_optical_proxy"
    path=dirpath/(label+".png")
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    need(path.exists() and path.stat().st_size>100,"render file missing")
    img=bpy.data.images.load(str(path),check_existing=False)
    try:
        index=4*((32*64)+32)
        px=tuple(float(img.pixels[index+i]) for i in range(3))
    finally:
        bpy.data.images.remove(img)
    need(all(math.isfinite(x) and 0<=x<=1 for x in px),"nonfinite native image sample")
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    need(len(garment.data.vertices)==4 and len(garment.data.polygons)==1 and
         any(m.type=="COLLISION" for m in garment.modifiers),"fiction altered geometry/collision source")
    return dict(name=label,mode=mode,center_rgb=px,sha256=digest,bytes=path.stat().st_size,
                reality=garment.get("reality_class"),mesh_vertices=4,
                material_visible=not garment.hide_render)

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args)==1 and args[0] in ("optical","fiction"),"lane")
    lane=args[0]
    scene,garment=base_scene()
    with tempfile.TemporaryDirectory(prefix="scp-r5-original-native-") as directory:
        folder=Path(directory)
        baseline=render("background",scene,garment,"background",folder)
        opaque=render("opaque",scene,garment,"opaque",folder)
        invisible=render("transparent" if lane=="optical" else "fictional",
                         scene,garment,"transparent" if lane=="optical" else "fictional_hidden",folder)
    dist=lambda a,b:math.dist(a["center_rgb"],b["center_rgb"])
    difference=dist(baseline,opaque)
    return_distance=dist(baseline,invisible)
    need(difference>.3,"opaque surface did not alter scene")
    need(return_distance<.06,"invisible/transparent native center unexpectedly opaque")
    if lane=="optical":
        need(invisible["material_visible"] and invisible["reality"]=="bounded_optical_proxy",
             "optically transparent surface removed geometry")
    else:
        need(not invisible["material_visible"] and invisible["reality"]=="fictional_world_override" and
             garment.get("fictional_exception_id")=="original-scifi-scene-invisibility",
             "unlabeled fictional world visibility override")
    receipt=dict(scope="original native Blender CYCLES RGB emissive/transparent vs scene world-hide; not physical invisibility",
                 blender=bpy.app.version_string,engine=scene.render.engine,lane=lane,
                 frame_count=3,original_synthetic_geometry=True,geometry_unchanged=True,
                 observed_pixel_change=difference,observed_background_match=return_distance,
                 shots=[baseline,opaque,invisible],
                 physical_thermal_shadow_radar_proof=False)
    print("NATIVE_SCIFI_VISIBILITY_RECEIPT_BEGIN")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))
    print("NATIVE_SCIFI_VISIBILITY_RECEIPT_END")

if __name__=="__main__":
    main()
