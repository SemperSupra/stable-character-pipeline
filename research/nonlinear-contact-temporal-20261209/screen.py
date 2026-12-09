#!/usr/bin/env python3
"""Original nonlinear 3D spring patch, curvature surrogate, hard plane and temporal starts."""
import json, math, sys, statistics

BUDGETS=(8,24,64)
METHODS=("cold","previous","extrapolated")
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def sq(v): return math.fsum(x*x for x in v)
def norm(v): return math.sqrt(sq(v))
def make(n,k,bend):
    h=.09
    rest=[(i*h,j*h,.18) for j in range(n) for i in range(n)]
    pins={0,n-1}; edges=set()
    faces=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1
            if (i+j)%2: faces.extend(((a,b,c),(b,d,c)))
            else: faces.extend(((a,b,d),(a,d,c)))
    for f in faces:
        for i,j in zip(f,(f[1],f[2],f[0])): edges.add(tuple(sorted((i,j))))
    links=[(i,j,norm([rest[i][c]-rest[j][c] for c in range(3)])) for i,j in sorted(edges)]
    bends=[]
    for j in range(n):
        for i in range(1,n-1): bends.append((j*n+i-1,j*n+i,j*n+i+1))
    for j in range(1,n-1):
        for i in range(n): bends.append(((j-1)*n+i,j*n+i,(j+1)*n+i))
    mass=4.; diag=[mass]*len(rest)
    for i,j,_ in links: diag[i]+=k;diag[j]+=k
    for i,j,l in bends: diag[i]+=bend;diag[j]+=4*bend;diag[l]+=bend
    return dict(n=n,rest=rest,pins=pins,links=links,bends=bends,k=k,bend=bend,mass=mass,diag=diag,faces=faces)
def project(m,x,contact=True):
    y=list(x)
    for i,p in enumerate(m["rest"]):
        if i in m["pins"]: y[3*i:3*i+3]=p
        elif contact:y[3*i+2]=max(0.,y[3*i+2])
    return y
def target(m,lane,frame):
    # Prescribed inertial/position targets, not a time integration law.
    vertical=([.16,.11,.045,-.025,-.09,-.13] if lane=="ramp" else [.10,-.04,-.13,-.07,.04,-.10])[frame]
    shear=([0.,.008,.016,.024,.016,.0] if lane=="ramp" else [0.,.02,-.015,.025,-.02,.01])[frame]
    out=[]
    for x,y,z in m["rest"]:
        out.extend((x+shear*y/max(.09,(m["n"]-1)*.09),y,vertical))
    return out
def evaluate(m,x,t,with_grad=True):
    mass=m["mass"];k=m["k"];kb=m["bend"]
    d=[a-b for a,b in zip(x,t)];e=.5*mass*sq(d)
    g=[mass*v for v in d] if with_grad else None
    for i,j,L in m["links"]:
        a=3*i;b=3*j
        delta=[x[a+c]-x[b+c] for c in range(3)]
        l=norm(delta)
        require(l>1e-10,"collapsed edge derivative")
        e+=.5*k*(l-L)**2
        if with_grad:
            f=k*(l-L)/l
            for c in range(3):
                g[a+c]+=f*delta[c];g[b+c]-=f*delta[c]
    for i,j,l in m["bends"]:
        a=3*i;b=3*j;c=3*l
        q=[x[a+u]-2*x[b+u]+x[c+u] for u in range(3)]
        e+=.5*kb*sq(q)
        if with_grad:
            for u in range(3):
                v=kb*q[u];g[a+u]+=v;g[b+u]-=2*v;g[c+u]+=v
    require(math.isfinite(e),"nonfinite energy")
    return e,g
def independent_energy(m,x,t):
    # Independent term-wise implementation (no call to the candidate evaluator).
    total=math.fsum(.5*m["mass"]*(v-u)**2 for v,u in zip(x,t))
    points=[x[3*i:3*i+3] for i in range(len(m["rest"]))]
    total+=math.fsum(.5*m["k"]*(math.dist(points[i],points[j])-L)**2 for i,j,L in m["links"])
    total+=math.fsum(.5*m["bend"]*(points[i][c]+points[l][c]-2*points[j][c])**2 for i,j,l in m["bends"] for c in range(3))
    return total
def residual(m,x,g,contact):
    p=project(m,[a-b for a,b in zip(x,g)],contact)
    return max(abs(a-b) for a,b in zip(x,p))
def metrics(m,x,t,contact):
    e,g=evaluate(m,x,t);z=[x[3*i+2] for i in range(len(m["rest"]))]
    drift=max(math.dist(x[3*i:3*i+3],m["rest"][i]) for i in m["pins"])
    return dict(energy=e,kkt=residual(m,x,g,contact),penetration_m=max(0.,-min(z)),active_vertices=sum(a<1e-9 for a in z),anchor_drift_m=drift)
