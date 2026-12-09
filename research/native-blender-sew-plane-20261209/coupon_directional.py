#!/usr/bin/env python3
"""Native hanging coupon: directional mesh-density and diagonal holdouts.
Original geometry, stiffness and material settings; no calibrated cloth claim.
"""
import json
import math
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import coupon as c

L,W,FRAMES=.24,.12,90
GRIDS=((5,5),(5,9),(9,5),(7,11),(11,7))
DIAGONALS=("alternating","single")
LOADS=(0.,1.,2.,6.)
MODES=("fixed_parameter","inverse_vertex_count","inverse_axial","inverse_width")
K=.5

def fixture(nx,nz,diag):
    c.need(nx>=2 and nz>=2 and diag in DIAGONALS,"grid arguments")
    v=[(-W/2+W*i/(nx-1),0.,.06+L*j/(nz-1))
       for j in range(nz) for i in range(nx)]
    f=[]
    for j in range(nz-1):
        for i in range(nx-1):
            a=j*nx+i;b=a+1;e=a+nx;d=e+1
            if diag=="alternating" and (i+j)%2:
                f.extend(((a,b,e),(b,d,e)))
            else:
                f.extend(((a,b,d),(a,d,e)))
    return v,f,list(range((nz-1)*nx,nx*nz))

def response(points,rest,nx,nz):
    axial=(statistics.mean(q[2] for q in rest[:nx])-statistics.mean(q[2] for q in points[:nx]))/L
    j=nz//2
    width=math.dist(points[j*nx],points[j*nx+nx-1])
    return axial,(width-W)/W

def mass(nx,nz,mode):
    return {"fixed_parameter":.2,"inverse_vertex_count":.2*25/(nx*nz),
            "inverse_axial":.2*5/nz,"inverse_width":.2*5/nx}[mode]

def geometry_controls(nx,nz,diag):
    v,f,pins=fixture(nx,nz,diag)
    c.need(len(v)==nx*nz and len(f)==2*(nx-1)*(nz-1) and len(pins)==nx,"grid census")
    area=math.fsum(abs((v[b][0]-v[a][0])*(v[d][2]-v[a][2])-(v[b][2]-v[a][2])*(v[d][0]-v[a][0]))*.5
                   for a,b,d in f)
    c.need(abs(area-L*W)<1e-12,"reference mesh area")
    c.need(max(abs(x) for x in response(v,v,nx,nz))<1e-12,"reference strain")
    top=max(p[2] for p in v)
    extended=[(.9*x,y,top-1.1*(top-z)) for x,y,z in v]
    a,b=response(extended,v,nx,nz)
    c.need(abs(a-.1)<1e-12 and abs(b+.1)<1e-12,"known affine strain")

def run(nx,nz,diag,load,mode):
    s=c.fresh((0,0,-load),FRAMES);v,f,pins=fixture(nx,nz,diag)
    o=c.mesh_object("DirectionalOriginalCoupon",v,f)
    edges=c.structural_edges(f);rest=[math.dist(v[a],v[b]) for a,b in edges]
    vg=o.vertex_groups.new(name="ExactTopPins");vg.add(pins,1.,"REPLACE")
    mod=c.cloth(o,10,False,0.,False,FRAMES);p=mod.settings
    p.vertex_group_mass=vg.name;p.mass=mass(nx,nz,mode);p.air_damping=5.
    for prop,val in (("tension_stiffness",15*K),("compression_stiffness",15*K),
                     ("shear_stiffness",5*K),("bending_stiffness",.3*K)):
        setattr(p,prop,val);c.need(abs(getattr(p,prop)-val)<1e-5,"stiffness property")
    c.need(abs(p.mass-mass(nx,nz,mode))<1e-6 and p.vertex_group_mass==vg.name and abs(p.air_damping-5)<1e-6,"native properties")
    rows=[];tail=[];maxpin=0.;peak_edge=0.;max_displacement=0.
    for frame in range(1,FRAMES+1):
        s.frame_set(frame);c.bpy.context.view_layer.update();x=c.eval_points(o)
        a,b=response(x,v,nx,nz)
        pin=max(math.dist(x[i],v[i]) for i in pins)
        strain=max(abs(math.dist(x[i],x[j])/l-1) for (i,j),l in zip(edges,rest))
        disp=max(math.dist(q,r) for q,r in zip(x,v))
        maxpin=max(maxpin,pin);peak_edge=max(peak_edge,strain);max_displacement=max(max_displacement,disp)
        row=dict(frame=frame,axial_projected_strain=a,transverse_mid_span_strain=b,max_edge_strain=strain,pin_drift_m=pin)
        if frame>=FRAMES-14:tail.append(row)
        if frame in (1,15,30,60,75,90):rows.append(row)
    c.need(abs(rows[0]["axial_projected_strain"])<1e-6 and maxpin<=1e-5,"initial/pin contract")
    t=[r["axial_projected_strain"] for r in tail];spread=max(t)-min(t)
    rest_ok=max_displacement<=1e-5 if load==0 else None
    if load==0:c.need(rest_ok,"zero-load adverse control")
    return dict(nx=nx,nz=nz,diagonal=diag,stiffness_factor=K,load_accel_m_s2=load,
        mass_mode=mode,mass_parameter=p.mass,vertices=len(v),triangles=len(f),pin_count=len(pins),
        rows=rows,tail=tail,tail_mean_axial_strain=statistics.mean(t),tail_span_strain=spread,settled=spread*L<=.0002,
        max_pin_drift_m=maxpin,peak_edge_strain=peak_edge,max_displacement_m=max_displacement,zero_load_rest=rest_ok)

