#!/usr/bin/env python3
"""Independent source-curve sampling verification and native interior mesh screen."""
import hashlib,json,math,sys
import gmsh
from gmsh_quality import native_mesh,audit
from mesh_quality import need,polygon_area,metrics,incidence
from synchronized_mesh import ordered,check_native_pair

def bernstein(p,t):
    if len(p)==2:return [(1-t)*a+t*b for a,b in zip(*p)]
    return [math.fsum((p[0][i]*(1-t)**3,3*p[1][i]*t*(1-t)**2,3*p[2][i]*t*t*(1-t),p[3][i]*t**3)) for i in range(2)]
def derivative(p,t):
    if len(p)==2:return [b-a for a,b in zip(*p)]
    return [3*((1-t)**2*(p[1][i]-p[0][i])+2*t*(1-t)*(p[2][i]-p[1][i])+t*t*(p[3][i]-p[2][i])) for i in range(2)]
def point_segment(q,a,b):
    v=[b[i]-a[i] for i in range(2)];d=sum(x*x for x in v)
    t=max(0.,min(1.,sum(v[i]*(q[i]-a[i]) for i in range(2))/d)) if d else 0.
    return math.dist(q,[a[i]+t*v[i] for i in range(2)])
def bounds(p,t,u):
    a=bernstein(p,t);b=bernstein(p,u)
    q=[a,b] if len(p)==2 else [a,[a[i]+(u-t)*derivative(p,t)[i]/3 for i in range(2)],[b[i]-(u-t)*derivative(p,u)[i]/3 for i in range(2)],b]
    return sum(math.dist(x,y) for x,y in zip(q,q[1:])),max(point_segment(x,a,b) for x in q)
def integral(p,t):
    if t==0:return 0.
    if len(p)==2:return t*math.dist(*p)
    n=512;h=t/n
    speed=lambda u:math.hypot(*derivative(p,u))
    return h/3*(speed(0)+speed(t)+math.fsum((4 if i%2 else 2)*speed(i*h) for i in range(1,n)))
def verify(source,plan,cap):
    v=plan["vertices"];chains=plan["chains"]
    need(len(chains)==len(source["segments"]),"segment count")
    observed=[];point_error=0.;deviation=0.;length=0.
    for i,c in enumerate(chains):
        need(c["segment"]==i and len(c["indices"])==len(c["t"]),"segment identity")
        ordered(c["indices"],len(v));ts=c["t"];p=source["segments"][i]
        need(ts[0]==0 and ts[-1]==1 and all(a<b for a,b in zip(ts,ts[1:])),"parameter order")
        observed.extend(c["indices"][:-1])
        for t,k in zip(ts,c["indices"]):
            point_error=max(point_error,math.dist(v[k],bernstein(p,t)))
        for t,u in zip(ts,ts[1:]):
            l,d=bounds(p,t,u);length=max(length,l);deviation=max(deviation,d)
    need(observed==list(range(len(v))),"boundary coverage")
    need(point_error<1e-8 and length<=cap+1e-7 and deviation<=.0500001,"independent curve bounds")
    return dict(boundary_nodes=len(v),point_error_mm=point_error,upper_curve_span_mm=length,upper_deviation_mm=deviation,
                area_error_fraction=abs(polygon_area(v)-source["area_mm2"])/source["area_mm2"])
def verify_pairs(source,plan):
    pa,pb=plan["panels"];count=0;worst=0.
    need(len(plan["links"])==len(source["seamPairs"]),"pair coverage")
    for p,s in zip(plan["links"],source["seamPairs"]):
        need((p["role"],p["copy"],p["front_segment"],p["back_segment"])==(s["role"],s["copy"],s["front"],s["back"]),"semantic pair source")
        a=pa["chains"][s["front"]];b=pb["chains"][s["back"]]
        need(p["front_indices"]==a["indices"] and p["back_indices"]==b["indices"],"pair chain identity")
        fs=p["fractions"];need(len(fs)==len(a["t"])==len(b["t"]) and fs[0]==0 and fs[-1]==1 and all(x<y for x,y in zip(fs,fs[1:])),"fraction order")
        for side,segment,c in (("front",s["front"],a),("back",s["back"],b)):
            curve=source[side]["segments"][segment];total=integral(curve,1.)
            worst=max(worst,max(abs(integral(curve,t)-f*total) for f,t in zip(fs,c["t"])))
        count+=len(fs)
    need(worst<=.001,"independent arc fraction tolerance")
    return count,worst
def packet(lines,marker):
    i=lines.index(marker);return json.loads(lines[i+1])
def main():
    lines=open(sys.argv[1],encoding="utf-8").read().splitlines()
    fold=packet(lines,"FOLD_RECEIPT_BEGIN");old=packet(lines,"MATCHED_BOUNDARY_RECEIPT_BEGIN")
    key=lambda r:(r["scale"],r["chest"],r["sa"])
    bindings={key(r):r for r in fold["rows"]};old_bykey={key(r):r for r in old["rows"]}
    gmsh.initialize(["gmsh","-nopopup"],readConfigFiles=False);rows=[];controls=0
    try:
        for line in lines:
            if not line.startswith("EXACT_CURVE_PAIR "):continue
            p=json.loads(line[len("EXACT_CURVE_PAIR "):]);raw=p["source_json"];source=json.loads(raw);k=key(source["treatments"])
            digest=hashlib.sha256(raw.encode()).hexdigest()
            need(digest==p["source_sha256"]==bindings[k]["geometry_sha256"],"native original artifact binding")
            oldpair=next(m for m in old_bykey[k]["meshes"] if m["pitch"]==10)
            for plan in p["plans"]:
                cap=plan["cap_mm"];count,replay=verify_pairs(source,plan)
                summaries={};meshes=[]
                for name,panel in zip(("front","back"),plan["panels"]):
                    record=verify(source[name],panel,cap)
                    record["old_10mm_sampled_area_error_fraction"]=oldpair[name]["area_error_mm2"]/oldpair[name]["curve_area_mm2"]
                    mutant=json.loads(json.dumps(panel));mutant["vertices"][1][0]+=.5
                    try:verify(source[name],mutant,cap)
                    except ValueError:controls+=1
                    else:raise ValueError("off-curve mutation accepted")
                    out,faces,residual,elapsed,rev=native_mesh(panel["vertices"],6,12.)
                    a=audit(out,faces,len(panel["vertices"]),polygon_area(panel["vertices"]));q=metrics(out,faces)
                    record.update(native_vertices=len(out),native_faces=len(faces),native_boundary_residual_mm=residual,
                      native_area_error_mm2=abs(a-polygon_area(panel["vertices"])),native_quality=q)
                    summaries[name]=record;meshes.append((out,faces))
                check_native_pair(*meshes[0],*meshes[1],plan["links"],len(plan["panels"][0]["vertices"]),len(plan["panels"][1]["vertices"]))
                rows.append(dict(scale=k[0],chest=k[1],sa=k[2],cap_mm=cap,paired_nodes=count,arc_replay_error_mm=replay,
                    panels=summaries,source_sha256=digest))
    finally:gmsh.finalize()
    need(len(rows)==6 and controls==12,"coverage")
    print("EXACT_CURVE_REFINEMENT_RECEIPT_BEGIN")
    print(json.dumps({"scope":"actual source curve adaptive resampling plus native constrained interior mesh; new sample identity, no garment fit",
      "pair_treatments":len(rows),"panels":2*len(rows),"off_curve_mutations_rejected":controls,"rows":rows},sort_keys=True,allow_nan=False))
    print("EXACT_CURVE_REFINEMENT_RECEIPT_END")
if __name__=="__main__":main()
