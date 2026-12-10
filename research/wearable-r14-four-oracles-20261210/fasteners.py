"""Small-displacement rigid plate on three tension-only elastic attachments.
Synthetic static mechanics; no impact, protective rating or physical calibration.
"""
import itertools
import json
import math

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def trial(xs,ks,gaps,F,M,active):
    # Solve equilibrium F=sum t, M=sum x*t with t=k*(u+theta*x-gap).
    a=sum(ks[i] for i in active)
    b=sum(ks[i]*xs[i] for i in active)
    c=sum(ks[i]*xs[i]**2 for i in active)
    f=F+sum(ks[i]*gaps[i] for i in active)
    m=M+sum(ks[i]*xs[i]*gaps[i] for i in active)
    det=a*c-b*b
    if not math.isfinite(det) or det<=1e-12:
        return None
    u=(c*f-b*m)/det
    theta=(a*m-b*f)/det
    t=[k*(u+theta*x-g) for x,k,g in zip(xs,ks,gaps)]
    return u,theta,t

def solve(xs,ks,gaps,F,M):
    if len(xs)!=3 or len(ks)!=3 or len(gaps)!=3 or not all(map(math.isfinite,(*xs,*ks,*gaps,F,M))) or min(ks)<=0 or min(gaps)<0 or F<=0 or len(set(xs))!=3:
        raise ValueError("invalid original plate")
    if not min(xs)<M/F<max(xs):
        raise ValueError("external load line outside strict attachment span")
    candidates=[]
    for count in (2,3):
        for active in itertools.combinations(range(3),count):
            q=trial(xs,ks,gaps,F,M,active)
            if q is None:
                continue
            u,theta,t=q
            if all(t[i]>=-1e-10 if i in active else t[i]<=1e-10 for i in range(3)):
                forces=[max(0.,v) for v in t]
                if all(map(math.isfinite,(u,theta,*forces))):
                    candidates.append((u,theta,forces))
    if not candidates:
        raise ValueError("no nondegenerate tensile equilibrium")
    u,theta,t=candidates[0]
    for v,w,q in candidates[1:]:
        need(max(abs(u-v),abs(theta-w),*(abs(a-b) for a,b in zip(t,q)))<1e-8,"multiple inequivalent equilibria")
    return u,theta,t

def potential(xs,ks,gaps,F,M,u,theta):
    return math.fsum(.5*k*max(0.,u+theta*x-g)**2 for x,k,g in zip(xs,ks,gaps))-F*u-M*theta

def main():
    rows=[]
    xs=(-.1,0.,.1)
    for ks in ((800.,800.,800.),(400.,900.,1200.)):
        for midgap in (0.,.006,.015):
            gaps=(0.,midgap,.001)
            for F in (6.,12.,18.):
                for ratio in (-.65,0.,.65):
                    M=ratio*.1*F
                    u,theta,t=solve(xs,ks,gaps,F,M)
                    need(abs(sum(t)-F)<1e-8 and abs(sum(x*f for x,f in zip(xs,t))-M)<1e-8,"force/moment conservation")
                    need(all(v>=0 for v in t),"compressive strap")
                    h=1e-7
                    gu=(potential(xs,ks,gaps,F,M,u+h,theta)-potential(xs,ks,gaps,F,M,u-h,theta))/(2*h)
                    gt=(potential(xs,ks,gaps,F,M,u,theta+h)-potential(xs,ks,gaps,F,M,u,theta-h))/(2*h)
                    need(max(abs(gu),abs(gt))<1e-6,"independent energy stationarity")
                    raw=trial(xs,ks,gaps,F,M,(0,1,2))
                    need(raw is not None,"all-taut baseline")
                    rows.append(dict(stiffness=ks,midgap=midgap,F=F,M=M,u=u,angle=theta,forces=t,slack=sum(v<1e-9 for v in t),all_taut_compressive=min(raw[2])<-1e-9,force_error=abs(sum(t)-F),moment_error=abs(sum(x*f for x,f in zip(xs,t))-M)))
    _,_,t=solve(xs,(800.,)*3,(0.,)*3,9.,0.)
    need(all(abs(v-3)<1e-10 for v in t),"symmetric analytic control")
    for args in ((xs,(800.,)*3,(0.,)*3,10.,1.2),(xs,(800.,0.,800.),(0.,)*3,10.,0.),(xs,(800.,)*3,(0.,)*3,math.nan,0.)):
        try:
            solve(*args)
        except ValueError:
            pass
        else:
            raise RuntimeError("unadmitted plate accepted")
    need(len(rows)==54 and any(r["all_taut_compressive"] for r in rows),"DOE/negative census")
    print(json.dumps(dict(lane="fasteners",cases=len(rows),slack_cases=sum(r["slack"]>0 for r in rows),all_taut_false_cases=sum(r["all_taut_compressive"] for r in rows),max_force_error=max(r["force_error"] for r in rows),max_moment_error=max(r["moment_error"] for r in rows),rows=rows),sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