def key(r):
    return r["nx"],r["nz"],r["diagonal"],r["load_accel_m_s2"]

def coverage(rows):
    expected={(nx,nz,d,a) for nx,nz in GRIDS for d in DIAGONALS for a in LOADS}
    keys=[key(r) for r in rows]
    c.need(len(keys)==len(expected) and set(keys)==expected,"directional coverage")

def main():
    mode=sys.argv[sys.argv.index("--")+1]
    c.need(mode in MODES,"mass mode")
    rows=[]
    for nx,nz in GRIDS:
        for diag in DIAGONALS:
            geometry_controls(nx,nz,diag)
            for a in LOADS:rows.append(run(nx,nz,diag,a,mode))
    coverage(rows)
    try:coverage(rows[:-1]+[rows[0]])
    except RuntimeError as err:c.need(str(err)=="directional coverage","wrong coverage falsifier")
    else:raise RuntimeError("duplicate/omission accepted")
    idx={key(r):r for r in rows};fits=[]
    for nx,nz in GRIDS:
        for d in DIAGONALS:
            rs=[idx[nx,nz,d,a] for a in LOADS]
            z=rs[0]["tail_mean_axial_strain"]
            es=[r["tail_mean_axial_strain"]-z for r in rs]
            m=c.slope([(1.,es[1]),(2.,es[2])]);pred=m*6;truth=es[3]
            fits.append(dict(nx=nx,nz=nz,diagonal=d,acceleration_compliance=m,
                heldout_measured=truth,heldout_predicted=pred,heldout_relative_error=abs(pred-truth)/max(abs(truth),1e-12),
                all_settled=all(r["settled"] for r in rs),monotone_positive=all(a<=b for a,b in zip(es,es[1:]))))
    ratios=[]
    for d in DIAGONALS:
        reference=next(f["acceleration_compliance"] for f in fits if (f["nx"],f["nz"],f["diagonal"])==(5,5,d))
        c.need(reference>0,"positive directional reference")
        for f in fits:
            if f["diagonal"]!=d:continue
            ratio=f["acceleration_compliance"]/reference
            ratios.append(dict(nx=f["nx"],nz=f["nz"],diagonal=d,compliance_ratio_to_5x5=ratio,absolute_relative_drift=abs(ratio-1)))
    c.need(len(rows)==40 and len(fits)==10 and len(ratios)==10,"directional receipt census")
    print("DIRECTIONAL_COUPON_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native synthetic unequal width/axial mesh and diagonal holdout; no calibrated physical cloth",
        blender=c.bpy.app.version_string,mass_mode=mode,rows=rows,fits=fits,density_ratios=ratios,
        geometry_controls=40,matrix_duplicate_rejected=True),sort_keys=True,allow_nan=False))
    print("DIRECTIONAL_COUPON_RECEIPT_END")

if __name__=="__main__":main()
