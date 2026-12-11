"""Original 3D small-strain tetrahedral elasticity + deformable normal wearable interface."""
from fractions import Fraction as F
from itertools import product, permutations
from pathlib import Path
import json, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"wearable-r32-spatial-qualification-20261211"))
from spatial import linear

def need(ok,msg):
    if not ok: raise ValueError(msg)
def det(a,b,c):
    return a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def mesh(nz):
    need(type(nz) is int and nz in (1,2),"unsupported mesh")
    keys=list(product(range(2),range(2),range(nz+1)))
    index={p:i for i,p in enumerate(keys)}
    points=[(F(x),F(y),F(z,nz)) for x,y,z in keys]
    tets=[]
    for z in range(nz):
        for perm in permutations(range(3)):
            q=[0,0,z];ids=[index[tuple(q)]]
            for a in perm:
                q[a]+=1;ids.append(index[tuple(q)])
            p=[points[i] for i in ids]
            V=abs(det(sub(p[1],p[0]),sub(p[2],p[0]),sub(p[3],p[0])))/6
            A=[[F(1),*x] for x in p]
            grads=[linear(A,[int(i==j) for j in range(4)])[1:] for i in range(4)]
            need(V>0 and all(sum(g[d] for g in grads)==0 for d in range(3)),"basis")
            tets.append((ids,V,grads))
    need(sum(v for _,v,_ in tets)==1,"mesh volume")
    top=[i for i,p in enumerate(points) if p[2]==1]
    weights={i:F(0) for i in top}
    for ids,V,grads in tets:
        face=[i for i in ids if i in weights]
        if len(face)==3:
            a,b,c=(points[i] for i in face)
            area=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
            for i in face:weights[i]+=area/3
    need(sum(weights.values())==1 and min(weights.values())>0,"face weights")
    return points,tets,top,[weights[i] for i in top]
def build(nz,L,mu,kg,mode):
    need(mu>0 and L>=0 and kg>0 and mode in ("fixed_lateral","free_lateral"),"parameters")
    pts,tets,top,w=mesh(nz)
    dofs=[(i,a) for i,p in enumerate(pts) if p[2]>0 for a in range(3) if mode=="free_lateral" or a==2]
    ids={q:i for i,q in enumerate(dofs)};N=len(dofs)
    K=[[F(0)]*N for _ in range(N)]
    for tet,V,g in tets:
        for i,j in product(range(4),repeat=2):
            for a,b in product(range(3),repeat=2):
                ia,ib=ids.get((tet[i],a)),ids.get((tet[j],b))
                if ia is not None and ib is not None:
                    K[ia][ib]+=V*(L*g[i][a]*g[j][b]+mu*((dot(g[i],g[j]) if a==b else 0)+g[i][b]*g[j][a]))
    G=[[kg*w[i] if i==j else F(0) for j in range(4)] for i in range(4)]
    for i,j in ((0,1),(0,2),(1,3),(2,3)):
        for p,q,v in ((i,i,F(1)),(j,j,F(1)),(i,j,F(-1)),(j,i,F(-1))):G[p][q]+=v
    bidx=[ids[(i,2)] for i in top]
    B=[linear(K,[int(k==j) for k in range(N)]) for j in bidx]
    W=[linear(G,[int(k==j) for k in range(4)]) for j in range(4)]
    C=[[B[j][bidx[i]]+W[j][i] for j in range(4)] for i in range(4)]
    return pts,tets,top,w,dofs,K,G,B,W,C
