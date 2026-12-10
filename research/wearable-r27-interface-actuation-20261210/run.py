"""Synthetic independent wearable controls; normalized units, no material calibration."""
from fractions import Fraction as F
from itertools import product
import json, sys


def need(ok):
    if not ok:
        raise ValueError('control failed')


def slip(c,k,g):
    need(c>0 and k>=0)
    q=c*g/(c+k)
    energy=lambda x:(c*(g-x)**2+k*x*x)/2
    need(c*(q-g)+k*q==0)
    for dx in (F(-1,4),F(1,4)):
        need(energy(q+dx)-energy(q)==(c+k)*dx*dx/2>0)
    return q,energy(q)


def enthalpy(h,c,l):
    need(c>0 and l>0)
    if h<0:
        return h/c,F(0)
    if h<=l:
        return F(0),h/l
    return (h-l)/c,F(1)


def bilayer(t,e1,e2,a1,a2):
    need(t>0 and e1>0 and e2>0)
    layers=[(F(0),F(1),e1,a1),(F(1),1+t,e2,a2)]
    A=B=D=N=M=F(0)
    for z0,z1,e,a in layers:
        A+=e*(z1-z0); B+=e*(z1*z1-z0*z0)/2; D+=e*(z1**3-z0**3)/3
        N+=e*a*(z1-z0); M+=e*a*(z1*z1-z0*z0)/2
    det=A*D-B*B
    need(det>0)
    x=(D*N-B*M)/det; k=(A*M-B*N)/det
    # Simpson integration of stress and first moment, independent of matrix coefficients.
    force=moment=F(0)
    for lo,hi,e,a in layers:
        mid=(lo+hi)/2
        s=lambda z:e*(x+k*z-a)
        force+=(hi-lo)*(s(lo)+4*s(mid)+s(hi))/6
        moment+=(hi-lo)*(lo*s(lo)+4*mid*s(mid)+hi*s(hi))/6
    need(force==moment==0)
    return k


def rejects(f):
    try:
        f()
    except ValueError:
        return
    raise ValueError('bad input accepted')


def run(lane):
    n=diff=extra=0
    if lane=='D':
        for c,g in product(map(F,[1,3,9]),map(F,[-2,-1,0,1,2])):
            prev=F(0)
            for k in map(F,[0,1,3,9,100]):
                q,u=slip(c,k,g)
                need(prev<=u<=c*g*g/2 and abs(q)<=abs(g))
                need((k!=0) or (q==g and u==0))
                prev=u; n+=1; diff+=u!=c*g*g/2
        rejects(lambda:slip(F(0),F(1),F(1)))
        rejects(lambda:slip(F(1),F(-1),F(1)))
    elif lane=='E':
        for c,l in product(map(F,[1,2,4]),map(F,[2,6,10])):
            path=[-2,0,l/2,l,l+2,l,l/2,0,-2]
            prev=F(path[0]); total=F(0)
            for h in path:
                h=F(h); temp,phase=enthalpy(h,c,l)
                need(0<=phase<=1 and c*temp+l*phase==h)
                need((temp>=0 or phase==0) and (temp<=0 or phase==1))
                total+=h-prev; prev=h; n+=1
                diff+=temp!=h/c
            need(total==0); extra+=1
        rejects(lambda:enthalpy(F(1),F(0),F(1)))
        rejects(lambda:enthalpy(F(1),F(1),F(0)))
    elif lane=='F':
        for t,e1,e2,a1,a2 in product(map(F,[1,2]),map(F,[1,3]),map(F,[1,3]),map(F,[-1,0,1]),map(F,[-1,0,1])):
            k=bilayer(t,e1,e2,a1,a2)
            need((k==0)==(a1==a2))
            need(k*(a2-a1)>=0)
            need(k==bilayer(t,e1,e2,a1+1,a2+1))
            # Reflected layer sequence, uniformly rescaled to first-layer thickness 1.
            need(bilayer(1/t,e2,e1,a2,a1)==-t*k)
            n+=1; diff+=k!=0
        rejects(lambda:bilayer(F(0),F(1),F(1),F(0),F(1)))
        rejects(lambda:bilayer(F(1),F(-1),F(1),F(0),F(1)))
    else:
        raise ValueError('unknown lane')
    print(json.dumps(dict(lane=lane,cases=n,baseline_differences=diff,extra=extra,negative_controls=2),sort_keys=True))


if __name__=='__main__':
    run(sys.argv[1])
