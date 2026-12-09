#!/usr/bin/env python3
"""Compare trained warm-start and SPD polynomial preconditioners with Jacobi PCG."""
import hashlib,json,math,statistics,sys
from pathlib import Path
import importlib.util
spec=importlib.util.spec_from_file_location("triangle_parent",Path(__file__).resolve().parents[1]/"learned-triangle-membrane-20261209"/"screen.py")
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
require,dot,plus,apply,grad,gap=(base.require,base.dot,base.plus,base.apply,base.grad,base.gap)

BUDGETS=(8,16,32,64)
METHODS=("jacobi_pcg","learned_warm_pcg","bounded_fixed_poly_pcg","bounded_learned_poly_pcg")

def upper(s):
    d=s["diag"]
    return max(math.fsum(abs(v)/math.sqrt(d[i]*d[j]) for j,v in row) for i,row in enumerate(s["rows"]))

def admissible(a,b,u):
    # Similarity-transformed polynomial a I + b (I - S), S SPD, spectrum in (0,u].
    return min(a+b,a+b*(1-u))>1e-8 and all(map(math.isfinite,(a,b,u)))

def coeff(s,model,method):
    u=upper(s)
    if method=="bounded_fixed_poly_pcg": a,b=1.,min(.5,.8/max(u-1.,1e-8))
    else: a,b=model["graph"]
    require(a>0 and math.isfinite(a),"invalid learned scale")
    raw=admissible(a,b,u)
    b=max(-.9*a,min(b,.9*a/max(u-1.,1e-8)))
    require(admissible(a,b,u),"SPD bound not satisfied")
    return a,b,u,not raw

def run(s,x,truth,model,method):
    v=x[:];g=grad(s,v);calls=0;steps=0;init=gap(s,v,truth)
    prevp=None;prev_rho=None; warm=0
    a,b,u,clipped=coeff(s,model,method)
    poly=method.startswith("bounded_")
    results={}
    for budget in BUDGETS:
        if method=="learned_warm_pcg" and warm==0:
            z,q=base.features(s,g);calls+=1
            d=[a*i+b*j for i,j in zip(z,q)]
            ad=apply(s,d);calls+=1
            gd=dot(g,d);dd=dot(d,ad)
            require(gd>0 and dd>0,"warm direction not descent")
            alpha=gd/dd
            v=plus(v,d,-alpha);g=plus(g,ad,-alpha);warm=1;steps+=1
        while calls+(2 if poly else 1)<=budget:
            z=[a/d for a,d in zip(g,s["diag"])]
            if dot(g,z)<1e-26: break
            if poly:
                az=apply(s,z);calls+=1
                q=plus(z,[a/d for a,d in zip(az,s["diag"])],-1)
                z=[a*i+b*j for i,j in zip(z,q)]
            rho=dot(g,z)
            require(rho>0 and math.isfinite(rho),"nonpositive preconditioned residual")
            p=z if prevp is None else plus(z,prevp,rho/prev_rho)
            ap=apply(s,p);calls+=1
            pap=dot(p,ap);gd=dot(g,p)
            require(pap>0 and gd>0,"nonpositive CG curvature or descent")
            alpha=rho/pap
            # Verify actual quadratic change, not only recurrence.
            require(-alpha*gd+.5*alpha*alpha*pap<=1e-15,"energy increase")
            v=plus(v,p,-alpha);g=plus(g,ap,-alpha)
            prevp=p;prev_rho=rho;steps+=1
        ratio=gap(s,v,truth)/init
        require(math.isfinite(ratio) and ratio<=1+1e-10,"energy grew")
        require(max(map(abs,plus(grad(s,v),g,-1)))<1e-8,"residual drift")
        results[str(budget)]={"gap":ratio,"operator_calls":calls,"updates":steps}
    return {"budgets":results,"raw_bound_clipped":clipped if (poly or method=="learned_warm_pcg") else False,
            "coefficients":[a,b] if (poly or method=="learned_warm_pcg") else None,"spectral_upper":u}

def main():
    seed=int(sys.argv[1]); model=base.train(seed)
    rows=[]; fdmax=0.; energymax=0.; oraclemax=0.; negative=0
    for nx,ny in ((8,10),(12,8),(14,11)):
        for t in (.015,.8,8.):
            for contrast in (1.,12.):
                for phase in (0,1):
                    s,x=base.sample(100000*seed+100*nx+int(1000*t)+int(contrast)+phase*10000000,nx,ny,t,contrast,phase)
                    truth=base.oracle(s);oraclemax=max(oraclemax,max(map(abs,grad(s,truth))))
                    constant=.5*dot(s["mass"],[a*a for a in s["target"]])
                    ee=abs(base.independent_energy(s,x)-(base.matrix_energy(s,x)+constant))
                    energymax=max(energymax,ee)
                    require(ee<1e-9*max(1.,abs(base.independent_energy(s,x))),"element energy")
                    i=len(x)//2;a=x[:];b=x[:];a[i]+=1e-5;b[i]-=1e-5
                    e=abs((base.independent_energy(s,a)-base.independent_energy(s,b))/2e-5-grad(s,x)[i])
                    fdmax=max(fdmax,e);require(e<1e-6*max(1.,abs(grad(s,x)[i])),"independent FD")
                    # An explicitly invalid negative coefficient has negative polynomial at lambda=0.
                    require(not admissible(1.,-2.,upper(s)),"unsafe coefficient admitted")
                    negative+=1
                    rows.append({"nx":nx,"ny":ny,"tension":t,"contrast":contrast,"phase":phase,
                       "methods":{m:run(s,x,truth,model,m) for m in METHODS}})
    print("RECEIPT_BEGIN")
    print(json.dumps({"seed":seed,"model":model,"model_sha256":hashlib.sha256(json.dumps(model,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
      "heldout_cases":len(rows),"independent_energy_max_error":energymax,"fd_max_error":fdmax,"oracle_residual":oraclemax,
      "unsafe_coefficients_rejected":negative,"rows":rows},sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":main()
