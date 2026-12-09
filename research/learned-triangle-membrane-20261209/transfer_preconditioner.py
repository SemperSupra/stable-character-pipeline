#!/usr/bin/env python3
"""Compare frozen versus membrane-trained updates on the identical #859 fixtures.
Evaluate a certified polynomial preconditioner separately from direct updates.
Original synthetic scalar linear membrane energy only; no physical cloth claim.
"""
import json, math, statistics, sys
import screen as base

FROZEN = {
    17: {"seed":17,"scalar":.7780689639254812,"graph":[1.0628924929576478,.7074703634672201]},
    29: {"seed":29,"scalar":.7723420649163707,"graph":[1.0587397067551672,.6912910216582628]},
    43: {"seed":43,"scalar":.760708694762993,"graph":[1.0666385714680537,.7030632697035416]},
}

def certificate(s, coeff):
    # B = D^-1/2 A D^-1/2 is SPD and similar to D^-1 A.
    # Gershgorin gives lambda_max(B) <= upper. The polynomial
    # a I + b (I-B) must be positive over [0, upper].
    a,b=coeff
    upper=max(sum(abs(v) for _,v in row)/s["diag"][i] for i,row in enumerate(s["rows"]))
    lower=min(a+b,a+b*(1-upper))
    return {"upper":upper,"polynomial_lower_bound":lower,
            "certified":math.isfinite(lower) and lower>1e-12}

def run_poly_pcg(s,x,truth,coeff):
    cert=certificate(s,coeff)
    use=cert["certified"]
    v=x[:];g=base.grad(s,v);calls=steps=cuts=0;results={}
    init=base.gap(s,v,truth)
    prevp=prev_rz=None
    for budget in base.BUDGETS:
        while calls+(2 if use else 1)<=budget:
            z=[a/d for a,d in zip(g,s["diag"])]
            if base.dot(g,z)<1e-28: break
            if use:
                az=base.apply(s,z);calls+=1
                q=base.plus(z,[a/d for a,d in zip(az,s["diag"])],-1)
                a,b=coeff;z=[a*p+b*u for p,u in zip(z,q)]
            rz=base.dot(g,z)
            base.require(math.isfinite(rz) and rz>0,"nonpositive preconditioned residual")
            d=z if prevp is None else base.plus(z,prevp,rz/prev_rz)
            ad=base.apply(s,d);calls+=1
            gd=base.dot(g,d);dd=base.dot(d,ad)
            base.require(gd>0 and dd>0,"invalid conjugate direction")
            alpha=gd/dd
            direction=[alpha*p for p in d];ap=[alpha*p for p in ad]
            t,c=base.guard(g,direction,ap);cuts+=c
            base.require(t>0,"regular polynomial PCG update denied")
            v=base.plus(v,direction,-t);g=base.plus(g,ap,-t);steps+=1
            prevp=d if t==1. else None;prev_rz=rz
        ratio=base.gap(s,v,truth)/init
        base.require(math.isfinite(ratio) and 0<=ratio<=1+1e-10,"energy grew")
        base.require(max(map(abs,base.plus(base.grad(s,v),g,-1)))<1e-8,"residual recurrence drift")
        results[str(budget)]={"gap":ratio,"operator_calls":calls,"updates":steps}
    return {"budgets":results,"backtracks":cuts,"certificate":cert,"fallback_diagonal":not use}

def main():
    seed=int(sys.argv[1]);local=base.train(seed);frozen=FROZEN[seed]
    rows=[]
    for nx,ny in ((5,5),(7,6),(9,7)):
        for t in (.015,.8,8.):
            for contrast in (1.,12.):
                s,x=base.sample(100000*seed+100*nx+int(1000*t)+int(contrast),nx,ny,t,contrast,seed%2)
                truth=base.oracle(s)
                methods={
                    "local_scalar":base.run_method(s,x,truth,local,"trained_scalar"),
                    "local_graph":base.run_method(s,x,truth,local,"trained_graph"),
                    "frozen_graph":base.run_method(s,x,truth,frozen,"trained_graph"),
                    "pcg":base.run_method(s,x,truth,local,"pcg"),
                    "local_poly_pcg":run_poly_pcg(s,x,truth,local["graph"]),
                    "frozen_poly_pcg":run_poly_pcg(s,x,truth,frozen["graph"]),
                }
                for name,r in methods.items():
                    for budget in base.BUDGETS:
                        base.require(r["budgets"][str(budget)]["operator_calls"]<=budget,"budget exceeded")
                    if r.get("fallback_diagonal"):
                        base.require(r["budgets"]==methods["pcg"]["budgets"],"fallback does not reproduce diagonal PCG")
                rows.append({"nx":nx,"ny":ny,"tension":t,"contrast":contrast,"methods":methods})
    s,x=base.sample(seed+99,5,5,.2,1.,0);truth=base.oracle(s)
    bad=run_poly_pcg(s,x,truth,[-1.,0.])
    good=run_poly_pcg(s,x,truth,[1.,0.])
    conventional=base.run_method(s,x,truth,local,"pcg")
    base.require(bad["fallback_diagonal"] and bad["budgets"]==conventional["budgets"],"unsafe polynomial not rejected")
    base.require(not good["fallback_diagonal"],"identity polynomial not certified")
    # Identity polynomial has the same preconditioner, but is charged an extra
    # operator in this deliberately unoptimized implementation.
    base.require(good["budgets"]["16"]["operator_calls"]<=16,"identity budget")
    names=list(rows[0]["methods"])
    summary={}
    for budget in base.BUDGETS:
        key=str(budget)
        def val(r,m): return r["methods"][m]["budgets"][key]["gap"]
        summary[key]={m:{"median":statistics.median(val(r,m) for r in rows),
                         "worst":max(val(r,m) for r in rows),
                         "wins_vs_pcg":sum(val(r,m)<val(r,"pcg") for r in rows),
                         "material_wins_vs_pcg":sum(val(r,m)<.9*val(r,"pcg") and val(r,"pcg")>1e-12 for r in rows)}
                      for m in names}
        summary[key]["local_graph_beats_frozen"]=sum(val(r,"local_graph")<val(r,"frozen_graph") for r in rows)
    print("TRANSFER_RECEIPT_BEGIN")
    print(json.dumps({"scope":"scalar triangle membrane; shared fixtures; no nonlinear cloth",
        "seed":seed,"local_model":local,"frozen_model":frozen,"cases":len(rows),
        "budget_excludes_initial_and_diagnostics":True,
        "unsafe_fallback_control":True,"identity_certificate_control":True,
        "certified_counts":{m:sum(r["methods"][m]["certificate"]["certified"] for r in rows)
                            for m in ("local_poly_pcg","frozen_poly_pcg")},
        "summary":summary,"rows":rows},sort_keys=True))
    print("TRANSFER_RECEIPT_END")

if __name__=="__main__":main()
