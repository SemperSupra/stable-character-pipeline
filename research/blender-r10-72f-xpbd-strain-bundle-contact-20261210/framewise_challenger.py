#!/usr/bin/env python3
"""Source-frozen R9 Blender cloth physics instrumented with held-out
72-frame/density/pin-weight variations. NOT calibrated textile FEM, pressure,
self-contact, or physically identical XPBD versus legacy constitutive laws.
"""
import argparse
import bpy
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

R9_REL = "research/blender-r9-xpbd-hybrid-materials-20261210/native_cloth.py"

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def derived_r9(root,density,pin_weight):
    p=root/R9_REL
    text=p.read_text(encoding="utf-8")
    sha=hashlib.sha256(text.encode("utf-8")).hexdigest()
    changes=[
      ('obj.vertex_groups.new(name="Group").add(pins,1.0,"REPLACE")',
       'obj.vertex_groups.new(name="Group").add(pins,R10_PIN_WEIGHT,"REPLACE")',1),
      ('obj,original,pins=make_grid()','obj,original,pins=make_grid(n=R10_DENSITY)',1),
      ('s.frame_start=1;s.frame_end=32;s.render.fps=24',
       's.frame_start=1;s.frame_end=72;s.render.fps=24',1),
      ('mod.point_cache.frame_end=32','mod.point_cache.frame_end=72',2),
      ('for f in range(1,33):','for f in range(1,73):',1),
      ('if f in (1,8,16,24,32):','if f in (1,12,24,36,48,60,72):',1),
    ]
    patched=text
    for before,after,count in changes:
        need(patched.count(before)==count,
             "R9 source fingerprint mismatch; refused implicit rewrite: "+before)
        patched=patched.replace(before,after)
    ns={"__name__":"r10_frozen_child","R10_DENSITY":density,
        "R10_PIN_WEIGHT":pin_weight}
    exec(compile(patched,str(p),"exec"),ns,ns)
    return ns,sha,[{"old":b,"new":a,"replacements":n} for b,a,n in changes]

def observed_case(ns,solver,collider,density):
    raw=ns["data_coords"]
    trace=[]
    def record(obj):
        points=raw(obj)
        rest=[tuple(v.co) for v in obj.data.vertices]
        need(len(rest)==density*density and len(points)==len(rest),
             "source grid topology unexpectedly changed")
        pin_ids=list(range(density*(density-1),density*density))
        drift=max(math.dist(points[i],rest[i]) for i in pin_ids)
        strained=[]
        for edge in obj.data.edges:
            ia,ib=edge.vertices
            r=math.dist(rest[ia],rest[ib])
            if r>1e-12:
                strained.append(abs(math.dist(points[ia],points[ib])/r-1))
        need(bool(strained),"original mesh structural edge census empty")
        curvature_clearance=[math.dist(point,(0,-.18,.67))-.37 for point in points]
        frame=bpy.context.scene.frame_current
        row={
          "frame":frame,"min_z_m":min(x[2] for x in points),
          "peak_abs_edge_strain":max(strained),
          "mean_abs_edge_strain":statistics.fmean(strained),
          "max_pin_drift_m":drift,
          "min_sphere_vertex_clearance_m":min(curvature_clearance),
          "vertex_inside_sphere_count":sum(x < -1e-5 for x in curvature_clearance)
        }
        for key in ("min_z_m","peak_abs_edge_strain","mean_abs_edge_strain",
                    "max_pin_drift_m","min_sphere_vertex_clearance_m"):
            need(math.isfinite(row[key]),"nonfinite frame metric: "+key)
        trace.append(row)
        return points
    ns["data_coords"]=record
    summary=ns["setup"](solver,collider)
    ns["data_coords"]=raw
    need(len(trace)==72 and [r["frame"] for r in trace]==list(range(1,73)),
         "not all seventy-two native frames were observed")
    need(summary["source_pin_count"]==density,"native source pins did not follow density")
    summary_out={
      "solver":solver,"collider":collider,"n":density,
      "final_min_z_m":trace[-1]["min_z_m"],
      "max_pin_drift_m":max(r["max_pin_drift_m"] for r in trace),
      "peak_structural_abs_strain":max(r["peak_abs_edge_strain"] for r in trace),
      "min_sampled_sphere_vertex_clearance_m":min(r["min_sphere_vertex_clearance_m"] for r in trace),
      "final_inside_sphere_vertices":trace[-1]["vertex_inside_sphere_count"],
      "source_solver_metadata":summary["solver_metadata"],
      "framewise_trace_sha256":hashlib.sha256(
          json.dumps(trace,sort_keys=True,allow_nan=False).encode("utf-8")).hexdigest(),
      "snapshots":[trace[i-1] for i in (1,12,24,36,48,60,72)],
      "observed_frames":len(trace)
    }
    return summary_out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--solver",choices=["xpbd","legacy"],required=True)
    parser.add_argument("--density",type=int,choices=[12,16],required=True)
    parser.add_argument("--pin-weight",type=float,choices=[.5,1.0],required=True)
    need("--" in sys.argv,"Blender script argument boundary missing")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    root=Path(__file__).resolve().parents[2]
    ns,source_sha,changes=derived_r9(root,args.density,args.pin_weight)
    on=observed_case(ns,args.solver,True,args.density)
    off=observed_case(ns,args.solver,False,args.density)
    delta=on["final_min_z_m"]-off["final_min_z_m"]
    need(abs(delta)>.01,"no native collider contrast detected")
    need(on["observed_frames"]==off["observed_frames"]==72,
         "incomplete frame witness")
    if args.pin_weight==1:
        need(on["max_pin_drift_m"]<.05,
             "pinned edge detached far from authored rest source")
    receipt={
      "scope":"original-source 72-frame native legacy/experimental XPBD heldout, not calibrated fabrics or safe fit",
      "blender":bpy.app.version_string,"source_r9_sha256":source_sha,
      "source_variants":changes,
      "solver":args.solver,"density":args.density,
      "pin_weight":args.pin_weight,"collider_effect_final_min_z_m":delta,
      "on":on,"off":off,
      "xpbd_qualified_for_production":False,
      "needs_independent_self_contact_pressure_and_material_qualification":True
    }
    print("R10_FRAMEWISE_RECEIPT_BEGIN")
    print(json.dumps(receipt,sort_keys=True,allow_nan=False))
    print("R10_FRAMEWISE_RECEIPT_END")

if __name__=="__main__":
    main()
