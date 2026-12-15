"""No physical thresholds. Hold failed or incomplete interventions."""
import math
from statistics import fmean

import factors
from factors import require


def eligible(row):
    return row["gap_mm"]>.001 and row["tracking_um"]<10


def comparison(a,b):
    hoop=b["hoop_pct"]-a["hoop_pct"]
    gap=b["gap_mm"]-a["gap_mm"]
    valid=eligible(a) and eligible(b)
    return dict(a=a["case"]["id"],b=b["case"]["id"],hoop_pp=hoop,gap_mm=gap,
                eligible=valid,passed=valid and abs(hoop)<=5 and abs(gap)<=.5)


def checked(rows,diag):
    plan={c["id"]:c for l in factors.AVAILABLE for c in factors.plan(l)}
    require(set(rows)==set(diag)==set(plan),"incomplete census")
    for k,c in plan.items():
        r=rows[k]
        require(r["case"]==c and r["eligible"] is eligible(r),"identity or eligibility")
        samples=r["samples"]
        require([s["frame"] for s in samples]==list(range(1,73)),"clock")
        for field in ("hoop_pct","gap_mm","tracking_um"):
            vals=[s[field] for s in samples]
            op=min if field=="gap_mm" else max
            require(all(map(math.isfinite,vals)) and op(vals)==r[field],"drift in "+field)
        d=diag[k]
        require(abs(d["extrema"]["hoop_pct"]-r["hoop_pct"])<.002,"independent hoop")
        for key in ("inward","area_half","hoop25","hoop50","vertex_inside"):
            event=d["first"][key]
            require(event is None or 1<=event["frame"]<=72,"onset frame")


def contrasts(block):
    out={}
    for i,name in enumerate(("gravity","expansion","rotation")):
        changes={b:block[b[:i]+"1"+b[i+1:]]["hoop_pct"]-r["hoop_pct"]
                 for b,r in block.items() if b[i]=="0"}
        require(len(changes)==4,"factor pairs")
        out[name]=dict(mean_pp=fmean(changes.values()),conditional_pp=changes)
    return out


def evaluate(rows,diag):
    checked(rows,diag)
    effects={}
    bits=[f"{i:03b}" for i in range(8)]
    for s,m,n,q in factors.CELLS:
        cell=f"{s}-{m}-{n}-{q}"
        effects[cell]=contrasts({b:rows[cell+"-"+b] for b in bits})
    def status(group):
        inward=[k for k in sorted(group) if diag[k]["first"]["inward"]]
        invalid=[k for k in sorted(group) if not eligible(rows[k])]
        return dict(total=len(group),eligible=len(group)-len(invalid),failed=invalid,inward=inward,
                    inward_despite_eligibility=[k for k in inward if k not in invalid])
    original=[k for k in rows if not k.startswith("relief-")]
    panel=[k for k in rows if k.startswith("relief-")]
    def comparisons(prefix,levels,loads):
        result=[]
        for b in loads:
            def at(n,q):
                return rows[f"{prefix}-{n}-{q}-{b}"]
            for q in (12,24):
                result.extend(comparison(at(n,q),at(n+1,q)) for n in range(1,levels))
            result.extend(comparison(at(n,12),at(n,24)) for n in range(1,levels+1))
        return result
    base=comparisons("regular-profile",3,bits)+comparisons("full-adaptive",2,bits)
    relief=comparisons("relief",3,("000","010","111"))
    pairs=[comparison(rows[k.replace("relief-","regular-profile-")],rows[k])
           for k in sorted(panel)]
    fine=[p for p in pairs if p["b"].startswith("relief-3-") and not p["b"].endswith("000")]
    require((len(base),len(relief),len(pairs),len(fine))==(88,21,18,4),"comparison census")
    candidate=status(panel)
    reduced=sum(p["hoop_pp"]<0 for p in fine)
    passes=all(p["passed"] for p in relief)
    return dict(scope="sampled synthetic sleeve",allowable_strain=None,physical_fit=None,
                effects=effects,original=status(original),original_edges=base,
                relief=candidate,relief_edges=relief,interventions=pairs,fine_improved=reduced,
                advance=not candidate["failed"] and not candidate["inward"] and reduced==4 and passes)
