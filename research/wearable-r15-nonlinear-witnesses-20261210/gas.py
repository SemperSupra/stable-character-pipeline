"""Dimensionless polytropic gas and nonlinear elastic volume equilibrium.
Mathematical work potential, not actual thermodynamics/life support or pressure design.
"""
import json, math
def need(ok,why):
    if not ok: raise RuntimeError(why)
def pressure(p0,q,gamma): return p0/(1+q)**gamma
def solve(p0,a,k,b,gamma):
    if not all(map(math.isfinite,(p0,a,k,b,gamma))) or min(p0,a,b)<0 or k<=0 or not 1<=gamma<=2:
        raise ValueError("outside normalized model")
    if p0<=a: return 0.,p0,a-p0
    lo,hi=0.,(p0-a)/k
    for _ in range(80):
        q=(lo+hi)/2
        if k*q+b*q**3+a>pressure(p0,q,gamma): hi=q
        else: lo=q
    q=(lo+hi)/2
    return q,pressure(p0,q,gamma),0.
def work(p0,q,g):
    return p0*math.log1p(q) if g==1 else p0*(-math.expm1((1-g)*math.log1p(q)))/(g-1)
def energy(p0,a,k,b,g,q):
    return .5*k*q*q+.25*b*q**4+a*q-work(p0,q,g)
def simpson(p0,q,g):
    n=1024
    return q/n/3*math.fsum((1 if i in (0,n) else 4 if i%2 else 2)*pressure(p0,q*i/n,g) for i in range(n+1))
def main():
    rows=[]
    for p0 in (.8,1.5,3.):
        for a in (.5,1.):
            for k in (.5,2.):
                for b in (0.,1.):
                    for g in (1.,1.4):
                        q,p,stop=solve(p0,a,k,b,g)
                        q0,pbase,_=solve(p0,a,k,0.,1.)
                        resid=abs(k*q+b*q**3+a-p-stop)
                        workerr=abs(work(p0,q,g)-simpson(p0,q,g))
                        need(resid<1e-12 and q*stop<1e-12,"equilibrium")
                        need(abs(p*(1+q)**g-p0)<1e-12,"polytropic constraint")
                        need(workerr<1e-9,"independent gas work quadrature")
                        need(q<=q0+1e-12,"hardening/expansion comparison")
                        if q>1e-5:
                            d=1e-6
                            need(abs((energy(p0,a,k,b,g,q+d)-energy(p0,a,k,b,g,q-d))/(2*d))<1e-8,"energy gradient")
                            need(energy(p0,a,k,b,g,q)<energy(p0,a,k,b,g,0.),"expanded energy")
                        else: need(energy(p0,a,k,b,g,1e-6)>=energy(p0,a,k,b,g,0.),"stop energy")
                        if b==0 and g==1:
                            oracle=0. if p0<=a else 2*(p0-a)/(k+a+math.sqrt((k+a)**2+4*k*(p0-a)))
                            need(abs(q-oracle)<1e-12,"R14 root equivalence")
                        rows.append(dict(p0=p0,ambient=a,k=k,b=b,gamma=g,q=q,p=p,stop=stop,baseline_q=q0,baseline_p=pbase,residual=resid,work_error=workerr))
    need(len(rows)==48,"census")
    for args in ((1.,1.,0.,1.,1.4),(1.,1.,1.,-1.,1.4),(1.,1.,1.,0.,.9)):
        try: solve(*args)
        except ValueError: pass
        else: raise RuntimeError("unadmitted model")
    print(json.dumps(dict(lane="gas",cases=len(rows),max_equilibrium_residual=max(r["residual"] for r in rows),max_work_quadrature_error=max(r["work_error"] for r in rows),max_expansion_reduction=max(1-r["q"]/r["baseline_q"] for r in rows if r["baseline_q"]>0),expanded=sum(r["q"]>0 for r in rows),rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
