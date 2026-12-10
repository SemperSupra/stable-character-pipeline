#!/usr/bin/env python3
"""Original Blender5.3.1 forward challenger: API and transmission shader.
5.3.1 is NOT approved as default; no measured fabric or optics is inferred.
"""
import bpy
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

def need(ok,message):
    if not ok: raise RuntimeError(message)

def material(name,color,dispersion):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    shader=m.node_tree.nodes.get("Principled BSDF")
    need(shader is not None,"Principled shader missing")
    names=[s.name for s in shader.inputs]
    dispersion_socket=shader.inputs.get("Transmission Dispersion Scale")
    need(dispersion_socket is not None,
         "5.3.1 dispersion socket absent; cannot qualify feature")
    dispersion_socket.default_value=dispersion
    shader.inputs["Base Color"].default_value=tuple(color)+(1.,)
    shader.inputs["Transmission Weight"].default_value=1
    shader.inputs["Roughness"].default_value=.06
    shader.inputs["IOR"].default_value=2.4
    shader.inputs["Thin Wall"].default_value=False
    if shader.inputs.get("Transmission Dispersion Abbe Number") is not None:
        shader.inputs["Transmission Dispersion Abbe Number"].default_value=12
    return m,names

def init():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    need(tuple(bpy.app.version[:3])==(5,3,1),
         "official 5.3.1 runtime pin mismatch")
    s=bpy.context.scene
    s.render.engine="CYCLES"
    s.cycles.samples=96
    if hasattr(s.cycles,"use_denoising"):s.cycles.use_denoising=False
    for v in s.view_layers:
        if hasattr(v,"cycles") and hasattr(v.cycles,"use_denoising"):
            v.cycles.use_denoising=False
    s.render.resolution_x=64;s.render.resolution_y=64
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG"
    s.render.film_transparent=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.view_settings.view_transform="Standard"
    cam=bpy.data.cameras.new("Original5.3.1Camera")
    co=bpy.data.objects.new("Original5.3.1Camera",cam)
    bpy.context.collection.objects.link(co)
    co.location=(0,0,3)
    cam.type="ORTHO";cam.ortho_scale=2;s.camera=co
    return s

