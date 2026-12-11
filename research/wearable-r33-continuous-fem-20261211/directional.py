"""Native coupon directional energy normalization challenger, no measured fabric calibration."""
import json, math, sys
from pathlib import Path
root=Path(sys.argv[sys.argv.index("--")+1])
sys.path.insert(0,str(root/"wearable-r21-matched-mass-20261210"))
sys.path.insert(0,str(root/"native-blender-sew-plane-20261209"))
import matched as m
import coupon as c

def need(ok,msg):
    if not ok: raise ValueError(msg)
def geometry_factor(nx,nz,layout,spacing):
    verts,faces,pins=m.fixture(nx,nz,layout,spacing)
    edges=set(tuple(sorted(e)) for a,b,d in faces for e in ((a,b),(b,d),(d,a)))
    # Unit axial strain: each ideal edge spring changes length by dz^2/L.
    # This is an independent scalar spring-network hypothesis, NOT Blender's internal law.
    vals=[]
    for i,j in sorted(edges):
        dx=verts[i][0]-verts[j][0];dz=verts[i][2]-verts[j][2]
        vals.append(dz**4/(dx*dx+dz*dz))
    return math.fsum(vals)
def native(geometry,mass,k,load):
    old=m.K
    try:
        m.K=k
        return m.run(c,*geometry,mass,load)
    finally:m.K=old

def run():
    pre=m.preflight()
    anchor=(7,9,"alternating","uniform");k0=.085;mass0=1/9
    E0=geometry_factor(*anchor)
    z=native(anchor,mass0,k0,0.)
    fit=native(anchor,mass0,k0,4.)
    slope=(fit["mean"][0]-z["mean"][0])/4
    need(slope>0 and z["settled"] and fit["settled"],"ineligible calibration")
    rows=[];sim=2
    for g in ((8,10,"alternating","uniform"),(10,8,"mirror","uniform"),(7,11,"single","x")):
        mass=mass0*63/(g[0]*g[1])
        factor=geometry_factor(*g)
        k=k0*E0/factor
        need(factor>0 and k>0,"invalid normalization")
        for mode,stiffness in (("fixed",k0),("directional_candidate",k)):
            zero=native(g,mass,stiffness,0.);sim+=1
            for load in (3.,5.):
                obs=native(g,mass,stiffness,load);sim+=1
                strain=obs["mean"][0]-zero["mean"][0];pred=slope*load
                err=abs(strain/pred-1)
                need(math.isfinite(err),"nonfinite")
                row=dict(geometry=list(g),mode=mode,load=load,stiffness_factor=stiffness,mass_parameter=mass,energy_factor=factor,observed_strain=strain,predicted=pred,relative_error=err,settled=zero["settled"] and obs["settled"],passes_5pct=zero["settled"] and obs["settled"] and err<=.05)
                rows.append(row);print("R33_NATIVE_CASE "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    need(sim==20 and len(rows)==12,"census")
    pairs=[]
    for i in range(0,len(rows),4):
        for j in (0,1):
            baseline,candidate=rows[i+j],rows[i+2+j]
            need(baseline["geometry"]==candidate["geometry"] and baseline["load"]==candidate["load"],"paired cohort")
            pairs.append(candidate["relative_error"]<baseline["relative_error"])
    out=dict(lane="directional",build=c.bpy.app.version_string,native_simulations=sim,frames=90*sim,training_slope=slope,training_energy_factor=E0,preflight=pre,paired_improvement=sum(pairs),fixed_pass=sum(r["passes_5pct"] for r in rows if r["mode"]=="fixed"),candidate_pass=sum(r["passes_5pct"] for r in rows if r["mode"]=="directional_candidate"),rows=rows)
    print("R33_DIRECTIONAL "+json.dumps(out,sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":run()
