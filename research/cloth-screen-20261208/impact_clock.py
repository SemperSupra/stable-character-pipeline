#!/usr/bin/env python3
"""Original one-DOF elastic oscillator above unilateral rigid stop.
Independent analytic phase events vs midpoint event splitting and endpoint clamp.
No cloth, friction, multi-contact, plasticity or calibrated material claim.
"""
import math,json,statistics

def require(c,m):
    if not c:raise RuntimeError(m)

T=.6
EQ=.06
CLOCKS=(60,120,240,480,960)
METHODS=("endpoint_clamp","event_midpoint")
def energy(q,v,w,m):return .5*m*(v*v+w*w*(q-EQ)**2)
def exact(q,v,w,h):
    a=w*h;c=math.cos(a);s=math.sin(a)
    return EQ+(q-EQ)*c+v*s/w,v*c-w*(q-EQ)*s
def midpoint(q,v,w,h):
    z=w*h/2;d=1+z*z
    return EQ+((q-EQ)*(1-z*z)+h*v)/d,((1-z*z)*v-h*w*w*(q-EQ))/d
def exact_hit(q,v,w,h):
    R=math.hypot(q-EQ,v/w)
    if R<=EQ*(1+1e-13):return None
    phi=math.atan2(v/w,q-EQ)
    a=(phi+math.acos(-EQ/R))%(2*math.pi)
    t=a/w
    if t<1e-12:t+=2*math.pi/w
    return t if t<=h+1e-14 else None
def midpoint_hit(q,v,w,h):
    # Numerator of midpoint position at substep s:
    # q+v*s+(2*EQ-q)*w*w*s*s/4. Inspect both roots, not just endpoint signs.
    A=(2*EQ-q)*w*w/4;B=v;C=q
    if abs(A)<1e-14:
        roots=[-C/B] if abs(B)>1e-14 else []
    else:
        D=B*B-4*A*C
        if D<=0:return None
        r=math.sqrt(D)
        z=-.5*(B+math.copysign(r,B))
        roots=[z/A,C/z] if z else [-B/(2*A)]
    valid=[t for t in roots if 1e-12<t<=h+1e-14 and B+2*A*t<0]
    return min(valid) if valid else None
