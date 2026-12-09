#!/usr/bin/env python3
"""Native joint sewing/gravity/contact experiment on original panels and analytic colliders."""
import math,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from screen import fresh,mesh_object,cloth,eval_points,structural_edges,observe,need
from pinned_sew import fixture,validate_pair

R=.08;Z=.165;Y=.65;PLANE=.225;FRAMES=60;SIDES=64
def collider(lane):
    if lane=="plane":
        v=[(-1,-1,PLANE),(1,-1,PLANE),(1,1,PLANE),(-1,1,PLANE)]
        faces=[(0,1,2,3)]
    elif lane=="cylinder":
        v=[(R*math.cos(2*math.pi*i/SIDES),y,Z+R*math.sin(2*math.pi*i/SIDES)) for y in (-Y,Y) for i in range(SIDES)]
        faces=[(i,i+SIDES,(i+1)%SIDES+SIDES,(i+1)%SIDES) for i in range(SIDES)]
        faces.extend([tuple(range(SIDES)),tuple(reversed(range(SIDES,2*SIDES)))])
    else:raise ValueError("lane")
    o=mesh_object("OriginalAnalyticProxy",v,faces)
    o.modifiers.new("NativeCollider","COLLISION")
    if o.collision:o.collision.thickness_outer=.004
    o.select_set(False)

def segment_distance(a,b):
    d=(b[0]-a[0],b[1]-a[1]);q=d[0]**2+d[1]**2
    t=max(0.,min(1.,-(a[0]*d[0]+a[1]*d[1])/q)) if q>0 else 0.
    return math.hypot(a[0]+t*d[0],a[1]+t*d[1])
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def triangle_distance(a,b,c):
    orient=cross((b[0]-a[0],b[1]-a[1]),(c[0]-a[0],c[1]-a[1]))
    s=(cross(a,b),cross(b,c),cross(c,a))
    if abs(orient)>1e-14 and (all(x>=0 for x in s) or all(x<=0 for x in s)):return 0.
    return min(segment_distance(a,b),segment_distance(b,c),segment_distance(c,a))
def clearance(p,f,lane):
    if lane=="plane":
        d=min(x[2]-PLANE for x in p);return d,d
    need(max(abs(x[1]) for x in p)<Y-1e-6,"cylinder axial extent exceeded")
    q=[(x[0],x[2]-Z) for x in p]
    vertex=min(math.hypot(*x) for x in q)-R
    surface=min(triangle_distance(*(q[i] for i in face)) for face in f)-R
    need(surface<=vertex+1e-10,"surface oracle inconsistency")
    return vertex,surface
def controls():
    # All vertices outside, but linear triangle interior intersects the axis.
    p=[(-2*R,0,Z),(2*R,0,Z),(0,.1,Z+2*R)]
    v,s=clearance(p,[(0,1,2)],"cylinder")
    need(v>0 and abs(s+R)<1e-12,"vertex-only false clearance control")
    need(abs(triangle_distance((2,0),(2,1),(3,0))-2)<1e-12,"known triangle distance")
    need(abs(triangle_distance((2,0),(3,0),(4,0))-2)<1e-12,"degenerate projected triangle distance")
    return 3
