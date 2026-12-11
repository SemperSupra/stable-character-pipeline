"""Original synthetic reduced controls: event time and reciprocal compression."""
from fractions import Fraction as F
from itertools import product
import math, json, sys


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise RuntimeError("negative accepted")


def temp(h,c,l):
    return h/c if h < 0 else max(0.,h-l)/c


def implicit(h,c,l,g,dt,ambient):
    need(c>0 and l>0 and g>0 and dt>0,"invalid thermal parameters")
    r=g*dt; q=h+r*ambient
    out=q/(1+r/c) if q<0 else q if q<=l else (q+r*l/c)/(1+r/c)
    need(abs(out-h-r*(ambient-temp(out,c,l)))<1e-10,"heat residual")
    return out


def exact_heat(h,c,l,g,ambient,duration):
    # Positive ambient, initial solid below transition. Event-resolved analytic solution.
    need(h<0 and c>0 and l>0 and g>0 and ambient>0 and duration>=0,"unsupported reference")
    tau=c/g
    t0=tau*math.log((ambient-h/c)/ambient)
    t1=t0+l/(g*ambient)
    if duration<t0:
        return c*(ambient+(h/c-ambient)*math.exp(-duration/tau))
    if duration<t1:
        return g*ambient*(duration-t0)
    return l+c*ambient*(-math.expm1(-(duration-t1)/tau))


def damage_work(n,a,b,k):
    # Monotone prescribed q=u^2 path. Left-state work quadrature in the split law.
    need(n>0 and 0<a<b and k>0,"invalid damage reference")
    q=d=w=diss=F(0)
    for i in range(1,n+1):
        nq=b*F(i,n)
        w+=k*(1-d)*(nq-q)/2
        nd=max(F(0),min(F(1),(nq-a)/(b-a)))
        diss+=k*(nd-d)*nq/2
        need(w==diss+k*(1-nd)*nq/2 and nd>=d,"split energy")
        q,d=nq,nd
    # Integral of k/2*(1-d(q)) dq, independent analytic reference.
    exact=k*(a+(b-a)/2)/2
    need(d==1 and w==diss,"end state")
    return w-exact


def temporal():
    heating=[]; all_phases=0; observations=0
    for c,l,g in product([1.,2.],[1.,3.],[.5,1.]):
        for horizon in (0.25,2.,10.):
            ref=exact_heat(-1.,c,l,g,2.,horizon)
            errs=[]
            for n in (16,32,64,128):
                h=-1.
                for _ in range(n):
                    h=implicit(h,c,l,g,horizon/n,2.)
                    observations+=1
                errs.append(abs(h-ref))
            need(errs[-1]<errs[0] and errs[-1]>0,"thermal refinement did not improve")
            heating.append(errs)
            all_phases+=ref>l
    # Aligned uniform q grid across linear damage segment: error halves exactly.
    damage=[]
    for a,b,k in product(map(F,[1,2]),map(F,[4,8]),map(F,[1,3])):
        errs=[damage_work(n,a,b,k) for n in (16,32,64,128)]
        need(all(x==2*y and y>0 for x,y in zip(errs,errs[1:])),"damage work order")
        damage.append([str(e) for e in errs])
    reject(lambda:implicit(0,0,1,1,1,2))
    reject(lambda:exact_heat(0,1,1,1,2,1))
    reject(lambda:damage_work(0,F(1),F(4),F(1)))
    print(json.dumps(dict(lane="temporal",heating_profiles=len(heating),heating_terminal_treatments=4*len(heating),heating_steps=observations,liquid_reference_profiles=all_phases,coarse_max=max(x[0] for x in heating),fine_max=max(x[-1] for x in heating),damage_profiles=len(damage),damage_terminal_treatments=4*len(damage),damage_errors=damage,negative_controls=3),sort_keys=True))


def compression(a0,core,rest,kb,kg):
    need(0<core<a0 and rest>0 and kb>0 and kg>0,"invalid compression geometry")
    a=a0 if rest>=a0 else max(core,(kb*a0+kg*rest)/(kb+kg))
    b=a0*a0/a
    body=kb*(a0-a)
    cloth=kg*max(F(0),a-rest)
    reaction=cloth-body
    need(a*b==a0*a0 and a>=core and b>=a0,"volume/core")
    need(reaction>=0 and reaction*(a-core)==0,"force complementarity")
    def energy(x):return (kb*(x-a0)**2+kg*max(F(0),x-rest)**2)/2
    # Independent exact neighboring energy checks and work derivative.
    for dx in (F(-1,1024),F(1,1024)):
        x=a+dx
        if core<=x<=a0:
            need(energy(x)>=energy(a),"minimum witness")
    # At a non-kink point, centered energy derivative is exact.
    dx=F(1,4096)
    if abs(a-rest)>dx:
        derivative=(energy(a+dx)-energy(a-dx))/(2*dx)
        need(derivative==reaction,"virtual work")
    return a,b,body,cloth,reaction,energy(a)


def coupled():
    cases=slack=corelimited=oneway=0; peak=F(0)
    for a0,core,rest,kb,kg in product(map(F,[4,6]),map(F,[1,3]),map(F,[1,2,4,6,8]),map(F,[1,4]),map(F,[1,5,20])):
        a,b,body,cloth,reaction,E=compression(a0,core,rest,kb,kg)
        cases+=1; slack+=rest>=a0; corelimited+=reaction>0
        # Naive one-way garment placement at rest body shape cannot satisfy reciprocal equilibrium
        # when the garment is tighter than that shape.
        oneway+=kg*max(F(0),a0-rest)>0
        peak=max(peak,b/a0)
        if rest>=a0:need(a==b==a0 and cloth==body==0,"slack")
    reject(lambda:compression(F(2),F(2),F(1),F(1),F(1)))
    reject(lambda:compression(F(2),F(1),F(1),F(-1),F(1)))
    print(json.dumps(dict(lane="coupled",cases=cases,slack=slack,core_limited=corelimited,one_way_imbalanced=oneway,largest_transverse_scale=str(peak),negative_controls=2),sort_keys=True))


if __name__=="__main__":
    {"temporal":temporal,"coupled":coupled}[sys.argv[1]]()
