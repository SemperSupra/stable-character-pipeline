#!/usr/bin/env python3
"""Actual Blender5.2.5 original Thin Wall/transmission/alpha preview.
This measures renderer pixels, not photometry, shader equivalence across
engines, measured clear fabric, garment deformation, or suit visor safety.
"""
import bpy
import json
import hashlib
import math
import tempfile
from pathlib import Path

def need(ok,message):
    if not ok: raise RuntimeError(message)

def emission(name,color):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nd=m.node_tree.nodes;nd.clear()
    out=nd.new("ShaderNodeOutputMaterial")
    em=nd.new("ShaderNodeEmission")
    em.inputs["Color"].default_value=tuple(color)+(1.,)
    em.inputs["Strength"].default_value=1
    m.node_tree.links.new(em.outputs["Emission"],out.inputs["Surface"])
    return m

def material(name,alpha,transmission,thin):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    need(bs is not None,"native Principled BSDF absent")
    bs.inputs["Base Color"].default_value=(.85,.13,.09,1.)
    bs.inputs["Alpha"].default_value=alpha
    bs.inputs["Transmission Weight"].default_value=transmission
    bs.inputs["Thin Wall"].default_value=thin
    bs.inputs["Roughness"].default_value=.06
    m.surface_render_method="BLENDED" if alpha<1 else "DITHERED"
    return m

def image_sample(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        # Blender image buffer is RGBA floating, with 64px image.
        vec=[sum(float(im.pixels[(64*y+x)*4+c]) for y in range(30,35)
                 for x in range(30,35))/25 for c in range(3)]
    finally:
        bpy.data.images.remove(im)
    need(all(math.isfinite(x) and 0<=x<=1 for x in vec),"bad rendered center")
    return vec

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    need(bpy.app.version[:2]==(5,2),"unexpected Blender version")
    s.render.engine="CYCLES"
    s.cycles.samples=24
    if hasattr(s.cycles,"use_denoising"):s.cycles.use_denoising=False
    for layer in s.view_layers:
        if hasattr(layer,"cycles") and hasattr(layer.cycles,"use_denoising"):
            layer.cycles.use_denoising=False
    s.render.resolution_x=64;s.render.resolution_y=64
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG"
    s.render.film_transparent=False;s.render.threads_mode="FIXED";s.render.threads=2
    s.view_settings.view_transform="Standard"
    cam=bpy.data.cameras.new("OriginalCamera")
    co=bpy.data.objects.new("OriginalCamera",cam)
    bpy.context.collection.objects.link(co);co.location=(0,0,3)
    cam.type="ORTHO";cam.ortho_scale=2;s.camera=co
    bpy.ops.mesh.primitive_plane_add(size=3,location=(0,0,0))
    bg=bpy.context.object;bg.name="OriginalEmissiveBackground"
    bg.data.materials.append(emission("SourceEmissiveGreen",(.06,.68,.12)))
    bpy.ops.mesh.primitive_plane_add(size=1.5,location=(0,0,.2))
    panel=bpy.context.object;panel.name="OriginalThinWallPanel"
    panel["mechanically_active"]=True
    panel["source_original"]=True
    panel.modifiers.new("SourceCollision","COLLISION")
    cases=[
        ("background",None,None,None),
        ("opaque",1.,0.,False),
        ("alpha_half",.5,0.,False),
        ("alpha_zero",0.,0.,False),
        ("transmitted_thin",1.,1.,True),
        ("transmitted_thick",1.,1.,False),
    ]
    outputs=[]
    with tempfile.TemporaryDirectory(prefix="scp-r9-optional-thinwall-") as folder:
        for name,alpha,trans,thin in cases:
            panel.hide_render=name=="background"
            panel.data.materials.clear()
            if alpha is not None:panel.data.materials.append(material("Original_"+name,alpha,trans,thin))
            p=Path(folder)/(name+".png")
            s.render.filepath=str(p)
            bpy.ops.render.render(write_still=True)
            need(p.exists() and p.stat().st_size>100,"native Cycles output missing")
            need(panel["mechanically_active"] and len(panel.data.vertices)==4 and
                 any(m.type=="COLLISION" for m in panel.modifiers),
                 "optics changed mechanical source")
            outputs.append({"name":name,"alpha":alpha,"transmission":trans,"thin_wall":thin,
                 "rgb":image_sample(p),"png_sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
    bg=outputs[0]["rgb"]
    ds={o["name"]:math.dist(o["rgb"],bg) for o in outputs}
    need(ds["opaque"]>.25,"opaque source has no influence")
    need(ds["alpha_zero"]<.07,"fully invisible preview not background")
    need(ds["alpha_half"]>ds["alpha_zero"]+.03 and ds["alpha_half"]<ds["opaque"]+.1,
         "half-opaque optical contrast collapsed")
    need(all(math.isfinite(x) for x in ds.values()),"nonfinite shader comparison")
    print("R9_MATERIAL_RECEIPT_BEGIN")
    print(json.dumps({"scope":"original Blender Cycles RGB thin-wall/transmission and alpha preview, not measured optics",
      "blender":bpy.app.version_string,"engine":s.render.engine,
      "samples":s.cycles.samples,"outputs":outputs,
      "pixel_distance_from_background":ds,
      "original_panel_geometry_and_collider_persist":True,
      "thin_wall_contrast_observed":math.dist(outputs[4]["rgb"],outputs[5]["rgb"]),
      "real_material_calibration_qualified":False},sort_keys=True,allow_nan=False))
    print("R9_MATERIAL_RECEIPT_END")

if __name__=="__main__":main()
