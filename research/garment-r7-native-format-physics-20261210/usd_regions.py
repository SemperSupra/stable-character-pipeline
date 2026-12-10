#!/usr/bin/env python3
"""Original Blender 4.0 USD material/GeomSubset export reimport witness."""
import bpy,hashlib,json,math,re,tempfile
from pathlib import Path
ALPHAS=(0.,.3,.7,1.)
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def mat(i,alpha):
    m=bpy.data.materials.new("OriginalUSDMaterial_"+str(i))
    m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    need(p is not None,"source shader missing")
    p.inputs["Base Color"].default_value=(.24+.12*i,.18,.55,1.)
    p.inputs["Alpha"].default_value=alpha
    m.diffuse_color=(.24+.12*i,.18,.55,alpha)
    m.blend_method="BLEND" if alpha<1 else "OPAQUE"
    return m
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts=[];faces=[]
    for i in range(4):
        offset=len(verts);x=i*1.5
        verts.extend([(x,0,0),(x+1,0,0),(x+1,1,0),(x,1,0)])
        faces.append(tuple(offset+j for j in range(4)))
    me=bpy.data.meshes.new("OriginalUSDRegionMesh")
    me.from_pydata(verts,[],faces);me.update()
    for i,a in enumerate(ALPHAS):me.materials.append(mat(i,a))
    for i,p in enumerate(me.polygons):p.material_index=i
    o=bpy.data.objects.new("OriginalFourRegionUSD",me)
    bpy.context.collection.objects.link(o)
    o["source_class"]="original_synthetic"
    o["material_assignment_authoritative"]="blender_original"
    o.modifiers.new("PhysicsNotPortable","COLLISION")
    with tempfile.TemporaryDirectory(prefix="r7-usd-") as temp:
        path=Path(temp)/"original-material-subsets.usda"
        result=bpy.ops.wm.usd_export(filepath=str(path),export_materials=True,
                                    evaluation_mode="VIEWPORT")
        need("FINISHED" in result and path.stat().st_size>500,"USD export missing")
        data=path.read_bytes()
        need(data.startswith(b"#usda"),"not an ASCII USD")
        text=data.decode("utf-8")
        subsets=len(re.findall(r"def\s+GeomSubset",text))
        bindings=len(re.findall(r"material:binding",text))
        need(subsets>=4 and bindings>=4,"USD per-face subsets/bindings lost")
        need("OriginalUSDMaterial_0" in text and "OriginalUSDMaterial_3" in text,
             "USD original material names lost")
        digest=hashlib.sha256(data).hexdigest()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        imported=bpy.ops.wm.usd_import(filepath=str(path),import_materials=True,import_meshes=True)
        need("FINISHED" in imported,"native USD reimport failed")
        allmesh=[o for o in bpy.data.objects if o.type=="MESH"]
        print("R7_USD_REIMPORT_MESH_NAMES",json.dumps([{"name":o.name,"faces":len(o.data.polygons),"material_slots":len(o.data.materials)} for o in allmesh],sort_keys=True))
        # USD Xform/Mesh naming is importer-specific; accept only the unique
        # exact topology/material source fixture after the independently
        # attested ASCII GeomSubset/binding receipt, never name-only evidence.
        objects=[o for o in allmesh if len(o.data.polygons)==4 and len(o.data.materials)>=4]
        need(len(objects)==1,"USD original four-face/four-material source missing")
        o=objects[0]
        need(len(o.data.polygons)==4,"USD polygon topology changed")
        bound=sorted(set(p.material_index for p in o.data.polygons))
        need(len(bound)==4 and len(o.data.materials)>=4,"USD imported face materials collapsed")
        material_names=[m.name for m in o.data.materials if m is not None]
        need(len(material_names)>=4,"USD imported region materials missing")
        receipt={"lane":"usd","scope":"original native USD material GeomSubset per-face, NOT mechanical physics or optical alpha parity",
                 "blender":bpy.app.version_string,"usd_sha256":digest,"usd_bytes":len(data),
                 "geom_subset_count":subsets,"material_binding_markers":bindings,
                 "source_face_count":4,"imported_face_count":len(o.data.polygons),
                 "imported_material_indices":bound,"imported_material_names":material_names,
                 "source_alpha_only":ALPHAS,"source_original":True}
        print("R7_NATIVE_RECEIPT_BEGIN")
        print(json.dumps(receipt,sort_keys=True,allow_nan=False))
        print("R7_NATIVE_RECEIPT_END")
if __name__=="__main__":main()