def run(lane,n,angle,sew,coll):
    scene=fresh((0,0,-9.81),FRAMES);collider(lane)
    v,f,pairs,pins=fixture(n,angle);validate_pair(v,pairs,n)
    o=mesh_object("OriginalIntegratedPanels",v,f,pairs)
    links=structural_edges(f)
    need({tuple(sorted(e.vertices)) for e in o.data.edges}-set(links)==set(pairs),"sewing identity")
    vg=o.vertex_groups.new(name="ExactOuterPins");vg.add(pins,1.,"REPLACE")
    mod=cloth(o,10,sew,20.,coll,FRAMES)
    mod.settings.vertex_group_mass=vg.name
    mod.collision_settings.distance_min=.004
    need(mod.settings.vertex_group_mass==vg.name and all(abs(vg.weight(i)-1.)<1e-8 for i in pins),"pin contract")
    rows=[];minv=math.inf;mins=math.inf;maxpin=0.;strain=0.;free_disp=0.;interior_only=0
    free=set(range(len(v)))-set(pins)
    for frame in range(1,FRAMES+1):
        scene.frame_set(frame);bpy.context.view_layer.update();p=eval_points(o)
        row=observe(p,v,links,pairs)
        vv,ss=clearance(p,f,lane)
        pin=max(math.dist(p[i],v[i]) for i in pins);disp=max(math.dist(p[i],v[i]) for i in free)
        row.update(vertex_clearance_m=vv,triangle_clearance_m=ss,pin_drift_m=pin,max_free_displacement_m=disp)
        minv=min(minv,vv);mins=min(mins,ss);maxpin=max(maxpin,pin);strain=max(strain,row["max_abs_edge_strain"]);free_disp=max(free_disp,disp)
        interior_only+=vv>=0 and ss<0
        if frame in (1,5,10,20,40,FRAMES):rows.append(dict(frame=frame,**row))
    need(abs(rows[0]["mean_seam_gap_m"]-.04)<1e-6 and rows[0]["triangle_clearance_m"]>0,"invalid initial placement")
    return dict(n=n,angle=angle,sewing=sew,collision=coll,rows=rows,final=rows[-1],min_vertex_clearance_m=minv,
       min_triangle_clearance_m=mins,vertex_clear_surface_penetrating_frames=interior_only,max_pin_drift_m=maxpin,peak_strain=strain,peak_free_displacement_m=free_disp)
def main():
    lane=sys.argv[sys.argv.index("--")+1]
    rows=[];contrasts=[]
    for n in (5,8):
        for angle in (30,50):
            treatments={(s,c):run(lane,n,angle,s,c) for s in (False,True) for c in (False,True)}
            rows.extend(treatments.values())
            a,b,c,d=[treatments[k] for k in ((False,False),(False,True),(True,False),(True,True))]
            # Joint acceptance requires the actual both-on treatment, a useful off-contact
            # counterfactual, a meaningful sewing contrast and fixed outer constraints.
            tol=R*(1-math.cos(math.pi/SIDES))+1e-5 if lane=="cylinder" else 1e-5
            closes=d["final"]["mean_seam_gap_m"]<.01 and d["final"]["max_seam_gap_m"]<.02 and b["final"]["mean_seam_gap_m"]>d["final"]["mean_seam_gap_m"]+.005
            contact_control=c["min_triangle_clearance_m"]<-.005
            no_penetration=d["min_triangle_clearance_m"]>=-tol
            pinned=max(q["max_pin_drift_m"] for q in treatments.values())<=1e-5
            contrasts.append(dict(n=n,angle=angle,off_sew_contact_on_gap_m=b["final"]["mean_seam_gap_m"],
              both_on_final_gap_m=d["final"]["mean_seam_gap_m"],both_on_max_gap_m=d["final"]["max_seam_gap_m"],
              contact_off_sew_on_min_triangle_m=c["min_triangle_clearance_m"],both_on_min_triangle_m=d["min_triangle_clearance_m"],
              both_on_min_vertex_m=d["min_vertex_clearance_m"],both_on_peak_strain=d["peak_strain"],max_pin_drift_m=max(q["max_pin_drift_m"] for q in treatments.values()),
              analytic_faceting_tolerance_m=tol,closes=closes,contact_control=contact_control,no_penetration=no_penetration,pins_preserved=pinned,
              qualified=closes and contact_control and no_penetration and pinned))
    need(len(rows)==16 and len(contrasts)==4,"crossed DOE coverage")
    print("INTEGRATED_SEW_CONTACT_RECEIPT_BEGIN")
    print(json.dumps({"scope":"original pinned panel native sewing plus gravity and plane or analytic cylinder endpoint surface clearance; not actual body/garment fit",
       "blender":bpy.app.version_string,"lane":lane,"cases":rows,"contrasts":contrasts,"oracle_controls":controls(),
       "qualified_contrasts":sum(q["qualified"] for q in contrasts)},sort_keys=True,allow_nan=False))
    print("INTEGRATED_SEW_CONTACT_RECEIPT_END")
if __name__=="__main__":main()