def simulate(q,v,w,m,e,hz,method):
    require(0<=e<=1 and m>0 and w>0 and q>=0 and hz%30==0,"invalid impact configuration")
    E0=energy(q,v,w,m);loss=0.;balance=0.;root_res=0.;events=[];samples=[];min_q=q;dt=1/hz
    if method=="reference":advance,hit=exact,exact_hit
    elif method=="event_midpoint":advance,hit=midpoint,midpoint_hit
    elif method=="endpoint_clamp":advance,hit=midpoint,None
    else:raise RuntimeError("unknown impact method")
    for n in range(round(T*hz)):
        rem=dt;elapsed=0.;count=0
        if hit is None:
            q,v=advance(q,v,w,dt)
            if q<0:
                pre=v;v=-e*min(v,0.);q=0.
                loss+=.5*m*(pre*pre-v*v)
                events.append(dict(t=(n+1)*dt,pre=pre,post=v,impulse=m*(v-pre)))
        else:
            while rem>1e-14:
                t=hit(q,v,w,rem)
                if t is None:
                    q,v=advance(q,v,w,rem);break
                t=min(t,rem)
                x,pre=advance(q,v,w,t)
                root_res=max(root_res,abs(x))
                require(abs(x)<1e-10 and pre<0,"invalid localized event")
                post=-e*pre;q=0.;v=post
                loss+=.5*m*(pre*pre-post*post)
                events.append(dict(t=n*dt+elapsed+t,pre=pre,post=post,impulse=m*(post-pre)))
                rem-=t;elapsed+=t;count+=1
                require(count<=8,"event loop limit")
        require(q>=-1e-10 and math.isfinite(q) and math.isfinite(v),"infeasible or nonfinite state")
        min_q=min(min_q,q)
        balance=max(balance,abs(energy(q,v,w,m)+loss-E0))
        if (n+1)%(hz//30)==0:samples.append((q,v))
    require(len(samples)==18,"sample count")
    return dict(samples=samples,events=events,balance=balance,root_residual=root_res,min_position=min_q,impact_loss=loss)
def error(a,b):
    return [max(abs(x[j]-y[j]) for x,y in zip(a["samples"],b["samples"])) for j in (0,1)]
def fixture(w,name):
    if name=="impact":return .13,-1.5
    if name=="grazing":return EQ+.03,-w*math.sqrt((EQ*1.005)**2-.03**2)
    if name=="free":return EQ+.02,0.
    raise ValueError(name)
def main():
    rows=[];refmax=0.;mutant=0.
    for w in (8.,24.):
        for m in (.5,2.):
            for e in (0.,.35,1.):
                for name in ("impact","grazing","free"):
                    q,v=fixture(w,name)
                    ref=simulate(q,v,w,m,e,480,"reference")
                    finer=simulate(q,v,w,m,e,960,"reference")
                    er=error(ref,finer);refmax=max(refmax,*er)
                    require(max(er)<1e-9 and len(ref["events"])==len(finer["events"]),"analytic event segmentation dependence")
                    require((len(ref["events"])==0)==(name=="free"),"reference contact coverage")
                    for hz in CLOCKS:
                        methods={}
                        for method in METHODS:
                            a=simulate(q,v,w,m,e,hz,method)
                            a["error"]=error(a,ref)
                            a["event_count_error"]=len(a["events"])-len(ref["events"])
                            a["first_event_error_s"]=abs(a["events"][0]["t"]-ref["events"][0]["t"]) if a["events"] and ref["events"] else None
                            for b in a["events"]:
                                require(abs(b["post"]+e*min(b["pre"],0.))<1e-12,"restitution")
                                require(abs(b["impulse"]-m*(b["post"]-b["pre"]))<1e-12,"impulse")
                            if method=="event_midpoint":require(a["balance"]<1e-8,"split energy balance")
                            if name=="free":require(not a["events"],"spurious free event")
                            methods[method]=a
                        rows.append(dict(w=w,m=m,e=e,fixture=name,hz=hz,reference_events=ref["events"],methods=methods))
                    if name=="impact":
                        mutant=min(mutant,min(exact(q,v,w,n/600)[0] for n in range(361)))
    require(mutant<-.01 and len(rows)==180,"no contact negative/coverage")
    # Explicit missed-between-endpoints adversary: construct the turning-point
    # phase at the middle of a 60Hz step, with small penetration and positive endpoints.
    w=24.;h=1/60;R=EQ*1.005
    q=EQ-R*math.cos(w*h/2);v=-R*w*math.sin(w*h/2)
    require(q>0 and exact(q,v,w,h)[0]>0 and exact(q,v,w,h/2)[0]<0 and exact_hit(q,v,w,h) is not None,"endpoint-blind control")
    summary={}
    for hz in CLOCKS:
        group=[r for r in rows if r["hz"]==hz and r["fixture"]!="free"]
        summary[str(hz)]={}
        for name in METHODS:
            a=[r["methods"][name] for r in group]
            summary[str(hz)][name]=dict(median_position_m=statistics.median(r["error"][0] for r in a),
                worst_position_m=max(r["error"][0] for r in a),max_balance=max(r["balance"] for r in a),
                count_mismatch=sum(r["event_count_error"]!=0 for r in a),
                first_event_median_s=statistics.median(r["first_event_error_s"] for r in a if r["first_event_error_s"] is not None))
        summary[str(hz)]["event_beats_clamp"]=sum(r["methods"]["event_midpoint"]["error"][0]<r["methods"]["endpoint_clamp"]["error"][0] for r in group)
    print("IMPACT_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="single elastic DOF unilateral rigid stop, analytic phase oracle",cases=len(rows),analytic_segmentation_max=refmax,no_contact_mutant_min=mutant,endpoint_blind_control=True,summary=summary,rows=rows),allow_nan=False,sort_keys=True))
    print("IMPACT_RECEIPT_END")
if __name__=="__main__":main()