def solve(m,x,t,steps,contact=True,tol=2e-7,checkpoints=()):
    x=project(m,x,contact);calls=0;ecalls=0;history={};last_e=None
    for it in range(1,steps+1):
        e,g=evaluate(m,x,t);calls+=1
        if last_e is not None:require(e<=last_e+1e-11,"energy increased")
        last_e=e
        if residual(m,x,g,contact)<=tol:
            for b in checkpoints:
                if b not in history:history[b]=metrics(m,x,t,contact)|dict(gradient_calls=calls,energy_only_calls=ecalls)
            return x,history,calls,ecalls
        direction=[g[i]/m["diag"][i//3] for i in range(len(g))]
        alpha=1.
        for _ in range(28):
            y=project(m,[a-alpha*b for a,b in zip(x,direction)],contact)
            ey,_=evaluate(m,y,t,False);ecalls+=1
            descent=math.fsum(a*(b-c) for a,b,c in zip(g,y,x))
            if ey<=e+1e-4*descent+1e-14:
                break
            alpha*=.5
        else:raise RuntimeError("line search exhausted")
        require(ey<=e+1e-12,"accepted energy increase")
        x=y
        if it in checkpoints:history[it]=metrics(m,x,t,contact)|dict(gradient_calls=calls,energy_only_calls=ecalls)
    return x,history,calls,ecalls
def reference(m,t,previous):
    cold=project(m,t)
    a,_,ac,ae=solve(m,cold,t,2200,tol=2e-8)
    b,_,bc,be=solve(m,previous if previous is not None else [v for p in m["rest"] for v in p],t,2200,tol=2e-8)
    ma,mb=metrics(m,a,t,True),metrics(m,b,t,True)
    require(max(ma["kkt"],mb["kkt"])<=1e-6,"reference not stationary")
    disagreement=abs(ma["energy"]-mb["energy"])
    positional=max(abs(x-y) for x,y in zip(a,b))
    agree=disagreement<=1e-8 and positional<=2e-5
    best,stats=(a,ma) if ma["energy"]<=mb["energy"] else (b,mb)
    return best,stats|dict(two_start_energy_disagreement=disagreement,two_start_position_disagreement_m=positional,reference_agreement=agree,gradient_calls=ac+bc,energy_only_calls=ae+be)
def sequence(n,k,bend,lane):
    m=make(n,k,bend)
    previous_ref=None;hist={name:[] for name in METHODS};rows=[];fdmax=0.;echeck=0.;mutant=0.
    for frame in range(6):
        t=target(m,lane,frame);cold=project(m,t)
        ref,ref_stats=reference(m,t,previous_ref);previous_ref=ref
        e,g=evaluate(m,ref,t);echeck=max(echeck,abs(e-independent_energy(m,ref,t)))
        for index in (3*(n+1),3*(n+1)+2,len(ref)-1):
            a=ref[:];b=ref[:];a[index]+=1e-6;b[index]-=1e-6
            err=abs((independent_energy(m,a,t)-independent_energy(m,b,t))/2e-6-g[index])
            fdmax=max(fdmax,err);require(err<1e-6*max(1.,abs(g[index])),"finite difference")
        treatments={}
        for name in METHODS:
            history=hist[name]
            start=cold
            if name!="cold" and history:start=history[-1]
            if name=="extrapolated" and len(history)>=2:
                start=[2*a-b for a,b in zip(history[-1],history[-2])]
            result,stats,_,_=solve(m,start,t,64,checkpoints=BUDGETS)
            history.append(result)
            require(set(stats)==set(BUDGETS),"missing budget receipt")
            for budget,v in stats.items():
                require(v["penetration_m"]==0 and v["anchor_drift_m"]==0,"contact/anchor boundary violation")
                v["energy_gap"]=v["energy"]-ref_stats["energy"]
            treatments[name]=stats
        if frame==2 or frame==5:
            nofloor,_,_,_=solve(m,cold,t,600,False,tol=2e-7)
            mutant=max(mutant,metrics(m,nofloor,t,False)["penetration_m"])
        rows.append(dict(frame=frame,reference=ref_stats,methods=treatments))
    require(echeck<1e-8,"independent energy mismatch")
    require(mutant>1e-3,"disabled contact negative not detected")
    return dict(n=n,stretch=k,bend=bend,frames=rows,fd_max_abs=fdmax,energy_check_max=echeck,contact_disabled_max_penetration_m=mutant)

def main():
    lane=sys.argv[1];require(lane in ("ramp","reversal"),"lane")
    cases=[sequence(n,k,b,lane) for n in (4,5) for k in (2.,8.) for b in (.15,.65)]
    rows=[f for c in cases for f in c["frames"]]
    eligible=[f for f in rows if f["frame"]>0 and f["reference"]["reference_agreement"]]
    summary={}
    for b in BUDGETS:
        summary[str(b)]={}
        for method in METHODS:
            vals=[f["methods"][method][b] for f in eligible]
            summary[str(b)][method]={"median_energy_gap":statistics.median(v["energy_gap"] for v in vals) if vals else None,
              "median_kkt":statistics.median(v["kkt"] for v in vals) if vals else None,
              "energy_only_calls":sum(v["energy_only_calls"] for v in vals),
              "gradient_calls":sum(v["gradient_calls"] for v in vals),
              "wins_vs_cold":sum(f["methods"][method][b]["energy_gap"]<f["methods"]["cold"][b]["energy_gap"]-1e-12 for f in eligible)}
    print("RECEIPT_BEGIN")
    print(json.dumps({"scope":"quasi-static nonlinear original 3D spring patch with second-difference bending surrogate and hard plane; not calibrated cloth or continuous collision",
       "lane":lane,"sequences":len(cases),"frames":len(rows),"eligible_temporal_frames":len(eligible),
       "reference_agreement_frames":sum(f["reference"]["reference_agreement"] for f in rows),
       "active_contact_frames":sum(f["reference"]["active_vertices"]>0 for f in rows),
       "max_reference_kkt":max(f["reference"]["kkt"] for f in rows),
       "max_reference_energy_disagreement":max(f["reference"]["two_start_energy_disagreement"] for f in rows),
       "max_reference_position_disagreement_m":max(f["reference"]["two_start_position_disagreement_m"] for f in rows),
       "max_fd_error":max(c["fd_max_abs"] for c in cases),"max_independent_energy_discrepancy":max(c["energy_check_max"] for c in cases),
       "contact_off_max_penetration_m":max(c["contact_disabled_max_penetration_m"] for c in cases),"summary":summary,"cases":cases},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":main()
