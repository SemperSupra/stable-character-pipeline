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


# Count every candidate energy/gradient evaluation, including selection and final
# diagnostics; reference and independent audit evaluations are outside each budget.
TOTAL_BUDGETS=(24,64,128)
SELECT_METHODS=("cold","previous","extrapolated","energy_selector")
def budget_solve(m,starts,t,budget,selector):
    starts=[project(m,x) for x in starts]
    if not starts or budget<2+len(starts):raise ValueError("budget/start count")
    g_calls=e_calls=0
    selected=0
    if selector:
        energies=[evaluate(m,x,t,False)[0] for x in starts]
        e_calls+=len(starts)
        selected=min(range(len(starts)),key=lambda i:(energies[i],i))
    else:energies=None
    x=starts[selected]
    # One evaluation reserved for the terminal gradient+energy receipt.
    while g_calls+e_calls+2<budget:
        e,g=evaluate(m,x,t);g_calls+=1
        if residual(m,x,g,True)<=2e-7:break
        d=[g[i]/m["diag"][i//3] for i in range(len(g))]
        alpha=1.;accepted=False
        for _ in range(28):
            if g_calls+e_calls>=budget-1:break
            y=project(m,[a-alpha*b for a,b in zip(x,d)])
            ey,_=evaluate(m,y,t,False);e_calls+=1
            descent=math.fsum(a*(b-c) for a,b,c in zip(g,y,x))
            if ey<=e+1e-4*descent+1e-14:
                require(ey<=e+1e-12,"selector energy increase")
                x=y;accepted=True;break
            alpha*=.5
        if not accepted:break
    e,g=evaluate(m,x,t);g_calls+=1
    require(g_calls+e_calls<=budget,"budget overrun")
    require(project(m,x)==x,"selector contact/anchor")
    require(abs(e-independent_energy(m,x,t))<1e-8,"selector independent energy")
    if energies is not None:
        audit=[independent_energy(m,v,t) for v in starts]
        require(max(abs(a-b) for a,b in zip(audit,energies))<1e-8,"selector energy audit")
        require(audit[selected]<=min(audit)+1e-12,"selector not minimal")
    return x,dict(energy=e,kkt=residual(m,x,g,True),gradient_calls=g_calls,energy_only_calls=e_calls,
                  total_calls=g_calls+e_calls,selected_index=selected,selection_energy_calls=len(starts) if selector else 0,
                  selection_energies=energies)
def selector_experiment(lane):
    records=[]
    for n in (4,5):
        for k in (2.,8.):
            for bend in (.15,.65):
                m=make(n,k,bend);last_ref=None
                histories={(b,name):[] for b in TOTAL_BUDGETS for name in SELECT_METHODS}
                for frame in range(6):
                    t=target(m,lane,frame);cold=project(m,t)
                    ref,rs=reference(m,t,last_ref);last_ref=ref
                    require(rs["reference_agreement"],"selector reference agreement")
                    for budget in TOTAL_BUDGETS:
                        methods={}
                        for name in SELECT_METHODS:
                            h=histories[(budget,name)]
                            starts=[cold]
                            if h:starts.append(h[-1])
                            if len(h)>=2:starts.append([2*a-b for a,b in zip(h[-1],h[-2])])
                            if name!="energy_selector":
                                idx={"cold":0,"previous":min(1,len(starts)-1),"extrapolated":len(starts)-1}[name]
                                starts=[starts[idx]]
                            result,row=budget_solve(m,starts,t,budget,name=="energy_selector")
                            h.append(result)
                            row["energy_gap"]=row["energy"]-rs["energy"]
                            require(row["energy_gap"]>=-1e-8,"selector below reference")
                            methods[name]=row
                        records.append(dict(n=n,stretch=k,bend=bend,frame=frame,budget=budget,methods=methods))
    require(len(records)==144,"selector coverage")
    # Negative and tie controls: a deliberately poor feasible start must lose;
    # exact ties select the first candidate; impossible budget must reject.
    m=make(4,2.,.15);t=target(m,lane,0);cold=project(m,t)
    bad=project(m,[x+1. for x in cold])
    _,neg=budget_solve(m,[bad,cold],t,24,True)
    _,tie=budget_solve(m,[cold,cold],t,24,True)
    require(neg["selected_index"]==1 and tie["selected_index"]==0,"selector control")
    try:budget_solve(m,[cold,cold],t,2,True)
    except ValueError:pass
    else:raise RuntimeError("invalid budget accepted")
    summary={}
    for budget in TOTAL_BUDGETS:
        eligible=[r for r in records if r["budget"]==budget and r["frame"]>0]
        summary[str(budget)]={}
        for name in SELECT_METHODS:
            rows=[r["methods"][name] for r in eligible]
            summary[str(budget)][name]=dict(median_energy_gap=statistics.median(r["energy_gap"] for r in rows),
                median_kkt=statistics.median(r["kkt"] for r in rows),
                total_calls=sum(r["total_calls"] for r in rows),
                selection_calls=sum(r["selection_energy_calls"] for r in rows),
                wins_vs_cold=sum(r["methods"][name]["energy_gap"]<r["methods"]["cold"]["energy_gap"]-1e-12 for r in eligible))
    return dict(scope="same frozen nonconvex quasi-static fixtures, equal total evaluator call cap; not elapsed-time or physical qualification",
                lane=lane,records=records,summary=summary,negative_and_tie_controls=3,
                reference_and_independent_audit_excluded=True)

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
    print("SELECTOR_BEGIN")
    print(json.dumps(selector_experiment(lane),sort_keys=True,allow_nan=False))
    print("SELECTOR_END")
# Fixed held-out target schedules: no future state or reference enters selection.
def held_target(m,lane,frame,aligned=False):
    z,s=({"ramp":([.15,.095,.095,-.08,-.08,.04],[0.,.006,.006,.02,.02,-.01]),
          "reversal":([.12,-.06,.02,-.12,.06,-.02],[0.,.018,.005,-.023,.014,0.])}[lane])
    if aligned:
        # Second frozen regime includes consecutive same-direction increments before pause/turn.
        z,s=({"ramp":([.15,.10,.05,.05,-.09,-.09],[0.,.006,.012,.012,.02,.02]),
              "reversal":([.12,.07,.02,-.12,.06,-.02],[0.,.006,.012,-.023,.014,0.])}[lane])
    out=[]
    for x,y,_ in m["rest"]:out.extend((x+s[frame]*y/((m["n"]-1)*.09),y,z[frame]))
    return out

def causal_choice(m,cold,t,history,targets,budget):
    # No evaluator calls if prior target directions do not align.
    if len(history)<2 or len(targets)<2:return cold,0,"insufficient_history",None
    d=[x-y for x,y in zip(t,targets[-1])]
    p=[x-y for x,y in zip(targets[-1],targets[-2])]
    nd,np=norm(d),norm(p)
    if min(nd,np)<1e-12:return cold,0,"stationary_or_restart",None
    cos=math.fsum(x*y for x,y in zip(d,p))/(nd*np)
    ratio=nd/np
    if cos<.8 or not .5<=ratio<=2.:return cold,0,"direction_or_scale",None
    if budget<8:return cold,0,"budget",None
    pred=project(m,[a+ratio*(a-b) for a,b in zip(history[-1],history[-2])])
    _,gc=evaluate(m,cold,t);_,gp=evaluate(m,pred,t)
    rc=residual(m,cold,gc,True);rp=residual(m,pred,gp,True)
    audit=dict(cosine=cos,ratio=ratio,cold_kkt=rc,predicted_kkt=rp)
    if rp<rc:return pred,2,"gradient_admitted",audit
    return cold,2,"gradient_rejected",audit

def curved_target(m,lane,frame):
    # Frozen spatially nonuniform prescribed target; same thresholds and solver.
    zs,shifts,amp=({"ramp":([.115,.067,.019,-.029,-.077,-.125],[0.,.004,.008,.012,.016,.020],[0.,.018,.034,.048,.054,.040]),
                    "reversal":([.11,.062,.014,-.034,-.082,-.034],[0.,.004,.008,.012,.016,.004],[0.,.020,.040,.060,.045,.025])}[lane])
    out=[]
    for x,y,_ in m["rest"]:
        u=x/((m["n"]-1)*.09);w=y/((m["n"]-1)*.09)
        wave=amp[frame]*math.sin(math.pi*(u+.18*frame))*math.sin(math.pi*w)
        out.extend((x+shifts[frame]*w,y+amp[frame]*.12*math.sin(math.pi*u)*w,zs[frame]+wave))
    return out

def held_experiment(lane,aligned=False,curved=False):
    names=("cold","energy_selector","causal")
    records=[]
    for n in (4,5):
        for k in (3.,6.):
            m=make(n,k,.4);prev_ref=None;ts=[]
            histories={(b,name):[] for b in (24,64,128) for name in names}
            for frame in range(6):
                t=curved_target(m,lane,frame) if curved else held_target(m,lane,frame,aligned);cold=project(m,t)
                ref,rs=reference(m,t,prev_ref);prev_ref=ref
                require(rs["reference_agreement"],"held reference disagreement")
                for b in (24,64,128):
                    methods={}
                    for name in names:
                        h=histories[(b,name)];probes=0;reason="baseline";audit=None
                        starts=[cold]
                        if name=="energy_selector":
                            if h:starts.append(h[-1])
                            if len(h)>=2:starts.append([2*a-z for a,z in zip(h[-1],h[-2])])
                        if name=="causal":
                            start,probes,reason,audit=causal_choice(m,cold,t,h,ts,b)
                            starts=[start]
                        result,row=budget_solve(m,starts,t,b-probes,name=="energy_selector")
                        h.append(result)
                        row["total_calls"]+=probes
                        row["gradient_calls"]+=probes
                        row.update(probe_calls=probes,reason=reason,probe_audit=audit,energy_gap=row["energy"]-rs["energy"])
                        require(row["total_calls"]<=b and row["energy_gap"]>=-1e-8,"held budget/reference")
                        require(row["total_calls"]==row["gradient_calls"]+row["energy_only_calls"],"held count")
                        methods[name]=row
                    records.append(dict(n=n,k=k,frame=frame,budget=b,methods=methods,**(dict(reference_active_vertices=rs['active_vertices'],reference_kkt=rs['kkt']) if curved else {})))
                ts.append(t)
    require(len(records)==72,"held coverage")
    m=make(4,3.,.4);t=held_target(m,lane,0);cold=project(m,t)
    _,cost,why,_=causal_choice(m,cold,t,[],[],24)
    require(cost==0 and why=="insufficient_history","causal no history")
    _,cost,why,_=causal_choice(m,cold,t,[cold,cold],[t,t],24)
    require(cost==0 and why=="stationary_or_restart","causal stationary")
    summary={}
    for b in (24,64,128):
        r=[x["methods"] for x in records if x["budget"]==b and x["frame"]>0]
        summary[str(b)]={name:dict(median_gap=statistics.median(x[name]["energy_gap"] for x in r),
           wins_vs_cold=sum(x[name]["energy_gap"]<x["cold"]["energy_gap"]-1e-12 for x in r),
           calls=sum(x[name]["total_calls"] for x in r),probes=sum(x[name]["probe_calls"] for x in r)) for name in names}
    if aligned:
        # Non-vacuous coverage: all frame-2 treatments are probed, first frame never is.
        require(all(r["methods"]["causal"]["probe_calls"]==2 for r in records if r["frame"]==2),"aligned probe coverage")
        require(all(r["methods"]["causal"]["probe_calls"]==0 for r in records if r["frame"]==0),"cold fallback coverage")
        # An independently stationary target solution must be admitted; a translated poor
        # projected candidate must be rejected under the same aligned target history.
        t=held_target(m,lane,2,True);cold=project(m,t);ref,rs=reference(m,t,None)
        target_history=[held_target(m,lane,i,True) for i in (0,1)]
        _,cost,why,audit=causal_choice(m,cold,t,[ref,ref],target_history,24)
        require(cost==2 and why=="gradient_admitted" and audit["predicted_kkt"]<audit["cold_kkt"],"positive gradient control")
        bad=project(m,[v+1. for v in cold])
        _,cost,why,audit=causal_choice(m,cold,t,[bad,bad],target_history,24)
        require(cost==2 and why=="gradient_rejected" and audit["predicted_kkt"]>=audit["cold_kkt"],"negative gradient control")
    mark="CAUSAL_CURVED" if curved else ("CAUSAL_ALIGNED" if aligned else "CAUSAL_HELD")
    print(mark+"_BEGIN")
    print(json.dumps(dict(lane=lane,scope="held-out prescribed quasi-static targets; causal feature and counted gradient probes, not physical integration",records=records,summary=summary,controls=4 if aligned else 2),allow_nan=False,sort_keys=True))
    print(mark+"_END")

if __name__=="__main__":
    main()
    held_experiment(sys.argv[1])
    held_experiment(sys.argv[1],aligned=True)
    held_experiment(sys.argv[1],curved=True)

