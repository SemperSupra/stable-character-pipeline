#!/usr/bin/env python3
"""Actual native Blender original-synthetic moving skin proxy + elastic sleeve.
Source-reuses exact R3 garment solver (no duplicate). Morphology marker on a
body triangle is evaluated across 72 frames; render visibility is orthogonal
to physically simulated cloth contact. NOT a human, soft tissue or pressure.
"""
import bpy
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

R3_BLOB="fdd960723710a76a6e7451e7a2a6d5c788ce6d3d"

def require(ok,why):
    if not ok: raise RuntimeError(why)

def load_parent():
    p=Path(__file__).resolve().parents[2]/"research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py"
    raw=p.read_bytes()
    source_sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
    require(source_sha==R3_BLOB,"unqualified changes to source R3 body/cloth solver")
    spec=importlib.util.spec_from_file_location("r11_frozen_original_r3",str(p))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod,source_sha

def test_case(r3,n,hidden,collision):
    source_cylinder=r3.cylinder
    source_sampled=r3.sampled
    records=[]
    identity="original-synthetic-morphology-body-A"
    topo="original-R3-cylinder-"+str(n)
    def typed_cylinder(name,*args):
        o,verts,faces=source_cylinder(name,*args)
        if name=="OriginalAnimatedBodyCylinder":
            o.hide_render=hidden
            o["canonical_identity"]=identity
            o["external_skin_proxy"]=True
            o["body_topology_key"]=topo
            o["source_original"]=True
            o["anatomical_registration"]="unqualified_cylindrical_proxy"
        return o,verts,faces
    def sampled(obj):
        coords=source_sampled(obj)
        if obj.name=="OriginalAnimatedBodyCylinder":
            f=bpy.context.scene.frame_current
            require(obj["canonical_identity"]==identity and
                    obj["body_topology_key"]==topo and
                    obj["source_original"],"render/presentation changed canonical body source")
            require(len(coords)==2*n,"source body vertex count changed")
            radius=sum(math.hypot(p[0],p[1]) for p in coords)/len(coords)
            # Original source body has two 16/24-point rings at z ±.5.
            # Bind a synthetic torso region marker to a body quad split into
            # 3 source vertices. Barycentric weights are constant in time.
            bary=(.2,.3,.5)
            ids=(0,1,n+1)
            point=[sum(coords[ids[i]][axis]*bary[i] for i in range(3)) for axis in range(3)]
            theta=2*math.pi/n
            analytic=(radius*(.2+.8*math.cos(theta)),
                      radius*.8*math.sin(theta),0.)
            err=math.dist(point,analytic)
            require(err<5e-7,"animated skin-attached marker detached from original cylinder")
            require(.124<=radius<=.156,"body morph radius drift")
            require(obj.hide_render==hidden,"body render mode mutated by garment simulation")
            records.append(dict(frame=f,radius_m=radius,
                 anchor_world_xyz_m=point,analytic_error_m=err,
                 hidden_from_render=hidden))
        return coords
    try:
        r3.cylinder=typed_cylinder
        r3.sampled=sampled
        receipt=r3.run(n,.14,collision)
    finally:
        r3.cylinder=source_cylinder
        r3.sampled=source_sampled
    require(len(records)==72 and [x["frame"] for x in records]==list(range(1,73)),
            "incomplete body-surface motion witness")
    require(abs(records[0]["radius_m"]-.125)<1e-5 and
            abs(records[35]["radius_m"]-.155)<1e-5 and
            abs(records[71]["radius_m"]-.125)<1e-5,
            "original body morph timeline inconsistent")
    return dict(n=n,hidden=hidden,collision=collision,
      source_identity=identity,source_topology=topo,
      pose_frames=len(records),body_records_at_frames=[records[i-1] for i in (1,18,36,54,72)],
      anchor_max_error_m=max(x["analytic_error_m"] for x in records),
      physical_cloth_free_clearance_frame36_m=receipt["free_clearance_frame36_m"],
      physical_cloth_peak_abs_structural_strain=receipt["max_edge_strain_all_frames"],
      physical_cloth_pin_drift_m=receipt["max_pin_drift_all_frames_m"],
      r3_native_original_receipt=receipt)

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    require(len(args)==1 and args[0] in ("16","24"),"qualifying mesh sample")
    n=int(args[0])
    r3,source_sha=load_parent()
    cases=[test_case(r3,n,False,True),
           test_case(r3,n,True,True),
           test_case(r3,n,True,False)]
    visible,hidden,off=cases
    delta=abs(visible["physical_cloth_free_clearance_frame36_m"]-
              hidden["physical_cloth_free_clearance_frame36_m"])
    strain_delta=abs(visible["physical_cloth_peak_abs_structural_strain"]-
                     hidden["physical_cloth_peak_abs_structural_strain"])
    require(delta<1e-4 and strain_delta<1e-3,
            "render-invisible body changed mechanical cloth response")
    require(hidden["physical_cloth_free_clearance_frame36_m"]>0,
            "collision-on morphology-dependent cloth penetrates skin proxy at expanded frame")
    require(off["physical_cloth_free_clearance_frame36_m"]<0,
            "collision-off negative control did not expose excessive tight fit")
    require(all(x["anchor_max_error_m"]<5e-7 for x in cases),
            "source-surface attachment lost under garment collision")
    result={"scope":"actual Blender5.2.5 original morphology skin-proxy/cloth 72f contact, not real anatomy or soft tissue",
      "blender":bpy.app.version_string,"source_r3_git_blob":source_sha,
      "mesh_resolution":n,"cases":cases,
      "physical_hidden_vs_visible_clearance_difference_m":delta,
      "physical_hidden_vs_visible_strain_difference":strain_delta,
      "skin_mesh_topology_changed":False,
      "real_anatomy_or_physically_calibrated_material_accepted":False}
    print("R11_NATIVE_ANATOMY_GARMENT_RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    print("R11_NATIVE_ANATOMY_GARMENT_RECEIPT_END")

if __name__=="__main__":
    main()
