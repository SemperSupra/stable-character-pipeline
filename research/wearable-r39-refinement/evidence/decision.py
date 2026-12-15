"""Apply the R39 numerical sensitivity rules without promoting physical fit."""
import math
import grid
from grid import design, experiment, require


def pair(a,b):
    # Compare magnitudes even for rejected cells, but never score those as passes.
    values={k:b[k]-a[k] for k in ("hoop_pct","gap_mm","span_pct","p95_pct")}
    require(all(math.isfinite(x) for x in values.values()),"invalid metric")
    eligible=a["eligible"] and b["eligible"]
    return dict(a=a["case"]["id"],b=b["case"]["id"],eligible=eligible,delta=values,
                passed=eligible and abs(values["hoop_pct"])<=5 and abs(values["gap_mm"])<=.5)


def decide(rows):
    expected={c["id"] for lane in grid.ALL_LANES for c in grid.plan(lane)}
    require(set(rows)==expected,"case census")
    for k,r in rows.items():
        require(k==r["case"]["id"] and r["eligible"]==
            (r["tracking_um"]<10 and r["gap_mm"]>.001),"contradictory status")
    def get(s,m,n,q,mode="total"):
        prefix="direct-" if q==24 else ""
        return rows[f"{prefix}{s}-{m}-{n}-{q}-{mode}"]
    space,time,rank,stable=[],[],{},[]
    mass=[]
    for s in design.SHAPES:
        passed=[]
        for m in experiment.CUTS:
            a=[pair(get(s,m,1,q),get(s,m,2,q)) for q in (12,24)]
            b=[pair(get(s,m,n,12),get(s,m,n,24)) for n in (1,2)]
            space.extend(a)
            time.extend(b)
            if all(x["passed"] for x in a+b):
                passed.append(m)
            coarse=get(s,m,1,12)
            refined=get(s,m,2,12)
            active=get(s,m,2,12,"active")
            fixed=get(s,m,2,12,"fixed")
            require(abs(refined["total_per_area"]/coarse["total_per_area"]-1)<2e-6 and
                    abs(active["active_per_area"]/coarse["active_per_area"]-1)<2e-6 and
                    abs(fixed["setting"]-.01)<1e-8,"mass control")
            mass.append(dict(lane=s+"-"+m, active_shift_pct=100*(refined["active_per_area"]/
                coarse["active_per_area"]-1),active=pair(refined,active),fixed=pair(refined,fixed)))
        rank[s]=[]
        for n in (1,2):
            for q in (12,24):
                cells=[get(s,m,n,q) for m in experiment.CUTS]
                pool=[r for r in cells if r["eligible"]]
                best=min(pool,key=lambda r:r["hoop_pct"])["case"]["method"] if pool else None
                rank[s].append(dict(mesh=n,quality=q,eligible=len(pool),lowest_observed=best))
        stable.append(dict(shape=s,passing_both_axes=passed))
    def report(t):
        return dict(total=len(t),eligible=sum(x["eligible"] for x in t),
                    passed=sum(x["passed"] for x in t),comparisons=t)
    a=[r for k,r in rows.items() if r["case"]["quality"]==24 and not k.startswith("direct-")]
    b=[r for k,r in rows.items() if k.startswith("direct-")]
    require(len(a)==len(b)==19,"tracking cohort")
    extra=[pair(get("regular","profile",n,24),get("regular","profile",n,48)) for n in (1,2)]
    extra+=[pair(get("regular","profile",2,q),get("regular","profile",3,q)) for q in (12,24)]
    probes={}
    for lane in grid.PROBES:
        r=rows["probe-"+lane]
        c=r["case"]
        if c["contact_iterations"]==5:
            probes[lane]=pair(get("regular","profile",2,c["quality"],c["mass"]),r)
        else:
            probes[lane]=None  # no twofold mesh observation with ten iterations
    return dict(cases=len(rows),frames=72*len(rows),physical_fit="unqualified",
        quality24=dict(original_tracking_pass=sum(x["tracking_um"]<10 for x in a),
            direct_tracking_pass=sum(x["tracking_um"]<10 for x in b),
            max_direct_error_um=max(x["tracking_um"] for x in b),
            direct_positive_gap=sum(x["gap_mm"]>.001 for x in b)),
        space=report(space),time=report(time),additional=report(extra),mass=mass,
        ranking=rank,stability=stable,probe_pairs=probes,
        unresolved=sorted(k for k,x in rows.items() if x["gap_mm"]<=.001))
