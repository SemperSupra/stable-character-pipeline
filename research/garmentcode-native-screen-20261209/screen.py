#!/usr/bin/env python3
"""Native upstream GarmentCode panel primitives; fictional measurement proxies only."""
import hashlib, importlib.metadata as md, json, math, sys
from pathlib import Path
import pygarment as pg

def check(ok,why):
    if not ok:
        raise RuntimeError(why)
def finite_positive(x):
    return math.isfinite(x) and x>0
def native_panel(name,vertices):
    p=pg.Panel(name)
    p.edges=pg.EdgeSeqFactory.from_verts(*[list(v) for v in vertices],loop=True)
    return p
def oracle(vertices):
    return (abs(sum(vertices[i][0]*vertices[(i+1)%len(vertices)][1]-
                    vertices[(i+1)%len(vertices)][0]*vertices[i][1]
                    for i in range(len(vertices))))/2,
            [math.dist(vertices[i],vertices[(i+1)%len(vertices)]) for i in range(len(vertices))])
def pattern_case(waist,hem,height,ease):
    # Two equal fictional fabric panels; width in centimetres, no human body mesh.
    check(all(finite_positive(x) for x in (waist,hem,height)) and math.isfinite(ease) and ease>=0,"invalid dimensions")
    w=(waist+ease)/2
    b=(hem+ease)/2
    inset=(b-w)/2
    vertices=[[0.,0.],[b,0.],[b-inset,height],[inset,height]]
    p=native_panel("front",vertices)
    q=native_panel("back",vertices)
    area_expected=(w+b)*height/2
    seam_expected=math.hypot(inset,height)
    check(p.edges.isLoop() and p.edges.isChained() and q.edges.isLoop(),"native loop not closed")
    check(not p.is_self_intersecting() and not q.is_self_intersecting(),"valid panel intersects")
    parts=[]
    for panel in (p,q):
        lengths=list(map(float,panel.edges.lengths()))
        spec=panel.assembly().pattern["panels"][panel.name]
        v=spec["vertices"]
        check(len(v)==4 and len(spec["edges"])==4,"assembly census")
        check([edge["endpoints"] for edge in spec["edges"]]==[[0,1],[1,2],[2,3],[3,0]],"assembled topology")
        area,assembled_lengths=oracle(v)
        errors=[abs(area-area_expected),abs(lengths[0]-b),abs(lengths[2]-w),
                abs(lengths[1]-seam_expected),abs(lengths[3]-seam_expected),
                max(abs(a-bb) for a,bb in zip(lengths,assembled_lengths))]
        check(max(errors)<1e-8,"native vs independent analytic geometry")
        parts.append({"area_cm2":area,"edges_cm":lengths,"max_absolute_numeric_residual":max(errors)})
    check(abs(parts[0]["edges_cm"][1]-parts[1]["edges_cm"][3])<1e-8,"paired seam mismatch")
    return {"waist_proxy_cm":waist,"hem_proxy_cm":hem,"height_cm":height,"total_ease_cm":ease,"panels":parts}
def main():
    source=Path(sys.argv[1]).resolve()
    check(Path(pg.__file__).resolve().is_relative_to(source),"wrong upstream import")
    cases=[pattern_case(w,h,length,e) for w,h in ((60.,90.),(85.,105.),(110.,110.))
           for length in (30.,60.) for e in (0.,8.,16.)]
    bow=native_panel("bow_tie",[[0,0],[40,30],[0,30],[40,0]])
    check(bow.is_self_intersecting(),"crossed-panel adverse control missed")
    try:
        pg.Edge([0,0],[0,0])
    except AssertionError:
        zero_edge=True
    else:
        zero_edge=False
    check(zero_edge,"zero edge adverse control missed")
    try:
        pattern_case(float("nan"),90,30,0)
    except RuntimeError:
        bad_input=True
    else:
        bad_input=False
    check(bad_input,"nonfinite input adverse control missed")
    deps=sorted((d.metadata.get("Name"),d.version,d.metadata.get("License-Expression") or
                 (d.metadata.get("License") or "").partition("\n")[0] or "UNKNOWN") for d in md.distributions(path=["/deps"]))
    print("RECEIPT_BEGIN")
    print(json.dumps({"scope":"actual upstream Panel/EdgeSeqFactory assembly, not body fit or simulation",
      "donor":"d449629979028123a5c4dc9e732a2ec19b7fce31","python":sys.version,"case_count":len(cases),"panel_count":2*len(cases),
      "max_numeric_residual":max(p["max_absolute_numeric_residual"] for c in cases for p in c["panels"]),
      "controls":{"bow_tie_detected":True,"zero_edge_rejected":zero_edge,"nonfinite_wrapper_rejected":bad_input},
      "dependencies":deps,"cases":cases},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":
    main()
