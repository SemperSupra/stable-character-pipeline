#!/usr/bin/env python3
"""Original convex nonlinear tension-only spring graph with unilateral plane contact.

Not a constitutive cloth model: compression, bending, friction and self-contact
are absent. Strong convexity of the inertial term gives a KKT energy bound.
"""
import json, math, random, statistics, sys

def require(c,m):
    if not c:raise RuntimeError(m)

def build(seed,nx,ny,k,load):
    r=random.Random(seed)
    rest=[(.06*i,.06*j,.18) for j in range(ny) for i in range(nx)]
    pins={j*nx for j in range(ny)}
    mass=[r.uniform(.7,1.3) for _ in rest]
    target=[(p[0]+.08*(i%nx)/(nx-1),p[1]+r.uniform(-.01,.01),p[2]-load*(i%nx)/(nx-1)+r.uniform(-.01,.01)) if i not in pins else p for i,p in enumerate(rest)]
    edges=set()
    for j in range(ny-1):
        for i in range(nx-1):
            a=j*nx+i;b=a+1;c=a+nx;d=c+1
            for tri in ((a,b,d),(a,d,c)) if (i+j+seed)%2 else ((a,b,c),(b,d,c)):
                edges.update(tuple(sorted((tri[t],tri[(t+1)%3]))) for t in range(3))
    edges=[(a,b,math.dist(rest[a],rest[b]),k*r.uniform(.8,1.2)) for a,b in sorted(edges)]
    D=mass[:]
    for a,b,L,K in edges:D[a]+=2*K;D[b]+=2*K
    return rest,pins,mass,target,edges,D

def project(s,x,floor):
    rest,pins,*_=s
    return [rest[i] if i in pins else (p[0],p[1],max(floor,p[2])) for i,p in enumerate(x)]

def objective(s,x):
    rest,pins,mass,target,edges,D=s
    E=0.;g=[[0.,0.,0.] for _ in x]
    for i,(p,y,m) in enumerate(zip(x,target,mass)):
        if i in pins:continue
        d=[a-b for a,b in zip(p,y)]
        E+=.5*m*sum(v*v for v in d);g[i]=[m*v for v in d]
    for a,b,L,K in edges:
        d=[x[a][t]-x[b][t] for t in range(3)]
        length=math.dist(x[a],x[b])  # Same norm convention as rest-length construction.
        if length<=L:continue
        E+=.5*K*(length-L)**2
        scale=K*(length-L)/length
        for t in range(3):
            f=scale*d[t]
            if a not in pins:g[a][t]+=f
            if b not in pins:g[b][t]-=f
    require(math.isfinite(E) and all(math.isfinite(v) for p in g for v in p),"nonfinite objective")
    return E,g

def independent_energy(s,x):
    _,pins,mass,target,edges,_=s
    return .5*(math.fsum(mass[i]*math.dist(x[i],target[i])**2 for i in range(len(x)) if i not in pins)+
               math.fsum(K*max(0.,math.hypot(*(u-v for u,v in zip(x[a],x[b])))-L)**2 for a,b,L,K in edges))

def certificate(s,x,floor):
    _,pins,mass,_,_,_=s
    E,g=objective(s,x)
    require(x==project(s,x,floor),"infeasible certificate")
    residual=0.
    for i,p in enumerate(x):
        if i in pins:continue
        for t in range(3):
            z=g[i][t]
            if t==2 and p[2]==floor:z=min(0.,z)
            residual+=z*z
    mu=min(mass[i] for i in range(len(x)) if i not in pins)
    return E,residual/(2*mu),math.sqrt(residual)

def solve(s,floor,method,budgets,reference=False):
    rest,pins,mass,target,edges,D=s
    x=project(s,target,floor);y=x[:]
    metric=[max(D)]*len(D) if method=="global" else D
    mu=min(mass[i]/metric[i] for i in range(len(D)) if i not in pins)
    beta=(1-math.sqrt(mu))/(1+math.sqrt(mu)) if method=="accelerated_diag" else 0.
    calls=0;out={};reference_checks=0
    for n in range(1,max(budgets)+1):
        _,g=objective(s,y);calls+=1
        z=project(s,[tuple(p[t]-g[i][t]/metric[i] for t in range(3)) for i,p in enumerate(y)],floor)
        y=[tuple(z[i][t]+beta*(z[i][t]-x[i][t]) for t in range(3)) for i in range(len(z))]
        x=z
        if n in budgets or (reference and n%32==0):
            E,bound,res=certificate(s,x,floor);reference_checks+=1
            rec={"energy":E,"gap_upper":bound,"kkt_residual":res,"gradient_calls":calls,"diagnostic_calls":reference_checks}
            if reference and bound<1e-10*max(1.,E):return x,rec
            if n in budgets:out[str(n)]=rec
    if reference:return x,rec
    return x,out

