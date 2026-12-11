#!/usr/bin/env python3
"""R35-C: external reduced finite-strain reciprocal body/garment contact reference.

Single homogeneous diagonal deformation gradient with free lateral stretch and a
unilateral normal garment spring. NOT a 3D FEM, measured tissue, or native force.
"""
import json, math
from itertools import product

def need(ok,why):
    if not ok: raise ValueError(why)

def valid(*xs):
    return all(type(x) in (float,int) and math.isfinite(x) for x in xs)

def material(s,u,mu,kappa):
    need(valid(s,u,mu,kappa) and s>0 and -0.5<u<0.7 and mu>0 and kappa>0,'nonfinite, inverted or bad parameter')
    z=1-u;j=s*s*z
    need(j>0 and math.isfinite(j),'invalid Jacobian')
    logj=math.log(j)
    energy=mu/2*(2*s*s+z*z-3-2*logj)+kappa/2*logj*logj
    ds=2*(mu*(s-1/s)+kappa*logj/s)
    du=-mu*(z-1/z)-kappa*logj/z
    need(valid(energy,ds,du),'invalid energy derivatives')
    return energy,ds,du,j

def garment(u,kg,gap):
    need(valid(u,kg,gap) and kg>0 and gap>=0 and 0<=u<0.7,'bad garment parameters')
    penetration=max(0.,u-gap)
    return .5*kg*penetration**2,kg*penetration,penetration

def bisect_root(f,a,b,steps=78):
    fa,fb=f(a),f(b)
    need(valid(fa,fb) and fa<=0 and fb>=0,'unbracketed independent equilibrium')
    for _ in range(steps):
        c=(a+b)/2
        fc=f(c)
        need(math.isfinite(fc),'nonfinite bisection residual')
        if fc>0:b=c
        else:a=c
    return (a+b)/2

def optimal_lateral(u,mu,kappa):
    return bisect_root(lambda s:material(s,u,mu,kappa)[1],.6,1.8)

def solve(mu,kappa,kg,gap,load):
    need(valid(mu,kappa,kg,gap,load) and min(mu,kappa,kg)>0 and gap>=0 and load>=0,'invalid case')
    def residual(u):
        s=optimal_lateral(u,mu,kappa)
        return material(s,u,mu,kappa)[2]+garment(u,kg,gap)[1]-load
    u=bisect_root(residual,0.,.5)
    s=optimal_lateral(u,mu,kappa)
    w,ds,du,j=material(s,u,mu,kappa)
    e,force,penetration=garment(u,kg,gap)
    need(abs(ds)<1e-10 and abs(du+force-load)<1e-8,'stationarity not satisfied')
    need(u>=0 and s>0 and j>0 and force>=0 and penetration>=0,'inadmissible equilibrium')
    need(abs(force-kg*penetration)<1e-10 and (penetration>0 or force==0),'unilateral complementarity')
    # Work test differentiates the independently coded energy, not the analytic P.
    h=1e-5
    derivative_u=(material(s,u+h,mu,kappa)[0]-material(s,u-h,mu,kappa)[0])/(2*h)
    derivative_s=(material(s+h,u,mu,kappa)[0]-material(s-h,u,mu,kappa)[0])/(2*h)
    err_u=abs(derivative_u-du)/(1+abs(du));err_s=abs(derivative_s-ds)/(1+abs(ds))
    need(max(err_u,err_s)<4e-6,'energy derivative mismatch')
    def total(uu,ss):return material(ss,uu,mu,kappa)[0]+garment(uu,kg,gap)[0]-load*uu
    station=total(u,s)
    for du_probe,ds_probe in ((0.0005,0),(-0.0005,0),(0,0.0005),(0,-0.0005)):
        if u+du_probe>=0:
            need(total(u+du_probe,s+ds_probe)>=station-1e-10,'not an energy minimum')
    return dict(u=u,lateral_stretch=s,jacobian=j,garment_force=force,penetration=penetration,
                material_energy=w,garment_energy=e,normalized_gradient_error=max(err_u,err_s),load=load,gap=gap,kappa=kappa,mu=mu,kg=kg)

def run():
    rows=[];loaded=0;contact=0;slack=0;max_derivative=0.;max_volume=0.
    for mu,kappa,kg,gap,load in product((1.,3.),(10.,100.,1000.),(.5,5.),(.005,.05),(0.,.015,.075,.15)):
        o=solve(mu,kappa,kg,gap,load)
        rows.append(o);loaded+=load>0;contact+=o['garment_force']>1e-9;slack+=o['garment_force']==0
        max_derivative=max(max_derivative,o['normalized_gradient_error'])
        max_volume=max(max_volume,abs(o['jacobian']-1))
        if load==0:need(o['u']<1e-12 and abs(o['lateral_stretch']-1)<1e-12,'zero load identity')
    need(len(rows)==96 and contact>0 and slack>0,'coverage')
    # Compare free-lateral and falsely pinned-lateral material strain on same load.
    cases=[]
    for mu,kappa,kg,gap in product((1.,3.),(10.,1000.),(.5,5.),(.005,.05)):
        out=next(r for r in rows if (r['mu'],r['kappa'],r['kg'],r['gap'],r['load'])==(mu,kappa,kg,gap,.15))
        u=bisect_root(lambda q:material(1.,q,mu,kappa)[2]+garment(q,kg,gap)[1]-.15,0.,.5)
        cases.append(abs(u-out['u']))
    need(len(cases)==16 and sum(x>1e-6 for x in cases)>=10,'lateral freedom negative not observed')
    bad=0
    for p in ((-1,10,1,.01,.1),(1,0,1,.01,.1),(1,10,-1,.01,.1),(1,10,1,-1,.1),(1,10,1,.01,-1),(float('nan'),10,1,.01,.1)):
        try:solve(*p)
        except ValueError:bad+=1
        else:raise ValueError('invalid case accepted')
    for s,u in ((-1.,.1),(1.,.7),(0.,0.)):
        try:material(s,u,1.,10.)
        except ValueError:bad+=1
        else:raise ValueError('inverted/collapsed case accepted')
    print(json.dumps(dict(lane='nonlinear_coupled',scope='external homogeneous diagonal finite strain; unilateral garment spring; no 3D FEM or native forces',
        cases=len(rows),loaded=loaded,contacts=contact,slack=slack,free_lateral_controls=len(cases),
        free_lateral_distinct=sum(x>1e-6 for x in cases),invalid_controls=bad,max_normalized_gradient_error=max_derivative,
        max_abs_volume_change=max_volume,mid_sample=rows[len(rows)//2]),sort_keys=True,allow_nan=False))
if __name__=='__main__':run()
