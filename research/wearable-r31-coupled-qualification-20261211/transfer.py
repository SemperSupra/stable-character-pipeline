"""Original 1D axial multilayer patch test; no real fabric calibration."""
from fractions import Fraction as F
from itertools import product
import json

def need(ok,msg):
    if not ok: raise ValueError(msg)

def mesh(layers,partition):
    cells=[]
    for (length,E,area,rho),weights in zip(layers,partition):
        need(length>0 and E>0 and area>0 and rho>0 and bool(weights) and all(w>0 for w in weights),"invalid layer")
        for w in weights:
            dx=length*w/sum(weights)
            cells.append((dx,E*area/dx,rho*area*dx))
    need(len(layers)==len(partition),"missing partition")
    return cells

def solve(stiffness,d):
    # Independent exact assembled nodal stiffness system, Dirichlet end displacement.
    need(bool(stiffness) and all(k>0 for k in stiffness),"invalid stiffness")
    n=len(stiffness)-1
    A=[[F(0) for _ in range(n+1)] for _ in range(n)]
    for i in range(n):
        A[i][i]=stiffness[i]+stiffness[i+1]
        if i>0:A[i][i-1]=-stiffness[i]
        if i+1<n:A[i][i+1]=-stiffness[i+1]
        else:A[i][-1]=stiffness[i+1]*d
    for i in range(n):
        pivot=A[i][i]
        need(pivot>0,"invalid pivot")
        A[i]=[x/pivot for x in A[i]]
        for j in range(i+1,n):
            q=A[j][i]
            A[j]=[x-q*y for x,y in zip(A[j],A[i])]
    u=[F(0)]*n
    for i in reversed(range(n)):
        u[i]=A[i][-1]-sum(A[i][j]*u[j] for j in range(i+1,n))
    u=[F(0)]+u+[d]
    force=[k*(b-a) for k,a,b in zip(stiffness,u,u[1:])]
    need(all(f==force[0] for f in force),"nodal residual")
    energy=sum(k*(b-a)**2/2 for k,a,b in zip(stiffness,u,u[1:]))
    need(energy==force[0]*d/2,"work residual")
    return force[0],energy

def run():
    partitions=[([1],[1],[1]),([1,1],[1,1],[1,1]),([1,3],[2,1,4],[1,4,2,1]),([1,2,5,1],[1],[3,2])]
    cases=bad=0;worst=F(0);census=[]
    for E,area,disp in product(map(F,[2,7,17]),map(F,[1,3]),[F(-1,20),F(1,20),F(1,10)]):
        layers=[(F(1),E,area,F(2)),(F(2),E*3,area*2,F(1)),(F(1,2),E/2,area,F(4))]
        ref=disp/sum(l/(e*a) for l,e,a,r in layers)
        mass=sum(l*a*r for l,e,a,r in layers)
        for part in partitions:
            cells=mesh(layers,part)
            force,energy=solve([k for _,k,_ in cells],disp)
            need(force==ref and sum(m for _,_,m in cells)==mass,"mesh transfer")
            # Deliberately wrong: assign one fixed whole-layer stiffness to every cell.
            wrong=[e*a/l for (l,e,a,r),w in zip(layers,part) for _ in w]
            wf,_=solve(wrong,disp)
            drift=abs(wf/ref-1)
            bad+=drift>0;worst=max(worst,drift);cases+=1
    for fn in (lambda:mesh([(F(1),F(0),F(1),F(1))],([1],)),
               lambda:mesh([(F(1),F(1),F(1),F(1))],([0],)),
               lambda:solve([F(0)],F(1))):
        try:fn()
        except ValueError:pass
        else:raise RuntimeError("negative accepted")
    print(json.dumps(dict(lane="transfer",profiles=18,partitions=4,cases=cases,wrong_fixed_element_drift=bad,max_relative_drift=str(worst),negative_controls=3),sort_keys=True))

if __name__=="__main__":run()
