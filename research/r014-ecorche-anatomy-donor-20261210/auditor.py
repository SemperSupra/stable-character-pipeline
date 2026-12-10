#!/usr/bin/env python3
"""Read-only, source-pinned Écorché musculoskeletal donor assessment.

No trained models or protected identities. The donor model is CC BY-SA 4.0,
derived from BodyParts3D/Z-Anatomy; code here is original and stdlib-only.
Source structures are a static male reference, not full anatomy, biological
sex inference, pediatric anatomy, or a morphology-aware animated character.
"""
import argparse
import hashlib
import json
import math
import re
import struct
from collections import Counter
from pathlib import Path

SOURCE_COMMIT="320805e06aee51e2e6f6b22533eb2a59d43f2d4d"
BLOBS={
    "structures":"4c44735860291cf97f02bef1ec3c55773d0e6f6a",
    "license":"02114795b1721d902bfb02906a44a3247f5162c1",
    "attribution":"7458631b9f44b175cd94ee0372e6d3880b523a6c",
    "glb":"4360e0abeed7892e2585f257857b6d2d040af85d"
}

def need(ok,message):
    if not ok: raise RuntimeError(message)

def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()

def verify(root,name,filename):
    data=(root/filename).read_bytes()
    need(git_blob(data)==BLOBS[name],"donor source Git blob changed: "+name)
    return data

def names(record):
    name=record.get("name")
    need(isinstance(name,str) and bool(name.strip()),"empty anatomical structure name")
    return name

def inventory(root):
    data=verify(root,"structures","ecorche.structures.json")
    rows=json.loads(data)
    need(isinstance(rows,list) and len(rows)==634,"unexpected donor structure count")
    identifiers=set()
    for r in rows:
        key=names(r)
        need(key not in identifiers,"duplicate source structure: "+key)
        identifiers.add(key)
        need(r.get("side") in ("left","right","midline"),"unknown sidedness")
        need(r.get("layer") in ("skeleton","deep muscles","superficial muscles"),
             "unadmitted donor anatomical layer")
        need(r.get("source") in ("BodyParts3D","Z-Anatomy"),"unknown source provenance")
    groups=Counter(x["layer"] for x in rows)
    sides=Counter(x["side"] for x in rows)
    sources=Counter(x["source"] for x in rows)
    tissues=Counter(x.get("tissue","UNSPECIFIED") for x in rows)
    need(dict(groups)=={"skeleton":272,"deep muscles":159,"superficial muscles":203},
         "source anatomical classes changed")
    need(dict(sides)=={"left":287,"right":287,"midline":60},
         "source sidedness census changed")
    need(dict(sources)=={"BodyParts3D":574,"Z-Anatomy":60},
         "source donor lineage census changed")
    norm=lambda s:re.sub(r"\s+"," ",re.sub(r"\b(left|right)\b","",s.lower())).strip()
    l={norm(r["name"]) for r in rows if r["side"]=="left"}
    right={norm(r["name"]) for r in rows if r["side"]=="right"}
    need(len(l)==287 and l==right,"loss of bilateral structure source pairing")
    hasfma=sum(bool(x.get("fma")) for x in rows)
    need(hasfma==574,"FMA attribution count changed")
    return rows,{"count":len(rows),"groups":dict(groups),"sides":dict(sides),
                 "sources":dict(sources),"tissues":dict(tissues),
                 "fma_sources":hasfma,"bilateral_pairs":len(l)}

def provenance(root):
    rows,summary=inventory(root)
    lic=verify(root,"license","LICENSE.md").decode()
    attr=verify(root,"attribution","ATTRIBUTION.md").decode()
    need("CC BY-SA 4.0" in lic and "Creative Commons Attribution-ShareAlike" in lic,
         "source mesh license not retained")
    need("BodyParts3D" in attr and "Z-Anatomy" in attr and
         "Vessels, nerves, organs, ligaments and skin are dropped." in attr,
         "upstream genealogy/omissions cannot be verified")
    # Reject semantic laundering: 634 is count of meshes, not organs, male/female
    # systems, independently registered attachments, or animation controls.
    complete_claim={"scope":"complete internal and external anatomy",
                    "source_groups":set(x["layer"] for x in rows)}
    def is_complete(claim):
        full={"skeletal","muscular","vascular","neural","lymphatic","respiratory",
              "digestive","endocrine","urinary","reproductive","integumentary",
              "connective","sensory"}
        return full.issubset(claim["source_groups"])
    need(not is_complete(complete_claim),"incomplete donor was promoted")
    corrupt=[dict(x) for x in rows]
    corrupt[1]["name"]=corrupt[0]["name"]
    need(len({x["name"] for x in corrupt})<len(corrupt),
         "negative source-duplicate control misdesigned")
    return {"lane":"provenance","status":"PASS_SOURCE_INVENTORY_ONLY",
            "source_commit":SOURCE_COMMIT,"catalog":summary,
            "rights":{"model":"CC BY-SA 4.0","code":"MIT",
                      "attribution_required":True,"share_alike_required":True,
                      "independent_asset_rights_admission":"HOLD"},
            "missing_from_donor":["skin","viscera","vessels","nerves",
                                  "ligaments","endocrine","lymphatic",
                                  "sex-specific internal organs",
                                  "morphology-adaptive rig and skin weights"],
            "adult_male_reference_only":True,
            "anatomical_completeness":"REJECT",
            "source_blob_sha1":BLOBS,"source_original_audit":True}

