#!/usr/bin/env python3
"""Original-only Blender R6: continuous alpha, plus material-region/assembly custody.
Visible rendering != physical material transmission or removal. Native blender
structural tests are not fitted garments, armor, or certified pressure suits.
"""
import bpy
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

def need(ok,message):
    if not ok:
        raise RuntimeError(message)

def material(name,color,opacity=None):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nd=m.node_tree.nodes
    nd.clear()
    out=nd.new("ShaderNodeOutputMaterial")
    em=nd.new("ShaderNodeEmission")
    em.inputs["Color"].default_value=tuple(color)+(1.0,)
    em.inputs["Strength"].default_value=1.
    if opacity is None:
        m.node_tree.links.new(em.outputs["Emission"],out.inputs["Surface"])
        return m
    tr=nd.new("ShaderNodeBsdfTransparent")
    mix=nd.new("ShaderNodeMixShader")
    mix.inputs[0].default_value=opacity
    m.node_tree.links.new(tr.outputs["BSDF"],mix.inputs[1])
    m.node_tree.links.new(em.outputs["Emission"],mix.inputs[2])
    m.node_tree.links.new(mix.outputs[0],out.inputs["Surface"])
    m["authored_opacity"]=opacity
    m["physical_transmission_unqualified"]=True
    return m

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES"
    s.cycles.samples=96
    if hasattr(s.cycles,"use_denoising"):
        s.cycles.use_denoising=False
    for layer in s.view_layers:
        if hasattr(layer,"cycles") and hasattr(layer.cycles,"use_denoising"):
            layer.cycles.use_denoising=False
    s.render.resolution_x=64;s.render.resolution_y=64
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGBA"
    s.render.film_transparent=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.view_settings.view_transform="Standard"
    cam=bpy.data.cameras.new("OriginalOrthoCamera")
    co=bpy.data.objects.new("OriginalOrthoCamera",cam)
    bpy.context.collection.objects.link(co)
    co.location=(0,0,3)
    cam.type="ORTHO";cam.ortho_scale=2
    s.camera=co
    return s

def create_plane(name,size,z,mat):
    bpy.ops.mesh.primitive_plane_add(size=size,location=(0,0,z))
    obj=bpy.context.object
    obj.name=name
    obj.data.materials.append(mat)
    return obj

def pixels(path):
    img=bpy.data.images.load(str(path),check_existing=False)
    try:
        # Average 5x5 central pixels to avoid over-interpreting one stochastic
        # transparent ray. Blender image buffer uses float linear channels.
        rgb=[]
        for ch in range(3):
            values=[float(img.pixels[4*(y*64+x)+ch]) for y in range(30,35) for x in range(30,35)]
            rgb.append(sum(values)/len(values))
        need(all(math.isfinite(x) and 0<=x<=1 for x in rgb),"bad native pixels")
        return rgb
    finally:
        bpy.data.images.remove(img)

def optical():
    s=clean_scene()
    create_plane("OriginalBackground",4,0,material("SyntheticGreen",(.06,.68,.12)))
    front=create_plane("OriginalWearablePanel",1.3,.2,material("OriginalRed",(1,.02,.02)))
    front.modifiers.new("RetainedMechanicalCollider","COLLISION")
    front["mechanically_active"]=True
    front["source_class"]="original_synthetic"
    front["mass_kg"]=.25
    with tempfile.TemporaryDirectory(prefix="r6-opacity-") as path:
        root=Path(path);shots=[]
        for label,alpha in [("background",None),("alpha_0",0.),("alpha_025",.25),("alpha_05",.5),("alpha_075",.75),("alpha_1",1.)]:
            front.hide_render=(alpha is None)
            front.data.materials.clear()
            front.data.materials.append(material("Opacity_"+label,(1,.02,.02),1 if alpha is None else alpha))
            output=root/(label+".png")
            s.render.filepath=str(output)
            bpy.ops.render.render(write_still=True)
            need(output.exists() and output.stat().st_size>100,"native png missing")
            need(len(front.data.vertices)==4 and len(front.data.polygons)==1 and
                 any(m.type=="COLLISION" for m in front.modifiers) and
                 front["mechanically_active"] and front["mass_kg"]==.25,
                 "display alpha removed physical geometry")
            shots.append({"name":label,"alpha":alpha,"rgb":pixels(output),
              "sha256":hashlib.sha256(output.read_bytes()).hexdigest()})
    bg=shots[0]["rgb"]
    dist=lambda xs:math.dist(xs,bg)
    distances=[dist(s["rgb"]) for s in shots[1:]]
    need(distances[0]<.025,"zero opacity differs from background")
    need(distances[-1]>.40,"opaque state failed")
    # Deterministic upper-level monotonicity tolerance for physically rendered
    # low-res Cycles transparency, not a linear-light transmission calibration.
    need(all(distances[i]<=distances[i+1]+.06 for i in range(len(distances)-1)),
        "opacity ladder not monotone beyond anti-aliasing noise")
    need(distances[2]>distances[1]+.02 and distances[3]>distances[2]+.02,
        "distinct midrange optical control levels collapsed")
    print("R6_NATIVE_RECEIPT_BEGIN")
    print(json.dumps({"lane":"opacity","blender":bpy.app.version_string,
      "scope":"original native Cycles RGB alpha compositor, NOT optical transmission or garment physics",
      "shots":shots,"distance_from_background":distances,
      "still_physical":True,"opacity_controls":[0,.25,.5,.75,1]},sort_keys=True,allow_nan=False))
    print("R6_NATIVE_RECEIPT_END")

