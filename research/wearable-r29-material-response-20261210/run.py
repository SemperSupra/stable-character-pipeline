"""R29 original normalized reduced-model controls; no native/material qualification."""
from fractions import Fraction as F
from itertools import product
import json, math, sys


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise RuntimeError('invalid input accepted')


def damage(k,beta,a,b,path):
    need(k>0 and beta>0 and 0<a<b,'invalid damage parameters')
    q=m=d=W=Q=F(0); changed=0
    for x,y in path:
        z=x*x+beta*y*y
        # Operator split: move at old stiffness, then update damage at fixed displacement.
        W+=k*(1-d)*(z-q)/2
        m=max(m,z)
        nxt=max(F(0),min(F(1),(m-a)/(b-a)))
        need(d<=nxt<=1,'damage irreversibility')
        Q+=k*(nxt-d)*z/2
        d=nxt; q=z
        stored=k*(1-d)*q/2
        need(W==stored+Q and Q>=0,'energy balance')
        memoryless=max(F(0),min(F(1),(q-a)/(b-a)))
        changed+=d!=memoryless
    return d,Q,W,changed


def heat(c1,c2,g,t1,t2,dt,n):
    need(c1>0 and c2>0 and g>0 and dt>0 and type(n) is int and n>0,'invalid heat parameters')
    E=c1*t1+c2*t2; first=(t1,t2)
    for _ in range(n):
        delta=(t1-t2)/(1+dt*g*(1/c1+1/c2))
        u=(E+c2*delta)/(c1+c2); v=(E-c1*delta)/(c1+c2)
        need(c1*u+c2*v==E and c1*(u-t1)==-dt*g*(u-v) and c2*(v-t2)==dt*g*(u-v),'heat residual')
        need(min(t1,t2)<=min(u,v)<=max(u,v)<=max(t1,t2),'overshoot')
        t1,t2=u,v
    exact=float(first[0]-first[1])*math.exp(-float(g*(1/c1+1/c2)*dt*n))
    return abs(float(t1-t2)-exact)


def actuator(lo,hi,cap,initial,cost,work,eta,path):
    need(lo<hi and 0<=initial<=cap and cap>=0 and 0<cost and 0<=work<=cost and 0<=eta<=1,'invalid actuator')
    state=False; stored=initial; supply=delivered=loss=spill=F(0); moves=blocked=0
    for signal,charge in path:
        need(charge>=0,'negative supply')
        supply+=charge; loss+=(1-eta)*charge
        received=eta*charge
        overflow=max(F(0),stored+received-cap)
        stored+=received-overflow; spill+=overflow
        target=True if signal>=hi else False if signal<=lo else state
        if target!=state:
            if stored>=cost:
                stored-=cost; delivered+=work; loss+=cost-work; moves+=1; state=target
            else:
                blocked+=1
        need(0<=stored<=cap and min(delivered,loss,spill)>=0,'invalid energy state')
        need(initial+supply==stored+delivered+loss+spill,'energy ledger')
    return moves,blocked,stored,delivered,loss,spill,state


def geometry(t,h,l):
    need(abs(t)<1 and h>l>0,'invalid geometry')
    w=2*l*(1-t*t)/(1+t*t); y=2*(h+2*l*t/(1+t*t))
    derivative=4*l*(1-t*t)/(1+t*t)**2
    return w,y,derivative


