#!/usr/bin/env python3
"""Native original hanging cloth coupon: empirical acceleration response, not measured modulus."""
import bpy,math,json,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from screen import fresh,grid,mesh_object,cloth,eval_points,structural_edges,need

L=.24;W=.12;FRAMES=90
LOADS=(0.,1.,2.,4.)
DENSITIES=(5,9,13,7,11)  # 7/11 held out from the inverse-linear hypothesis
def fixture(n):
    v,f=grid(n,-W/2,W/2,0,L,0,0)
    return [(x,0,.06+z) for x,z,_ in v],f,list(range((n-1)*n,n*n))
def response(x,n,rest):
    # Fixed top support, mean vertical elongation at material row j=0.
    z=statistics.mean(p[2] for p in x[:n])
    lower=statistics.mean(p[2] for p in rest[:n])
    axial=(lower-z)/L
    middle=n//2
    width=math.dist(x[middle*n],x[middle*n+n-1])
    return axial,(width-W)/W
def slope(train):
    den=math.fsum(a*a for a,e in train)
    need(den>0,"empty load fit")
    return math.fsum(a*e for a,e in train)/den
def controls():
    v,f,pins=fixture(5)
    need(max(abs(x) for x in response(v,5,v))<1e-12,"rest coupon")
    d=[(x*.9,y,.30-(.30-z)*1.1) for x,y,z in v]
    a,b=response(d,5,v);need(abs(a-.1)<1e-12 and abs(b+.1)<1e-12,"known affine coupon strain")
    need(abs(slope([(1.,.02),(2.,.04)])*4-.08)<1e-12,"linear heldout oracle")
    return 3
def run(n,k,load,mode):
    s=fresh((0,0,-load),FRAMES);v,f,pins=fixture(n);o=mesh_object("OriginalHangingCoupon",v,f)
    edges=structural_edges(f);rest=[math.dist(v[a],v[b]) for a,b in edges]
    vg=o.vertex_groups.new(name="ExactTopPins");vg.add(pins,1.,"REPLACE")
    mod=cloth(o,10,False,0.,False,FRAMES);p=mod.settings
    p.vertex_group_mass=vg.name
    mass={"fixed_parameter":.2,"inverse_vertex_count":.2*25/n**2,"inverse_linear":.2*5/n}[mode]
    p.mass=mass;p.air_damping=5.
    for prop,val in (("tension_stiffness",15*k),("compression_stiffness",15*k),("shear_stiffness",5*k),("bending_stiffness",.3*k)):
        setattr(p,prop,val);need(abs(getattr(p,prop)-val)<1e-5,"stiffness property")
    need(p.vertex_group_mass==vg.name and abs(p.mass-mass)<1e-6 and abs(p.air_damping-5)<1e-6,"native coupon properties")
    rows=[];tail=[];maxpin=0.;peak_edge=0.;max_displacement=0.
    for frame in range(1,FRAMES+1):
        s.frame_set(frame);bpy.context.view_layer.update();x=eval_points(o)
        a,b=response(x,n,v)
        pin=max(math.dist(x[i],v[i]) for i in pins)
        strain=max(abs(math.dist(x[i],x[j])/l-1) for (i,j),l in zip(edges,rest))
        disp=max(math.dist(q,r) for q,r in zip(x,v))
        maxpin=max(maxpin,pin);peak_edge=max(peak_edge,strain);max_displacement=max(max_displacement,disp)
        row=dict(frame=frame,axial_projected_strain=a,transverse_mid_span_strain=b,max_edge_strain=strain,pin_drift_m=pin)
        if frame>=FRAMES-14:tail.append(row)
        if frame in (1,15,30,60,75,90):rows.append(row)
    need(abs(rows[0]["axial_projected_strain"])<1e-6 and maxpin<=1e-5,"initial/pin contract")
    spread=max(r["axial_projected_strain"] for r in tail)-min(r["axial_projected_strain"] for r in tail)
    final=statistics.mean(r["axial_projected_strain"] for r in tail)
    rest_ok=max_displacement<=1e-5 if load==0 else None
    if load==0:need(rest_ok,"zero-load adverse control")
    return dict(n=n,stiffness_factor=k,load_accel_m_s2=load,mass_mode=mode,mass_parameter=p.mass,
      mass_parameter_times_vertex_count=p.mass*len(v),vertices=len(v),triangles=len(f),rows=rows,tail=tail,
      tail_mean_axial_strain=final,tail_span_strain=spread,settled=spread*L<=.0002,
      max_pin_drift_m=maxpin,peak_edge_strain=peak_edge,max_displacement_m=max_displacement,zero_load_rest=rest_ok)
def main():
    mode=sys.argv[sys.argv.index("--")+1]
    need(mode in ("fixed_parameter","inverse_vertex_count","inverse_linear"),"mass mode")
    rows=[run(n,k,a,mode) for n in DENSITIES for k in (.5,1.5) for a in LOADS]
    fits=[]
    for n in DENSITIES:
        for k in (.5,1.5):
            a,b,c,d=[next(r for r in rows if r["n"]==n and r["stiffness_factor"]==k and r["load_accel_m_s2"]==a) for a in LOADS]
            e0=a["tail_mean_axial_strain"]
            train=[(q["load_accel_m_s2"],q["tail_mean_axial_strain"]-e0) for q in (b,c)]
            m=slope(train);truth=d["tail_mean_axial_strain"]-e0;pred=m*4
            fits.append(dict(n=n,stiffness_factor=k,acceleration_compliance=m,heldout_measured=truth,heldout_predicted=pred,
              heldout_absolute_strain_error=abs(pred-truth),heldout_relative_error=abs(pred-truth)/max(abs(truth),1e-12),
              all_settled=all(q["settled"] for q in (a,b,c,d)),monotone_positive=e0<=b["tail_mean_axial_strain"]<=c["tail_mean_axial_strain"]<=d["tail_mean_axial_strain"],
              exploratory_10pct_prediction_screen=all(q["settled"] for q in (a,b,c,d)) and abs(pred-truth)/max(abs(truth),1e-12)<=.1))
    # Do not tune on held-out densities. Compare each to the original n=5 reference.
    ratios=[]
    for k in (.5,1.5):
        ref=next(x["acceleration_compliance"] for x in fits if x["n"]==5 and x["stiffness_factor"]==k)
        need(ref>0,"positive reference fit")
        for f in fits:
            if f["stiffness_factor"]==k:
                ratios.append(dict(n=f["n"],stiffness_factor=k,heldout=f["n"] in (7,11),
                  compliance_ratio_to_n5=f["acceleration_compliance"]/ref,
                  absolute_relative_drift=abs(f["acceleration_compliance"]/ref-1)))
    need(len(ratios)==10,"density coverage")
    print("COUPON_RECEIPT_BEGIN")
    print(json.dumps({"scope":"native original hanging coupon, projected strain vs acceleration; not measured physical modulus or calibrated material",
      "blender":bpy.app.version_string,"mass_mode":mode,"rows":rows,"fits":fits,"density_ratios":ratios,"oracle_controls":controls()},sort_keys=True,allow_nan=False))
    print("COUPON_RECEIPT_END")
if __name__=="__main__":main()