def main():
    seed=int(sys.argv[1]);floor=0.;rows=[];fdmax=0.;emax=0.
    for nx,ny in ((4,4),(6,5)):
        for k in (.5,8.,64.):
            for load in (.22,.42):
                s=build(seed+100*nx+int(k*10)+int(load*100),nx,ny,k,load)
                rest,pins,mass,target,edges,D=s
                x0=project(s,target,floor);E0,g0=objective(s,x0)
                emax=max(emax,abs(E0-independent_energy(s,x0)))
                for i,t in ((1,0),(nx-1,2),(len(rest)-1,1)):
                    h=1e-6
                    a=[list(p) for p in x0];b=[list(p) for p in x0]
                    a[i][t]+=h;b[i][t]-=h
                    fd=(independent_energy(s,a)-independent_energy(s,b))/(2*h)
                    fdmax=max(fdmax,abs(fd-g0[i][t]))
                    require(abs(fd-g0[i][t])<1e-5*max(1.,abs(fd)),"FD gradient")
                xstar,ref=solve(s,floor,"accelerated_diag",(8192,),True)
                require(ref["gap_upper"]<1e-10*max(1.,ref["energy"]),"reference not certified")
                require(abs(ref["energy"]-independent_energy(s,xstar))<1e-9,"reference independent energy")
                denominator=E0-ref["energy"]
                require(denominator>1e-8,"trivial fixture")
                methods={}
                for method in ("global","diag","accelerated_diag"):
                    x,rec=solve(s,floor,method,(8,32,128))
                    for budget,v in rec.items():
                        require(v["gradient_calls"]==int(budget),"budget mismatch")
                        delta=v["energy"]-ref["energy"]
                        require(delta>=-ref["gap_upper"]-1e-10,"certified lower bound contradiction")
                        v["gap_ratio_upper"]=(max(0.,delta)+ref["gap_upper"])/denominator
                    require(x==project(s,x,floor),"infeasible result")
                    methods[method]=rec
                active=sum(p[2]==floor for i,p in enumerate(xstar) if i not in pins)
                taut=sum(math.dist(xstar[a],xstar[b])>L for a,b,L,K in edges)
                rows.append(dict(nx=nx,ny=ny,k=k,load=load,reference=ref,active=active,taut=taut,edge_count=len(edges),methods=methods))
    # Negative: deliberately remove floor on low-tension high-load fixture.
    s=build(seed+99,4,4,.5,.42)
    free,ref=solve(s,-math.inf,"accelerated_diag",(8192,),True)
    require(ref["gap_upper"]<1e-10*max(1.,ref["energy"]) and min(p[2] for p in free)<-.02,"contact-off negative")
    rest,pins,mass,_,edges,D=s
    rest_s=(rest,pins,mass,rest,edges,D)
    E,bound,res=certificate(rest_s,rest,0.)
    require(E==0 and bound==0,"rest stationarity")
    shifted=list(rest);i=max(set(range(len(rest)))-pins);p=shifted[i]
    shifted[i]=(p[0]+.001,p[1],p[2])
    Ebad,badbound,_=certificate(rest_s,shifted,0.)
    require(Ebad>1e-8 and badbound>1e-8,"displaced-rest negative")
    require(len(rows)==12 and emax<1e-9 and any(r["active"]>0 for r in rows) and any(r["taut"]<r["edge_count"] for r in rows),"coverage")
    summary={}
    for b in ("8","32","128"):
        summary[b]={m:{"median":statistics.median(r["methods"][m][b]["gap_ratio_upper"] for r in rows),
                       "worst":max(r["methods"][m][b]["gap_ratio_upper"] for r in rows)}
                    for m in ("global","diag","accelerated_diag")}
        summary[b]["accel_beats_diag"]=sum(r["methods"]["accelerated_diag"][b]["energy"]<r["methods"]["diag"][b]["energy"] for r in rows)
    print("CONTACT_OPTIMIZER_RECEIPT_BEGIN")
    print(json.dumps({"scope":"convex nonlinear tension-only graph plus inertia and plane contact; not physical cloth","seed":seed,"cases":len(rows),"fd_gradient_max":fdmax,"independent_energy_error":emax,
        "max_reference_gap_upper":max(r["reference"]["gap_upper"] for r in rows),"contact_off_min_z":min(p[2] for p in free),"rest_stationarity":True,"displaced_rest_negative":True,
        "summary":summary,"rows":rows},sort_keys=True))
    print("CONTACT_OPTIMIZER_RECEIPT_END")

if __name__=="__main__":main()
