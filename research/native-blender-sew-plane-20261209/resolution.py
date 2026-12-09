#!/usr/bin/env python3
"""Native resolution/stiffness/mass-parameter DOE on the frozen original pinned panels."""
import json,math,sys,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from screen import fresh,mesh_object,cloth,eval_points,structural_edges,observe,need
from pinned_sew import fixture,validate_pair
from integrated import collider,clearance,controls,R,SIDES

FRAMES=60
SAMPLES=(1,10,20,40,60)
def interpolate(p,n,side,u,v):
    # Piecewise-linear field on the actual alternating-diagonal grid.
    i=min(n-2,int(u*(n-1)));j=min(n-2,int(v*(n-1)))
    x=u*(n-1)-i;y=v*(n-1)-j
    a=side*n*n+j*n+i;b=a+1;c=a+n;d=c+1
    if (i+j)%2:
        ids,weights=((a,b,c),(1-x-y,x,y)) if x+y<=1 else ((b,d,c),(1-y,x+y-1,1-x))
    else:
        ids,weights=((a,b,d),(1-x,x-y,y)) if y<=x else ((a,d,c),(1-y,x,y-x))
    need(min(weights)>=-1e-12 and abs(sum(weights)-1)<1e-12,"barycentric weights")
    return [math.fsum(w*p[k][t] for k,w in zip(ids,weights)) for t in range(3)]
def common(p,n):
    return [interpolate(p,n,s,i/4,j/4) for s in (0,1) for j in range(5) for i in range(5)]
def interpolation_controls():
    for n in (5,8,11):
        p=[(2*i/(n-1)+3*j/(n-1)+s, -i/(n-1)+j/(n-1),.3) for s in (0,1) for j in range(n) for i in range(n)]
        q=common(p,n);expected=[(2*i/4+3*j/4+s,-i/4+j/4,.3) for s in (0,1) for j in range(5) for i in range(5)]
        need(max(math.dist(a,b) for a,b in zip(q,expected))<1e-12,"affine interpolation")
    return 3
def run(lane,n,factor,mode):
    s=fresh((0,0,-9.81),FRAMES);collider(lane)
    v,f,pairs,pins=fixture(n,50);validate_pair(v,pairs,n)
    o=mesh_object("OriginalResolutionPanels",v,f,pairs);links=structural_edges(f)
    need({tuple(sorted(e.vertices)) for e in o.data.edges}-set(links)==set(pairs),"seam edge identity")
    vg=o.vertex_groups.new(name="ExactOuterPins");vg.add(pins,1.,"REPLACE")
    mod=cloth(o,10,True,20.,True,FRAMES);settings=mod.settings;settings.vertex_group_mass=vg.name
    requested_mass=.2 if mode=="fixed_parameter" else .2*25/n**2
    settings.mass=requested_mass
    for prop,value in (("tension_stiffness",15.*factor),("compression_stiffness",15.*factor),("shear_stiffness",5.*factor),("bending_stiffness",.3*factor)):
        setattr(settings,prop,value);need(abs(getattr(settings,prop)-value)<1e-5,"stiffness readback")
    mod.collision_settings.distance_min=.004
    need(abs(settings.mass-requested_mass)<1e-6 and settings.vertex_group_mass==vg.name,"native parameter readback")
    frames=[];min_surface=math.inf;min_vertex=math.inf;max_pin=0.;peak_strain=0.
    for frame in range(1,FRAMES+1):
        s.frame_set(frame);bpy.context.view_layer.update();p=eval_points(o)
        row=observe(p,v,links,pairs);vc,sc=clearance(p,f,lane)
        pin=max(math.dist(p[i],v[i]) for i in pins)
        min_surface=min(min_surface,sc);min_vertex=min(min_vertex,vc);max_pin=max(max_pin,pin);peak_strain=max(peak_strain,row["max_abs_edge_strain"])
        if frame in SAMPLES:frames.append(dict(frame=frame,**row,vertex_clearance_m=vc,surface_clearance_m=sc,common=common(p,n)))
    need(frames[0]["surface_clearance_m"]>0 and abs(frames[0]["mean_seam_gap_m"]-.04)<1e-6,"initial placement")
    tol=R*(1-math.cos(math.pi/SIDES))+1e-5 if lane=="cylinder" else 1e-5
    final=frames[-1]
    return dict(n=n,stiffness_factor=factor,mass_mode=mode,mass_parameter=settings.mass,
      mass_parameter_times_vertex_count=settings.mass*len(v),vertices=len(v),triangles=len(f),frames=frames,
      min_surface_m=min_surface,min_vertex_m=min_vertex,peak_strain=peak_strain,max_pin_drift_m=max_pin,
      endpoint_admissible=min_surface>=-tol and max_pin<=1e-5 and final["mean_seam_gap_m"]<.01 and final["max_seam_gap_m"]<.02)
def compare(a,b):
    rows=[]
    for p,q in zip(a["frames"],b["frames"]):
        need(p["frame"]==q["frame"],"frame identity")
        d=[math.dist(x,y) for x,y in zip(p["common"],q["common"])]
        rows.append(dict(frame=p["frame"],rms_m=math.sqrt(math.fsum(x*x for x in d)/len(d)),max_m=max(d)))
    return rows
def main():
    lane=sys.argv[sys.argv.index("--")+1]
    rows=[run(lane,n,k,m) for n in (5,8,11) for k in (.5,1.,2.) for m in ("fixed_parameter","inverse_vertex_count")]
    contrasts=[]
    for k in (.5,1.,2.):
        for m in ("fixed_parameter","inverse_vertex_count"):
            a,b,c=[next(r for r in rows if r["n"]==n and r["stiffness_factor"]==k and r["mass_mode"]==m) for n in (5,8,11)]
            ab,bc,ac=compare(a,b),compare(b,c),compare(a,c)
            need(max(x[0]["rms_m"] for x in (ab,bc,ac))<1e-6,"initial material coordinate replay")
            contrasts.append(dict(stiffness_factor=k,mass_mode=m,coarse_medium=ab,medium_fine=bc,coarse_fine=ac,
                final_medium_fine_smaller=bc[-1]["rms_m"]<ab[-1]["rms_m"],all_endpoint_admissible=all(r["endpoint_admissible"] for r in (a,b,c))))
    # Keep common-position samples for independent logged replay; these are original grid fixtures only.
    print("RESOLUTION_RECEIPT_BEGIN")
    print(json.dumps({"scope":"original pinned-panel native mesh-resolution and parameter sensitivity, finest mesh is not ground truth", "lane":lane,
      "blender":bpy.app.version_string,"cases":rows,"contrasts":contrasts,"oracle_controls":controls()+interpolation_controls()},sort_keys=True,allow_nan=False))
    print("RESOLUTION_RECEIPT_END")
if __name__=="__main__":main()