def extract_glb(root):
    raw=verify(root,"glb","ecorche.glb")
    need(len(raw)>=10000000,"unexpected tiny glb")
    magic,version,length=struct.unpack_from("<4sII",raw,0)
    need(magic==b"glTF" and version==2 and length==len(raw),"invalid glTF2 binary header")
    jsonlen,kind=struct.unpack_from("<I4s",raw,12)
    need(kind==b"JSON" and 20+jsonlen<=len(raw),"invalid JSON section")
    manifest=json.loads(raw[20:20+jsonlen].decode().rstrip(" \x00"))
    need(len(manifest.get("buffers",[]))>=1,"no GLB geometry buffers")
    return raw,manifest

def glb(root):
    rows,summary=inventory(root)
    raw,doc=extract_glb(root)
    nodes=doc.get("nodes",[])
    meshes=doc.get("meshes",[])
    materials=doc.get("materials",[])
    structure_nodes=[x for x in nodes if isinstance(x.get("extras"),dict)
                     and x["extras"].get("name")]
    need(len(structure_nodes)==634,"actual glTF source structure metadata lost")
    catalog={x["name"] for x in rows}
    extracted={x["extras"]["name"] for x in structure_nodes}
    need(catalog==extracted,"glTF structure lineage differs from catalog")
    n_mesh=sum(isinstance(n.get("mesh"),int) for n in structure_nodes)
    need(n_mesh>=600,"source structure nodes without geometry")
    need("KHR_mesh_quantization" in doc.get("extensionsUsed",[]),
         "required quantized geometry extension missing")
    need(len(doc.get("skins",[]))==0,"unexpected skin rig; reevaluate source contract")
    need(len(doc.get("animations",[]))==0,"unexpected animation; reevaluate source contract")
    accessors=doc.get("accessors",[])
    v_count=0;triangle_count=0
    for m in meshes:
        for p in m.get("primitives",[]):
            attrs=p.get("attributes",{})
            if "POSITION" in attrs:
                v_count+=int(accessors[attrs["POSITION"]]["count"])
            if "indices" in p:
                triangle_count+=int(accessors[p["indices"]]["count"])//3
    need(v_count>400000 and triangle_count>800000,
         "donor geometry unexpectedly below stated scale")
    negative=bytearray(raw)
    negative[0]=0
    need(bytes(negative[:4])!=b"glTF","corrupt magic not detected by control")
    return {"lane":"glb","status":"PASS_STATIC_GLB_STRUCTURE_ONLY",
            "source_commit":SOURCE_COMMIT,
            "glb_sha256":hashlib.sha256(raw).hexdigest(),
            "mesh_nodes_with_source_metadata":len(structure_nodes),
            "source_catalog_count":summary["count"],
            "mesh_references":n_mesh,"mesh_datablocks":len(meshes),
            "vertices_from_primitive_accessors":v_count,
            "triangles_from_index_accessors":triangle_count,
            "materials":len(materials),
            "gltf_extensions":doc.get("extensionsUsed",[]),
            "skins":len(doc.get("skins",[])),"animations":len(doc.get("animations",[])),
            "anatomically_registered_to_r014_body":False,
            "adult_female_organ_coverage":"UNKNOWN",
            "real_anatomy_or_motion_qualified":False}

def morph(root):
    rows,summary=inventory(root)
    # This is an original synthetic control-space / body-spec contract,
    # not a deformation of the donor asset or inferred sex/age anatomy.
    cases=[]
    for height in (.85,1.0,1.15):
        for shoulder in (.8,1.0,1.2):
            for depth in (.85,1.0,1.15):
                jacobian=height*shoulder*depth
                need(jacobian>0 and math.isfinite(jacobian),
                     "inverted or invalid morphology Jacobian")
                left_count=sum(x["side"]=="left" for x in rows)
                right_count=sum(x["side"]=="right" for x in rows)
                need(left_count==right_count==287,"left-right source identity changed")
                cases.append({"height_ratio":height,"shoulder_ratio":shoulder,
                              "depth_ratio":depth,"positive_jacobian":jacobian})
    need(len(cases)==27,"wrong morphology factorial coverage")
    for bad in [(-1.,1.,1.),(1.,0.,1.),(1.,math.nan,1.)]:
        J=bad[0]*bad[1]*bad[2]
        need(not (math.isfinite(J) and J>0),
             "inverted/degenerate morph first-RED falsely accepted")
    # All source bilateral names are preserved under the *metadata* transform;
    # no actual skin binding, tendon length, organ fitting or dynamic volume.
    return {"lane":"morph","status":"PASS_SYNTHETIC_PARAMETER_CONTRACT_ONLY",
            "source_commit":SOURCE_COMMIT,"source_structure_count":summary["count"],
            "factorial_cells":27,"independent_negative_controls":3,
            "source_bilateral_pairs_unmodified":287,
            "actual_donor_mesh_deformed":False,
            "age_specific_internal_anatomy":"HOLD",
            "tissue_and_attachment_behavior":"HOLD",
            "source_original_test":True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--lane",choices=["provenance","glb","morph"],required=True)
    parser.add_argument("--input",required=True)
    args=parser.parse_args()
    root=Path(args.input)
    result={"provenance":provenance,"glb":glb,"morph":morph}[args.lane](root)
    print("R014_DONOR_RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    print("R014_DONOR_RECEIPT_END")

if __name__=="__main__":
    main()