def api():
    s=init()
    m,names=material("OriginalCandidateMaterial",(.8,.3,.2),.2)
    renderer=["ShaderNodeBsdfGlass","ShaderNodeBsdfPrincipled"]
    result={
      "scope":"original source-safe 5.3.1 feature API, not rendered optical or wearable physics",
      "blender":bpy.app.version_string,
      "version":list(bpy.app.version),
      "dispersion_controls":[x for x in names if "dispersion" in x.lower() or "abbe" in x.lower()],
      "anisotropy_controls":[x for x in names if "anisotrop" in x.lower()],
      "thin_wall_available":"Thin Wall" in names,
      "transmission_available":"Transmission Weight" in names,
      "xpbd_node_registered":hasattr(bpy.types,"GeometryNodeXPBDSolver"),
      "geometry_bundle_registered":hasattr(bpy.types,"GeometryNodeSetGeometryBundle"),
      "usd_gltf_export_operators":[],
      "source_original":True,"admission":"forward_feature_challenger_not_default"
    }
    for op in (bpy.ops.wm.usd_export,bpy.ops.export_scene.gltf):
        try:op.get_rna_type();result["usd_gltf_export_operators"].append(True)
        except Exception:result["usd_gltf_export_operators"].append(False)
    need(result["xpbd_node_registered"] and result["thin_wall_available"] and
         result["transmission_available"] and all(result["usd_gltf_export_operators"]),
         "5.3 challenger missing baseline native capability")
    print("R9_FORWARD_RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    print("R9_FORWARD_RECEIPT_END")

def source_background():
    m=bpy.data.materials.new("OriginalRGBGradient")
    m.use_nodes=True
    n=m.node_tree.nodes;n.clear()
    out=n.new("ShaderNodeOutputMaterial")
    em=n.new("ShaderNodeEmission")
    tex=n.new("ShaderNodeTexChecker")
    tex.inputs["Color1"].default_value=(.85,.1,.07,1.)
    tex.inputs["Color2"].default_value=(.05,.7,.95,1.)
    tex.inputs["Scale"].default_value=8
    m.node_tree.links.new(tex.outputs["Color"],em.inputs["Color"])
    m.node_tree.links.new(em.outputs["Emission"],out.inputs["Surface"])
    return m

def main_render():
    s=init()
    bpy.ops.mesh.primitive_plane_add(size=3,location=(0,0,0))
    background=bpy.context.object
    background.name="OriginalPatternReference"
    background.data.materials.append(source_background())
    # Solid refractive original test body: a zero-thickness plane under a
    # Thin Wall transmission setting cannot demonstrate optical dispersion.
    # This sphere produces optical path-length and Fresnel variation.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,
                                        radius=.58,location=(0,0,.73))
    panel=bpy.context.object
    panel.name="OriginalTransmissiveSolidReference"
    panel["source_original"]=True
    panel["mechanically_present"]=True
    panel.modifiers.new("OriginalCollisionStillExists","COLLISION")
    samples=[]
    frame_pixels=[]
    with tempfile.TemporaryDirectory(prefix="scp-r9-5.3-forward-") as dirname:
        folder=Path(dirname)
        for label,dispersion in [("none",0.),("strong",1.)]:
            panel.data.materials.clear()
            mat,sockets=material("Original_"+label,(1,1,1),dispersion)
            panel.data.materials.append(mat)
            output=folder/(label+".png")
            s.render.filepath=str(output)
            bpy.ops.render.render(write_still=True)
            need(output.exists() and output.stat().st_size>100,"Cycles output missing")
            im=bpy.data.images.load(str(output),check_existing=False)
            try:
                rgba=[float(v) for v in im.pixels[:]]
                pixel=[sum(rgba[4*(64*y+x)+ch] for y in range(28,36)
                           for x in range(28,36))/64 for ch in range(3)]
                image_rgb=[rgba[4*i+c] for i in range(64*64) for c in range(3)]
            finally:bpy.data.images.remove(im)
            need(all(math.isfinite(x) and 0<=x<=1 for x in image_rgb),
                 "bad native image samples")
            need(panel["mechanically_present"] and
                 any(m.type=="COLLISION" for m in panel.modifiers) and
                 len(panel.data.vertices)>100,"optics altered native source geometry")
            frame_pixels.append(image_rgb)
            samples.append({"name":label,"dispersion_scale":dispersion,
                 "rgb":pixel,"sha256":hashlib.sha256(output.read_bytes()).hexdigest(),
                 "image_bytes":output.stat().st_size})
    contrast=math.dist(samples[0]["rgb"],samples[1]["rgb"])
    diffs=[abs(a-b) for a,b in zip(frame_pixels[0],frame_pixels[1])]
    rms=math.sqrt(sum(d*d for d in diffs)/len(diffs))
    changed=sum(x>.01 for x in diffs)
    # This is a true holdout against the prior center-only false-negative.
    # Require meaningful whole-image contrast, not only different PNG bytes.
    need(rms>.002 and changed>50,
         "full-frame solid optical dispersion remains unobserved")
    print("R9_FORWARD_RECEIPT_BEGIN")
    print(json.dumps({"scope":"original forward native 5.3.1 Cycles dispersion 64px optical feature, NOT measured visor material",
      "blender":bpy.app.version_string,"lane":"dispersion",
      "samples":samples,"center_rgb_contrast":contrast,
      "full_frame_rgb_rms":rms,
      "full_frame_channels_changed_gt_0_01":changed,
      "full_frame_max_channel_delta":max(diffs),
      "solid_refractive_source":True,
      "optical_dispersion_effect_observed":rms>.002 and changed>50,
      "source_original":True,"admission":"forward_feature_challenger_not_default"},
      sort_keys=True,allow_nan=False))
    print("R9_FORWARD_RECEIPT_END")

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args)==1 and args[0] in ("api","render"),"lane")
    if args[0]=="api":api()
    else:main_render()
if __name__=="__main__":main()
