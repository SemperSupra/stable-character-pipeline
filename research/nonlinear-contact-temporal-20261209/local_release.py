#!/usr/bin/env python3
"""Frozen local contact-release holdout for #875; no selector retuning."""
import json,math,statistics,sys,time
import screen as base

def target(m,lane,regime,f):
    # Frozen decreasing bulk height plus a spatially localized rising patch.
    # A second regime translates the patch; neither uses optimizer outcomes.
    z=([.085,.035,-.015,-.065,-.095,-.125,-.155,-.185] if lane=="ramp" else [.10,.045,-.01,-.065,-.12,-.065,-.01,.045])[f]
    amplitude=[0.,.0,.0,.035,.075,.12,.17,.22][f]
    center=(.23+.065*f if regime=="moving" else .70)
    out=[]
    for x,y,_ in m["rest"]:
        u=x/((m["n"]-1)*.09);w=y/((m["n"]-1)*.09)
        bump=amplitude*math.exp(-((u-center)**2+(w-.78)**2)/.09)
        out.extend((x+.005*f*w,y+.1*bump,z+bump))
    return out

def active(x):return {i for i in range(len(x)//3) if x[3*i+2]<=1e-9}

def main():
    lane=sys.argv[1];base.require(lane in ("ramp","reversal"),"lane")
    names=("cold","energy_selector","causal")
    rows=[];reference_failures=0;maxenergy=0.
    for regime in ("fixed","moving"):
        for n in (4,5):
            for k in (3.,6.):
                m=base.make(n,k,.4);prev_ref=None;prior_active=set();ts=[]
                histories={(b,name):[] for b in (24,64,128) for name in names}
                for f in range(8):
                    t=target(m,lane,regime,f);cold=base.project(m,t)
                    ref,rs=base.reference(m,t,prev_ref);prev_ref=ref
                    a=active(ref);released=sorted(prior_active-a) if f else [];acquired=sorted(a-prior_active) if f else []
                    reference_failures+=not rs["reference_agreement"]
                    for b in (24,64,128):
                        methods={}
                        # Rotate measured order; elapsed time includes selection and solve,
                        # excluding independent reference, but not a controlled benchmark.
                        order=names[(f+b)%3:]+names[:(f+b)%3]
                        for name in order:
                            h=histories[(b,name)];probes=0;reason="baseline";audit=None
                            start_time=time.perf_counter_ns()
                            starts=[cold]
                            if name=="energy_selector":
                                if h:starts.append(h[-1])
                                if len(h)>=2:starts.append([2*x-y for x,y in zip(h[-1],h[-2])])
                            if name=="causal":
                                s,probes,reason,audit=base.causal_choice(m,cold,t,h,ts,b)
                                starts=[s]
                            result,row=base.budget_solve(m,starts,t,b-probes,name=="energy_selector")
                            elapsed=time.perf_counter_ns()-start_time
                            h.append(result)
                            row["total_calls"]+=probes;row["gradient_calls"]+=probes
                            row.update(probe_calls=probes,reason=reason,probe_audit=audit,energy_gap=row["energy"]-rs["energy"],elapsed_ns=elapsed,
                                active_vertices=sorted(active(result)),contact_set_difference=len(active(result)^a))
                            base.require(row["total_calls"]<=b and row["total_calls"]==row["gradient_calls"]+row["energy_only_calls"],"release budget")
                            base.require(base.project(m,result)==result,"release feasibility")
                            ee=abs(base.independent_energy(m,result,t)-row["energy"])
                            maxenergy=max(maxenergy,ee);base.require(ee<1e-8,"energy audit")
                            if rs["reference_agreement"]:base.require(row["energy_gap"]>=-1e-8,"below agreed reference")
                            methods[name]=row
                        rows.append(dict(regime=regime,n=n,k=k,frame=f,budget=b,reference_agreement=rs["reference_agreement"],
                            active_reference=sorted(a),released=released,acquired=acquired,methods=methods))
                    ts.append(t);prior_active=a
    base.require(len(rows)==192,"release coverage")
    base.require(any(r["released"] for r in rows) and any(r["acquired"] for r in rows),"no local transitions")
    summary={}
    for b in (24,64,128):
        r=[v for v in rows if v["budget"]==b and v["frame"]>0 and v["reference_agreement"]]
        summary[str(b)]=dict(eligible=len(r),release_frames=sum(bool(v["released"]) for v in r),
            acquisition_frames=sum(bool(v["acquired"]) for v in r),
            admissions=sum(v["methods"]["causal"]["reason"]=="gradient_admitted" for v in r),
            rejects=sum(v["methods"]["causal"]["reason"]=="gradient_rejected" for v in r))
        for name in names:
            vals=[v["methods"][name] for v in r]
            summary[str(b)][name]=dict(median_gap=statistics.median(v["energy_gap"] for v in vals),median_kkt=statistics.median(v["kkt"] for v in vals),
                wins_vs_cold=sum(v["methods"][name]["energy_gap"]<v["methods"]["cold"]["energy_gap"]-1e-12 for v in r),
                calls=sum(v["total_calls"] for v in vals),elapsed_ns=sum(v["elapsed_ns"] for v in vals),
                median_active_difference=statistics.median(v["contact_set_difference"] for v in vals))
    print("LOCAL_RELEASE_BEGIN")
    print(json.dumps(dict(scope="frozen local release/acquisition quasi-static target, no physical dynamics; elapsed time diagnostic only",lane=lane,rows=rows,summary=summary,
      reference_disagreements=reference_failures,independent_energy_max=maxenergy),allow_nan=False,sort_keys=True))
    print("LOCAL_RELEASE_END")
if __name__=="__main__":main()
