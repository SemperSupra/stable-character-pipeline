"""Original spatial reciprocal contact patch: exact finite chain, not anatomical calibration."""
from fractions import Fraction as F
from itertools import product
import json

def need(ok,msg):
    if not ok: raise ValueError(msg)

def linear(A,b):
    n=len(b);a=[list(map(F,row))+[F(y)] for row,y in zip(A,b)]
    for j in range(n):
        pivot=next((k for k in range(j,n) if a[k][j]),None)
        need(pivot is not None,"singular KKT")
        a[j],a[pivot]=a[pivot],a[j]
        p=a[j][j];a[j]=[x/p for x in a[j]]
        for k in range(n):
            if k!=j and a[k][j]:
                q=a[k][j];a[k]=[x-q*y for x,y in zip(a[k],a[j])]
    return [row[-1] for row in a]

def solve(a,r,kb,kg,sb,sg):
    n=len(a)
    need(n>=2 and len(r)==n and min(kb,kg,sb,sg)>0,"invalid chain")
    h=F(1,n-1);w=[h/2]+[h]*(n-2)+[h/2]
    H=[[F(0)]*(2*n) for _ in range(2*n)]
    for block,k,s in ((0,kb,sb),(n,kg,sg)):
        for i in range(n):H[block+i][block+i]=k*w[i]
        for i in range(n-1):
            p,q=block+i,block+i+1;v=s/h
            H[p][p]+=v;H[q][q]+=v;H[p][q]-=v;H[q][p]-=v
    solutions=[]
    for mask in range(1<<n):
        act=[i for i in range(n) if mask>>i&1]
        m=len(act);A=[row+[F(0)]*m for row in H]+[[F(0)]*(2*n+m) for _ in act]
        rhs=[F(0)]*(2*n)+[a[i]-r[i] for i in act]
        for k,i in enumerate(act):
            j=2*n+k
            A[i][j]=1;A[n+i][j]=-1
            A[j][i]=-1;A[j][n+i]=1
        z=linear(A,rhs);u,v=z[:n],z[n:2*n]
        lam=[F(0)]*n
        for i,val in zip(act,z[2*n:]):lam[i]=val
        gaps=[r[i]+v[i]-a[i]-u[i] for i in range(n)]
        if min(gaps)<0 or min(lam)<0 or any(g*l for g,l in zip(gaps,lam)):continue
        solutions.append((u,v,lam,gaps))
    need(bool(solutions) and all(s==solutions[0] for s in solutions),"unique equilibrium")
    u,v,lam,gaps=solutions[0]
    def grad(d,k,s,i):
        return k*w[i]*d[i]+sum(s/h*(d[i]-d[j]) for j in (i-1,i+1) if 0<=j<n)
    need(all(grad(u,kb,sb,i)==-lam[i] and grad(v,kg,sg,i)==lam[i] for i in range(n)),"independent force residual")
    def energy(x,y):
        return sum(w[i]*(kb*x[i]**2+kg*y[i]**2)/2 for i in range(n))+sum((sb*(x[i+1]-x[i])**2+sg*(y[i+1]-y[i])**2)/(2*h) for i in range(n-1))
    e=energy(u,v)
    # Convex energy expansion and independent feasible perturbations.
    for i in range(n):
        for d in (F(-1,32),F(1,32)):
            x=u.copy();y=v.copy();x[i]+=d;y[i]+=d
            need(energy(x,y)>e,"common shift energy minimum")
        y=v.copy();y[i]+=F(1,32)
        need(energy(u,y)>e,"gap expansion energy minimum")
    need(-sum(kb*wi*ui for wi,ui in zip(w,u))==sum(lam)==sum(kg*wi*vi for wi,vi in zip(w,v)),"integrated reciprocity")
    return u,v,lam,gaps,e

def run():
    rows=[];uncoupled=0;oneway=0;uniform=0;stations=0
    for n,kb,kg,s,mode in product((3,5),map(F,(1,4)),map(F,(1,3)),(F(1,2),F(2)),("tight","slack","mixed")):
        a=[F(1)]*n
        r=[F(3,4)]*n if mode=="tight" else [F(5,4)]*n if mode=="slack" else [F(3,4)+F(i,2*(n-1)) for i in range(n)]
        u,v,lam,g,e=solve(a,r,kb,kg,s,s*2)
        stations+=n
        if mode=="tight":
            need(all(x==-kg*F(1,4)/(kb+kg) for x in u) and all(y==kb*F(1,4)/(kb+kg) for y in v),"uniform mesh transfer")
            uniform+=1
        if mode=="slack":need(all(x==0 for x in u+v+lam) and e==0,"slack")
        local=[-kg*max(F(0),aa-rr)/(kb+kg) for aa,rr in zip(a,r)]
        uncoupled+=u!=local
        oneway+=sum(lam)>0
        rows.append(dict(n=n,kb=str(kb),kg=str(kg),coupling=str(s),mode=mode,contacts=sum(l>0 for l in lam),force=str(sum(lam)),energy=str(e),max_body_shift=str(max(abs(x) for x in u))))
    try:solve([F(1)]*3,[F(1)]*2,F(1),F(1),F(1),F(1))
    except ValueError:pass
    else:raise RuntimeError("missing vertex accepted")
    try:solve([F(1)]*3,[F(1)]*3,F(0),F(1),F(1),F(1))
    except ValueError:pass
    else:raise RuntimeError("zero stiffness accepted")
    need(uncoupled>0 and uniform==16 and oneway>0,"controls")
    print(json.dumps(dict(lane="spatial",cases=len(rows),stations=stations,uniform_tight=uniform,spatial_differs_from_local=uncoupled,loaded_reciprocal_cases=oneway,negative_controls=2,rows=rows),sort_keys=True))

if __name__=="__main__":run()