def solve(setup,L,mu,kg,rest,mode):
    pts,tets,top,w,dofs,K,G,B,W,C=setup
    need(len(rest)==4,"rest census")
    sol=[]
    for mask in range(16):
        ix=[i for i in range(4) if mask>>i&1]
        lam=[F(0)]*4
        if ix:
            z=linear([[C[i][j] for j in ix] for i in ix],[1-rest[i] for i in ix])
            for i,v in zip(ix,z):lam[i]=v
        gap=[rest[i]-1+dot(C[i],lam) for i in range(4)]
        if min(lam)>=0 and min(gap)>=0 and all(x*y==0 for x,y in zip(lam,gap)):sol.append((lam,gap))
    need(sol and all(x==sol[0] for x in sol),"unique contact equilibrium")
    lam,gap=sol[0]
    u=[-sum(B[j][i]*lam[j] for j in range(4)) for i in range(len(dofs))]
    v=[sum(W[j][i]*lam[j] for j in range(4)) for i in range(4)]
    U=[[F(0)]*3 for _ in pts]
    for (i,d),x in zip(dofs,u):U[i][d]=x
    # Independent element stress integration, not K*u.
    force=[[F(0)]*3 for _ in pts];E=F(0);maxstrain=F(0)
    for tet,V,g in tets:
        A=[[sum(U[tet[k]][i]*g[k][j] for k in range(4)) for j in range(3)] for i in range(3)]
        eps=[[(A[i][j]+A[j][i])/2 for j in range(3)] for i in range(3)]
        tr=sum(eps[i][i] for i in range(3));maxstrain=max(maxstrain,max(abs(x) for r in eps for x in r))
        S=[[2*mu*eps[i][j]+(L*tr if i==j else 0) for j in range(3)] for i in range(3)]
        E+=V*sum(S[i][j]*eps[i][j] for i,j in product(range(3),repeat=2))/2
        for k,idx in enumerate(tet):
            for d in range(3):force[idx][d]+=V*dot(S[d],g[k])
    need(maxstrain<F(1,10),"outside small strain")
    expected={i:-lam[j] for j,i in enumerate(top)}
    need(all(force[i][d]==(expected.get(i,0) if d==2 else 0) for i,d in dofs),"independent FEM equilibrium")
    need(all(sum(f[d] for f in force)==0 for d in range(3)),"global force")
    need(sum(force[i][2] for i,p in enumerate(pts) if p[2]==0)==sum(lam),"bottom reaction")
    need(all(dot(G[i],v)==lam[i] and rest[i]+v[i]-1-U[top[i]][2]==gap[i] for i in range(4)),"garment/contact")
    Eg=dot(v,[dot(row,v) for row in G])/2
    need(2*(E+Eg)==sum(l*(1-r) for l,r in zip(lam,rest)),"energy work")
    return U,v,lam,gap,E+Eg,maxstrain

def main():
    cases=loaded=patch=slack=free_difference=0;worst=F(0);elements=0
    rests={"tight":[F(49,50)]*4,"slack":[F(51,50)]*4,"mixed":[F(49,50),F(99,100),F(101,100),F(51,50)]}
    for nz,L,kg in product((1,2),map(F,(0,2)),map(F,(2,5))):
        for name,r in rests.items():
            previous=None
            for mode in ("fixed_lateral","free_lateral"):
                setup=build(nz,L,F(1),kg,mode)
                U,v,lam,gap,E,s=solve(setup,L,F(1),kg,r,mode)
                cases+=1;elements+=len(setup[1]);loaded+=sum(lam)>0;worst=max(worst,s)
                if name=="slack":
                    need(E==0 and sum(lam)==0,"slack")
                    slack+=1
                if name=="tight" and (mode=="fixed_lateral" or L==0):
                    M=L+2;d=-kg*(1-r[0])/(M+kg)
                    need(all(q[2]==d*p[2] for p,q in zip(setup[0],U)),"homogeneous displacement patch")
                    need(all(x==M*(-d)*w for x,w in zip(lam,setup[3])),"homogeneous traction patch")
                    patch+=1
                total=sum(lam)
                if previous is not None:
                    free_difference+=total!=previous
                previous=total
    for args in ((0,F(0),F(1),F(1),"fixed_lateral"),(1,F(0),F(0),F(1),"fixed_lateral")):
        try:build(*args)
        except ValueError:pass
        else:raise RuntimeError("invalid input accepted")
    need(loaded>0 and free_difference>0,"controls")
    print(json.dumps(dict(lane="fem_contact",cases=cases,element_observations=elements,loaded=loaded,slack=slack,homogeneous_patch=patch,free_vs_fixed_force_differences=free_difference,max_abs_small_strain=float(worst),negative_controls=2),sort_keys=True))
if __name__=="__main__":main()
