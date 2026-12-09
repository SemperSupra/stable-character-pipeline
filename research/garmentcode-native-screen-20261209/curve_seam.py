#!/usr/bin/env python3
"""Native GarmentCode geometry and seam-interface controls; original inputs only."""
import json, math, sys
from pathlib import Path
import pygarment as pg
from pygarment.garmentcode.connector import StitchingRule

def require(ok, label):
    if not ok:
        raise RuntimeError(label)
def near(a,b,tol=1e-7):
    return math.isfinite(float(a)) and abs(float(a)-float(b))<=tol*max(1.,abs(float(b)))
def arc_case(chord,deg,right):
    theta=math.radians(deg)
    edge=pg.CircleEdgeFactory.from_points_angle([0.,0.],[float(chord),0.],theta,right=right)
    radius=chord/(2*math.sin(theta/2))
    exact=radius*theta
    sag=radius*(1-math.cos(theta/2))
    mid=list(edge.midpoint())
    length=float(edge.length())
    require(near(length,exact),"analytic arc length")
    require(near(mid[0],chord/2) and near(mid[1],(-1 if right else 1)*sag),"analytic sagittal point")
    _,props=edge.assembly()
    require(props["curvature"]["type"]=="circle","native curvature serialization")
    subs=edge.subdivide_len([.25,.5,.25])
    lengths=list(map(float,subs.lengths()))
    require(len(lengths)==3 and subs.isChained(),"arc subdivision continuity")
    require(all(near(x,exact*f) for x,f in zip(lengths,[.25,.5,.25])),"arc subdivision length")
    edge.reverse()
    require(near(edge.length(),exact) and math.dist(edge.midpoint(),mid)<1e-6,"arc reversal invariance")
    return {"chord_cm":chord,"angle_deg":deg,"right":right,"arc_cm":length,"expected_cm":exact,
            "arc_error_cm":abs(length-exact),"chord_mutant_error_cm":abs(chord-exact),
            "subdivision_error_cm":max(abs(x-exact*f) for x,f in zip(lengths,[.25,.5,.25]))}
def rectangle(name,w,split=None):
    verts=[[0.,0.]]+([[w*split,0.]] if split is not None else [])+[[w,0.],[w,20.],[0.,20.]]
    p=pg.Panel(name)
    p.edges=pg.EdgeSeqFactory.from_verts(*verts,loop=True)
    return p
def projected_gap(a,b):
    return abs(sum(map(float,a.projecting_lengths()))-sum(map(float,b.projecting_lengths())))
def seam_case(width,fraction,gather):
    p=rectangle("front",width)
    q=rectangle("back",width*gather,fraction)
    a=pg.Interface(p,p.edges[0])
    b=pg.Interface(q,q.edges[:2],ruffle=gather)
    rule=StitchingRule(a,b)
    require(rule.isMatching(),"native fractional match")
    require(len(a.edges)==2 and len(b.edges)==2,"one-to-two split census")
    require(p.edges.isLoop() and p.edges.isChained() and q.edges.isLoop(),"panel continuity")
    ae=list(map(float,a.projecting_lengths())); be=list(map(float,b.projecting_lengths()))
    expected=[width*fraction,width*(1-fraction)]
    require(all(near(x,y) for x,y in zip(ae,expected)) and all(near(x,y) for x,y in zip(be,expected)),"independent projected lengths")
    pp=p.assembly().pattern["panels"]["front"]
    qp=q.assembly().pattern["panels"]["back"]
    pairs=rule.assembly()
    require(len(pairs)==2,"stitch count")
    ids=set()
    for pair in pairs:
        require(len(pair)==2 and pair[0]["panel"]=="front" and pair[1]["panel"]=="back","stitch panel scope")
        i,j=pair[0]["edge"],pair[1]["edge"]
        require(0<=i<len(pp["edges"]) and 0<=j<len(qp["edges"]),"stitch geometry reference")
        ids.add((i,j))
    require(ids=={(0,0),(1,1)},"unique intended edge pair correspondence")
    return {"width_cm":width,"split":fraction,"gather":gather,"projected_gap_cm":projected_gap(a,b),
            "projected_error_cm":max(abs(x-y) for x,y in zip(ae+be,expected+expected)),"pairs":len(pairs)}
def main():
    source=Path(sys.argv[1]).resolve(); lane=sys.argv[2]
    require(Path(pg.__file__).resolve().is_relative_to(source),"wrong upstream import")
    if lane=="curve":
        cases=[arc_case(c,a,r) for c in (5.,20.,40.) for a in (30,90,150,210) for r in (False,True)]
        require(all(c["chord_mutant_error_cm"]>1e-3 for c in cases),"chord-as-arc adverse control")
        try:
            pg.CircleEdgeFactory.from_rad_length(3.,2*math.pi*3.+1.)
        except ValueError:
            invalid=True
        else:
            invalid=False
        require(invalid,"overfull arc rejected")
        summary={"cells":len(cases),"max_arc_error_cm":max(c["arc_error_cm"] for c in cases),
          "max_subdivision_error_cm":max(c["subdivision_error_cm"] for c in cases),
          "max_chord_mutant_error_cm":max(c["chord_mutant_error_cm"] for c in cases),
          "overfull_arc_rejected":invalid}
    elif lane=="seam":
        cases=[seam_case(w,f,g) for w in (20.,40.,60.) for f in (.25,.5,.75) for g in (1.,1.25)]
        negatives=[]
        for w in (20.,40.,60.):
            p=rectangle("left",w);q=rectangle("right",w*1.2)
            a=pg.Interface(p,p.edges[0]);b=pg.Interface(q,q.edges[0])
            native=StitchingRule(a,b).isMatching()
            gap=projected_gap(a,b)
            require(bool(native) and gap>0.1,"fraction-only adverse witness")
            negatives.append({"width_cm":w,"native_fraction_match":bool(native),"absolute_projected_gap_cm":gap,"absolute_oracle_reject":True})
        summary={"cells":len(cases),"max_projected_gap_cm":max(c["projected_gap_cm"] for c in cases),
          "max_projected_error_cm":max(c["projected_error_cm"] for c in cases),
          "stitch_pairs":sum(c["pairs"] for c in cases),"negative_controls":negatives}
    else:
        raise ValueError("lane")
    print("RECEIPT_BEGIN")
    print(json.dumps({"lane":lane,"summary":summary,"cases":cases,"scope":"native original 2D primitives, not body fit or simulated sewing"},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":
    main()