def run(lane):
    cases=contrast=extra=0; report={}
    if lane=='A':
        paths=[[(1,0),(0,1),(1,1),(0,0),(2,0),(0,0)],
               [(0,1),(1,0),(1,-1),(0,0),(0,2),(0,0)],
               [(1,1),(0,1),(-1,1),(0,0),(2,2),(0,0)]]
        for k,beta,a,b,path in product(map(F,[1,3]),map(F,[1,2]),map(F,[1,2]),map(F,[4,6]),paths):
            d,Q,W,m=damage(k,beta,a,b,path)
            need(W==Q and Q>=0,'closed path balance')
            cases+=len(path); contrast+=m; extra+=d==1
        # Identical final displacement, different past loading: memory cannot be inferred from current pose.
        fresh=damage(F(1),F(1),F(1),F(4),[(1,0)])
        prior=damage(F(1),F(1),F(1),F(4),[(2,0),(1,0)])
        need(fresh[0]==0 and prior[0]==1,'history witness')
        reject(lambda:damage(F(0),F(1),F(1),F(4),[]))
        reject(lambda:damage(F(1),F(-1),F(1),F(4),[]))
    elif lane=='B':
        ratios=[]; coarse=[]; fine=[]
        for c1,c2,g,initial in product(map(F,[1,2]),map(F,[1,3]),[F(1,4),F(1,2)],[(F(4),F(0)),(F(0),F(4))]):
            errors=[heat(c1,c2,g,*initial,F(1,n),n) for n in (4,8,16,32)]
            need(all(a>b>0 for a,b in zip(errors,errors[1:])),'nonconvergent error')
            ratios.append(errors[-2]/errors[-1]); coarse.append(errors[0]); fine.append(errors[-1]); cases+=4; extra+=1
        report=dict(finest_ratio_min=round(min(ratios),9),finest_ratio_max=round(max(ratios),9),max_coarse_error=round(max(coarse),9),max_fine_error=round(max(fine),9))
        reject(lambda:heat(F(0),F(1),F(1),F(1),F(0),F(1),1))
        reject(lambda:heat(F(1),F(1),F(1),F(1),F(0),F(0),1))
    elif lane=='C':
        signals=list(map(F,[0,3,2,0,3,2,0,3,0]))
        for cap,cost,eta,phase in product(map(F,[0,2,4]),map(F,[1,2]),[F(1,2),F(1)],range(3)):
            charges=[F(3) if i%3==phase else F(0) for i in range(len(signals))]
            out=actuator(F(0),F(3),cap,F(0),cost,cost/2,eta,list(zip(signals,charges)))
            base=actuator(F(0),F(3),cap,F(0),cost,cost/2,eta,list(zip(signals,[F(0)]*len(signals))))
            need(base[0]==0 and out[3]<=sum(charges),'regeneration bound')
            cases+=len(signals); contrast+=out[1]; extra+=out[0]
        early=actuator(F(0),F(3),F(1),F(0),F(1),F(1),F(1),[(F(3),F(1)),(F(0),F(0))])
        late=actuator(F(0),F(3),F(1),F(0),F(1),F(1),F(1),[(F(3),F(0)),(F(0),F(1))])
        need(early[0]==1 and late[0]==0,'charge ordering witness')
        reject(lambda:actuator(F(0),F(3),F(1),F(0),F(1),F(2),F(1),[]))
        reject(lambda:actuator(F(0),F(3),F(1),F(0),F(1),F(1),F(1),[(F(3),F(-1))]))
    elif lane=='D':
        errors=[]; ratios=[]
        for t,h,l,k in product([F(-1,2),F(-1,4),F(1,4),F(1,2)],map(F,[3,5]),map(F,[1,2]),map(F,[1,4])):
            w,y,J=geometry(t,h,l); K=k/J**2
            err=[]
            for e in [F(1,32),F(1,64),F(1,128)]:
                _,ym,_=geometry(t-e,h,l); _,yp,Jp=geometry(t+e,h,l)
                # Independent centered displacement slope; generalized spring energy = k*e^2/2.
                sec=(yp-ym)/(2*e); candidate=k/sec**2
                err.append(abs(candidate/K-1))
                force=k*e/Jp
                need(force*Jp==k*e,'virtual work')
                cases+=1
            need(err[0]>err[1]>err[2]>=0,'tangent convergence')
            errors.append(err[-1]); ratios.append(err[-2]/err[-1]); extra+=1
            w2,y2,_=geometry(t+F(1,128),h,l)
            negative=(w2-w)*(y2-y)>0
            need(negative==(t<0),'auxetic kinematic sign')
            contrast+=negative
            # Same geometry, arbitrarily different stiffness from generalized spring law.
            need((4*k/J**2)/K==4,'geometry is not stiffness')
        report=dict(max_finest_relative_error=round(float(max(errors)),9),min_refinement_ratio=round(float(min(ratios)),9),max_refinement_ratio=round(float(max(ratios)),9))
        reject(lambda:geometry(F(1),F(3),F(1)))
        reject(lambda:geometry(F(0),F(1),F(2)))
    else:
        raise ValueError('unknown lane')
    print(json.dumps(dict(lane=lane,cases=cases,contrast=contrast,extra=extra,negative_controls=2,**report),sort_keys=True))


if __name__=='__main__':
    run(sys.argv[1])
