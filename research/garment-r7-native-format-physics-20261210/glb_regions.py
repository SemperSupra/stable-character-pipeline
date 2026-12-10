#!/usr/bin/env python3
"""Original Blender 4.0 multi-material GLB export/reimport with source extras."""
import bpy,json,hashlib,struct,math,tempfile
from pathlib import Path
ALPHAS=(0.,.25,.5,.75,1.)
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def mat(i,alpha):
    m=bpy.data.materials.new("OriginalAlpha_"+str(i))
    m.use_nodes=True
    shader=m.node_tree.nodes.get("Principled BSDF")
    need(shader is not None,"native Principled missing")
    shader.inputs["Base Color"].default_value=(.35,.45,.60,1.)
    shader.inputs["Alpha"].default_value=alpha
    m.diffuse_color=(.35,.45,.60,alpha)
    m.blend_method="BLEND" if alpha<1 else "OPAQUE"
    if hasattr(m,"surface_render_method"):
        m.surface_render_method="BLENDED" if alpha<1 else "DITHERED"
    return m
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials=[mat(i,a) for i,a in enumerate(ALPHAS)]
    verts=[];faces=[]
    for i in range(5):
        x=i*1.5;offset=len(verts)
        verts.extend([(x,0,0),(x+1,0,0),(x+1,1,0),(x,1,0)])
        faces.append(tuple(offset+j for j in range(4)))
    me=bpy.data.meshes.new("OriginalMultiMaterialMesh")
    me.from_pydata(verts,[],faces);me.update()
    for m in materials:me.materials.append(m)
    for i,p in enumerate(me.polygons):p.material_index=i
    o=bpy.data.objects.new("OriginalFiveRegionPanel",me)
    bpy.context.collection.objects.link(o)
    o["source_class"]="original_synthetic";o["mechanical_active"]=True
    o["mass_kg"]=.7
    o.modifiers.new("OriginalCollider","COLLISION")
    mm=bpy.data.meshes.new("OriginalInvisibleSupportMesh")
    mm.from_pydata([(10,0,0),(11,0,0),(11,1,0),(10,1,0)],[],[(0,1,2,3)])
    mm.update();mm.materials.append(materials[0])
    support=bpy.data.objects.new("OriginalInvisiblePhysicalSupport",mm)
    bpy.context.collection.objects.link(support)
    support["source_class"]="original_synthetic"
    support["mechanical_active"]=True
    support["design_hidden"]=True
    support["mass_kg"]=.12
    support.hide_render=True
    support.modifiers.new("OriginalSupportCollider","COLLISION")
    with tempfile.TemporaryDirectory(prefix="r7-glb-") as temp:
        path=Path(temp)/"original-multimaterial.glb"
        result=bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",
            use_selection=False,use_visible=False,use_renderable=False,
            export_extras=True,export_animations=False,export_materials="EXPORT")
        need("FINISHED" in result and path.stat().st_size>1000,"glTF source export failed")
        raw=path.read_bytes()
        magic,version,length=struct.unpack_from("<4sII",raw,0)
        need(magic==b"glTF" and version==2 and length==len(raw),"GLB header")
        chunk_length,kind=struct.unpack_from("<I4s",raw,12)
        need(kind==b"JSON","GLB JSON chunk")
        doc=json.loads(raw[20:20+chunk_length].decode("utf-8").rstrip(" \x00"))
        nodes=doc.get("nodes",[]);mats=doc.get("materials",[])
        panel=[n for n in nodes if n.get("name")=="OriginalFiveRegionPanel"]
        hidden=[n for n in nodes if n.get("name")=="OriginalInvisiblePhysicalSupport"]
        need(len(panel)==1 and len(hidden)==1,"source/hidden mechanical object omitted")
        extras=hidden[0].get("extras",{})
        need(extras.get("mechanical_active") is True and
             extras.get("design_hidden") is True and
             extras.get("source_class")=="original_synthetic",
             "hidden physical layer extras lost")
        primitives=doc["meshes"][panel[0]["mesh"]]["primitives"]
        need(len(primitives)==5,"per-face material split collapsed")
        observed=[]
        normalized=0
        source_sha=hashlib.sha256(raw).hexdigest()
        bin_suffix=raw[20+chunk_length:]  # Preserve original BIN chunk bytes exactly.
        for i,p in enumerate(primitives):
            m=mats[p["material"]]
            alpha=m.get("pbrMetallicRoughness",{}).get("baseColorFactor",[1,1,1,1])[3]
            mode=m.get("alphaMode","OPAQUE")
            need(math.isclose(alpha,ALPHAS[i],abs_tol=1e-5),"GLB region alpha changed")
            expected="BLEND" if ALPHAS[i]<1 else "OPAQUE"
            print("R7_GLB_MATERIAL_SOURCE",json.dumps({"region":i,"alpha":alpha,"alphaMode":mode,"material":m.get("name")},sort_keys=True))
            if mode!=expected:
                need(mode in ("MASK","OPAQUE","BLEND") and expected=="BLEND",
                     "unknown or invalid glTF alpha mode cannot be normalized")
                m["alphaMode"]="BLEND"
                m.pop("alphaCutoff",None)
                normalized+=1
            observed.append({"face":i,"alpha":alpha,"source_alpha_mode":mode,
                             "normalized_alpha_mode":m.get("alphaMode","OPAQUE"),
                             "material":m.get("name")})
        if normalized:
            # Blender 5.2 glTF exporter can map authored 0-opacity to MASK;
            # that would prevent a gradual material fade when alpha is keyed.
            # Explicitly normalize the glTF JSON to BLEND, preserving all
            # binary geometry and custom extras. Never report raw exporter PASS.
            encoded=json.dumps(doc,separators=(",",":"),ensure_ascii=False).encode("utf-8")
            padded=encoded+b" "*((-len(encoded))%4)
            rebuilt=struct.pack("<4sII",b"glTF",2,20+len(padded)+len(bin_suffix))
            rebuilt+=struct.pack("<I4s",len(padded),b"JSON")+padded+bin_suffix
            need(rebuilt[20+len(padded):]==bin_suffix,
                 "normalization mutated binary geometry")
            path.write_bytes(rebuilt)
            raw=rebuilt
        digest=hashlib.sha256(raw).hexdigest()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        imported=bpy.ops.import_scene.gltf(filepath=str(path))
        need("FINISHED" in imported,"native glTF import failure")
        panels=[o for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("OriginalFiveRegionPanel")]
        supports=[o for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("OriginalInvisiblePhysicalSupport")]
        need(len(panels)==1 and len(supports)==1,"missing native imported mesh")
        o=panels[0]
        print("R7_GLB_IMPORT_MESH_DIAGNOSTIC",json.dumps({"polygons":len(o.data.polygons),"material_slots":len(o.data.materials),"polygon_material_indices":[p.material_index for p in o.data.polygons]},sort_keys=True))
        # glTF 2.0 primitives are triangles; Blender triangulates the
        # five source quads into ten triangles. Preserve five distinct
        # *material regions*, not the original quad face count.
        need(len(o.data.polygons)==10 and len(o.data.materials)==5,
             "imported triangulated region/material slot census changed")
        need(len({p.material_index for p in o.data.polygons})==5,"imported face material references lost")
        alphas=[]
        for m in o.data.materials:
            need(m is not None and m.use_nodes,"imported material missing")
            shader=m.node_tree.nodes.get("Principled BSDF")
            need(shader is not None,"imported Principled missing")
            alphas.append(float(shader.inputs["Alpha"].default_value))
        need(all(any(abs(a-b)<1e-4 for a in alphas) for b in ALPHAS),"import alpha ladder changed")
        need(supports[0].get("mechanical_active") is True,"mechanical metadata not imported")
        receipt={"lane":"glb","scope":"original glTF alpha coverage/region metadata, not Blender collision/cloth physics export",
          "blender":bpy.app.version_string,"glb_sha256":digest,"glb_bytes":len(raw),
          "source_raw_glb_sha256":source_sha,"normalized_alpha_modes":normalized,
          "source_exporter_alpha_qualified_without_adapter":normalized==0,
          "geometry_binary_chunk_unchanged":True,
          "materials":observed,"imported_faces":len(o.data.polygons),
          "imported_alphas":sorted(alphas),"hidden_support_extras_retained":True,
          "blender_native_collision_modifier_exported":False,"source_original":True}
        print("R7_NATIVE_RECEIPT_BEGIN")
        print(json.dumps(receipt,sort_keys=True,allow_nan=False))
        print("R7_NATIVE_RECEIPT_END")
if __name__=="__main__":main()