def assembly():
    s=clean_scene()
    # Visually simple original blocks, NOT human-fitted suit geometry or a
    # pressure/thermal containment test. Names/role + material ID are truth.
    parts=[
      ("pressure_bladder","space","membrane",.4,.15),
      ("restraint","space","woven",0,.45),
      ("thermal","space","insulation",.9,.25),
      ("outer_cover","space","woven",1,.7),
      ("visor","space","rigid",.15,.35),
      ("soft_underlay","armor","soft",.5,.4),
      ("rigid_plate","armor","rigid",1,1.3),
      ("costume_panel","costume","soft",.7,.3),
      ("hidden_guide","costume","elastic",0,.1),
      ("costume_trim","costume","rigid",1,.15),
    ]
    need(len({p[0] for p in parts})==len(parts),"duplicate role source")
    for idx,(role,assembly_id,mechanic,alpha,mass) in enumerate(parts):
        m=material("OriginalMaterial_"+role,(.1+.08*(idx%7),.2,.65),alpha)
        bpy.ops.mesh.primitive_cube_add(size=.18,location=((idx%5)*.24,(idx//5)*.24,.5))
        obj=bpy.context.object;obj.name="OriginalPart_"+role
        obj.data.materials.append(m)
        obj.modifiers.new("OriginalCollider","COLLISION")
        obj["assembly"]=assembly_id
        obj["role"]=role
        obj["material_id"]=m.name
        obj["mechanical_kind"]=mechanic
        obj["mass_kg"]=mass
        obj["source_class"]="original_synthetic"
        obj["authoring_visibility"]="hidden" if role in ("hidden_guide","restraint") else "shown"
        obj.hide_render=role in ("hidden_guide","restraint")
    with tempfile.TemporaryDirectory(prefix="r6-wearable-") as d:
        path=Path(d)/"original_wearable_assembly.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        need(path.exists() and path.stat().st_size>1000,"native blend save missing")
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        size=path.stat().st_size
        bpy.ops.wm.open_mainfile(filepath=str(path))
    receipts=[]
    for role,assembly_id,mechanic,alpha,mass in parts:
        obj=bpy.data.objects.get("OriginalPart_"+role)
        need(obj is not None and obj.type=="MESH" and len(obj.data.vertices)==8,
             "native assembly geometry lost on reopen")
        need(obj["role"]==role and obj["assembly"]==assembly_id and
             obj["mechanical_kind"]==mechanic and obj["mass_kg"]==mass,
             "native assembly lost physical properties")
        need(any(mod.type=="COLLISION" for mod in obj.modifiers),
             "invisible region lost physics collision modifier")
        need(obj.hide_render==(role in ("hidden_guide","restraint")),
             "invisible guide now accidentally visible")
        mat=obj.data.materials[0]
        need(mat is not None and obj["material_id"]==mat.name and
             math.isclose(mat["authored_opacity"],alpha,abs_tol=1e-12),
             "material region opacity changed on save/reopen")
        receipts.append({"role":role,"assembly":assembly_id,"material":mat.name,
          "authored_opacity":alpha,"hide_render":bool(obj.hide_render),"physical_mass_kg":mass})
    need(len(receipts)==10 and len(set(p["material"] for p in receipts))==10,
         "multi-material binding collapsed")
    print("R6_NATIVE_RECEIPT_BEGIN")
    print(json.dumps({"lane":"assembly","blender":bpy.app.version_string,
      "scope":"original native Blender source material binding/visibility/save-reopen only, NOT physical suit or armor",
      "blend_sha256":digest,"blend_bytes":size,"reopened_parts":receipts,
      "material_instances":10,"mechanically_retained_hidden_roles":["restraint","hidden_guide"]},
      sort_keys=True,allow_nan=False))
    print("R6_NATIVE_RECEIPT_END")

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args)==1 and args[0] in ("opacity","assembly"),"lane")
    if args[0]=="opacity":optical()
    else:assembly()

if __name__=="__main__":main()
