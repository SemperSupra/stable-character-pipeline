"""Independent replay of exported synthetic prop topology and sampled point containment.
No Blender, producer import, Euclidean clearance, triangle collision or physical acceptance.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

EPS = 2e-6
RESIDUAL = 1e-9

def need(ok, code):
    if not ok:
        raise ValueError(code)

def xyz(v):
    need(len(v)==3 and all(type(x) in (int,float) and math.isfinite(x) for x in v), "NONFINITE_VERTEX")
    return v

def reconstruct(v, faces):
    need(len(v)>=4 and len(faces)>=4, "EMPTY_SHELL")
    for point in v:
        xyz(point)
    center=[math.fsum(p[i] for p in v)/len(v) for i in range(3)]
    edge=Counter()
    graph=defaultdict(set)
    used=set()
    support=[]
    for face in faces:
        need(len(face)==3 and len(set(face))==3 and all(type(i) is int and 0<=i<len(v) for i in face), "FACE_INDEX")
        i,j,k=face
        a,b,c=v[i],v[j],v[k]
        u=[b[t]-a[t] for t in range(3)]
        w=[c[t]-a[t] for t in range(3)]
        n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]]
        norm=math.sqrt(sum(t*t for t in n))
        need(math.isfinite(norm) and norm>1e-12, "FACE_AREA")
        x,y,z=[t/norm for t in n]
        d=-(x*a[0]+y*a[1]+z*a[2])
        need(x*center[0]+y*center[1]+z*center[2]+d < -EPS, "ORIENTATION")
        need(max(x*p[0]+y*p[1]+z*p[2]+d for p in v)<=EPS, "NOT_CONVEX")
        support.append((x,y,z,d))
        for a,b in ((i,j),(j,k),(k,i)):
            edge[a,b]+=1
            graph[a].add(b)
            graph[b].add(a)
        used.update(face)
    need(used==set(range(len(v))) and all(n==1 and edge[b,a]==1 for (a,b),n in edge.items()),"NOT_CLOSED")
    need(len(v)-len(edge)//2+len(faces)==2,"EULER")
    seen={0}
    pending=[0]
    while pending:
        for i in graph[pending.pop()]-seen:
            seen.add(i)
            pending.append(i)
    need(seen==used,"DISCONNECTED")
    return support

def measure(points,support):
    vals=[]
    for p in points:
        a,b,c=xyz(p)
        vals.append(max(x*a+y*b+z*c+d for x,y,z,d in support))
    need(bool(vals),"EMPTY_POINTS")
    return (sum(t < -EPS for t in vals),sum(abs(t)<=EPS for t in vals),sum(t>EPS for t in vals),min(vals))

def clip_strict(a,b):
    # Clip segment against the inward EPS offset of every supporting plane.
    # Return active face indices for non-endpoint entry/exit. First face
    # wins exact ties: this is an indexed diagnostic, not contact attribution.
    lo,hi=0.,1.
    enter=leave=None
    for i,(x,y) in enumerate(zip(a,b)):
        x+=EPS
        y+=EPS
        if x>=0 and y>=0:
            return None
        if x<0 and y<0:
            continue
        t=-x/(y-x)
        if x>=0 and t>lo:
            lo,enter=t,i
        elif y>=0 and t<hi:
            hi,leave=t,i
        if hi-lo<=1e-10:
            return None
    return lo,hi,enter,leave

REGION_TIE_M = 1e-9

def boundary_regions(a,b,t,regions):
    # All near-active supporting planes, not the first plane in face order.
    # This is the eroded proxy boundary, not a physical contact attribution.
    active=tuple(sorted({region for x,y,region in zip(a,b,regions)
                         if abs((1-t)*x+t*y+EPS)<=REGION_TIE_M}))
    need(bool(active),"MISSING_ACTIVE_REGION")
    return "+".join(active)

def edge_screen(points,edges,support,regions):
    margins=[tuple(x*a+y*b+z*c+d for x,y,z,d in support)
             for a,b,c in map(xyz,points)]
    interior=[max(m)<-EPS for m in margins]
    out=Counter()
    for i,j in edges:
        hit=clip_strict(margins[i],margins[j])
        if hit is None:
            continue
        out["edge_samples"]+=1
        if not interior[i] and not interior[j]:
            out["hidden_edge_samples"]+=1
        lo,hi,a,b=hit
        # Edges are undirected. Count each boundary encounter once, retaining
        # multi-region ties explicitly and including exact boundary endpoints.
        for endpoint,t in ((i,lo),(j,hi)):
            if not interior[endpoint]:
                label=boundary_regions(margins[i],margins[j],t,regions)
                out["boundary_"+label]+=1
        for direction,face in (("entry",a),("exit",b)):
            if face is not None:
                out[direction+"_"+regions[face]]+=1
    out["frames"]=int(out["edge_samples"]>0)
    out["hidden_frames"]=int(out["hidden_edge_samples"]>0)
    return out

def edge_controls():
    # Unit cube: an edge crossing the interior while both endpoints are
    # outside defeats a point-only test. Boundary and near misses do not.
    h=[(1,0,0,-1),(-1,0,0,0),(0,1,0,-1),(0,-1,0,0),
       (0,0,1,-1),(0,0,-1,0)]
    regions=["shaft"]*4+["mouth_cap","far_cap"]
    def run(a,b):
        return edge_screen([a,b],[(0,1)],h,regions)
    x=run((-1,.5,.5),(2,.5,.5))
    need(x["hidden_edge_samples"]==1 and x["entry_shaft"]==1 and x["exit_shaft"]==1,"EDGE_CROSSING")
    need(run((.5,.5,-1),(.5,.5,2))["entry_far_cap"]==1,"CAP_ENTRY")
    need(run((.5,.5,.5),(2,.5,.5))["hidden_edge_samples"]==0,"INSIDE_ENDPOINT")
    need(run((-1,0,.5),(2,0,.5))["edge_samples"]==0,"BOUNDARY_ONLY")
    need(run((-1,-.01,.5),(2,-.01,.5))["edge_samples"]==0,"NEAR_MISS")
    need(run((.5,.5,.5),(.6,.5,.5))["edge_samples"]==1,"INSIDE_EDGE")
    need(run((-1,EPS/2,.5),(2,EPS/2,.5))["edge_samples"]==0,"EPS_BAND")
    # Reversing arbitrary edge indexing must not change regional encounters.
    def neutral(result):
        return {k:v for k,v in result.items() if not k.startswith(("entry_","exit_"))}
    a=(-1,.5,-1)
    b=(.5,.5,.5)
    mixed=run(a,b)
    need(mixed["boundary_far_cap+shaft"]==1,"MULTIREGION_TIE")
    need(neutral(mixed)==neutral(run(b,a)),"EDGE_REVERSAL")
    need(neutral(mixed)==neutral(edge_screen([a,b],[(0,1)],h[::-1],regions[::-1])),"FACE_PERMUTATION")
    need(run((EPS,.5,.5),(.5,.5,.5))["boundary_shaft"]==1,"EXACT_BOUNDARY_ENDPOINT")
    need(run((.5,.5,.5),(.6,.5,.5))["boundary_shaft"]==0,"NO_BOUNDARY_INSIDE")
    need(run((-1,.5,.5),(2,.5,.5))["boundary_shaft"]==2,"TWO_ENCOUNTERS")
    return 13

def compare(measured, claimed):
    keys=("strict_inside_vertices","boundary_band_vertices","outside_vertices","min_signed_plane_margin_m")
    need(set(claimed)==set(keys),"MEASURE_FIELDS")
    need(all(type(claimed[k]) is int and claimed[k]==v for k,v in zip(keys[:3],measured[:3])),"COUNT_MISMATCH")
    value=claimed[keys[3]]
    need(type(value) in (int,float) and math.isfinite(value),"MARGIN_NONFINITE")
    error=abs(value-measured[3])
    need(error<=RESIDUAL,"MARGIN_MISMATCH")
    return error

def key(row):
    return (row["mode"],row["interpolation"],row["sample"])

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def verify(root):
    def read(name):
        raw=(root/name).read_bytes()
        return raw,json.loads(raw)
    raw,d=read("convex_straw_vertex_containment.json")
    pr,p=read("envelope_anchor_factorial.json")
    wr,w=read("factorial_vertex_witness.json")
    need(d["schema"]=="scp.r03.convex_straw_vertex_containment.v0" and d["boundary_band_m"]==EPS,"SCHEMA")
    need(d["packet_sha256"]==sha(pr) and d["vertex_witness_sha256"]==sha(wr) and w["packet_sha256"]==sha(pr),"BINDING")
    need(d["blend_sha256"]==p["input_sha256"]["blend"]==sha((root/"synthetic_face_r03.blend").read_bytes()),"BLEND_BINDING")
    need(d["physical_contact"]=="UNKNOWN" and d["physical_or_activity_acceptance"] is False and d["treatment_selected"] is False,"ACCEPTANCE")
    rows=d["records"]
    need(len(rows)==len(p["records"])==len(w["records"])==1152,"ROW_COVERAGE")
    # Native 96 Hz clock advances 500 audio samples, not 2000.
    samples=[r["sample"] for r in w["records"][:192]]
    need(samples==list(range(0,96000,500)),"CLOCK")
    props=d["prop_witness"]
    need([h["sample"] for h in props]==samples,"PROP_COVERAGE")
    hulls={}
    ends={}
    regions={}
    faces0=props[0]["triangles"]
    for h in props:
        v=h["world_vertices_m"]
        z=h["local_z_m"]
        need(h["triangles"]==faces0 and len(z)==len(v) and all(type(t) in (int,float) and math.isfinite(t) for t in z),"PROP_TOPOLOGY")
        hulls[h["sample"]]=reconstruct(v,h["triangles"])
        regions[h["sample"]]=[
            "mouth_cap" if all(abs(z[i]-max(z))<=1e-6 for i in t)
            else "far_cap" if all(abs(z[i]-min(z))<=1e-6 for i in t)
            else "shaft" for t in h["triangles"]]
        cap=[]
        for extreme in (max(z),min(z)):
            ids=[i for i,t in enumerate(z) if abs(t-extreme)<=1e-6]
            cap.append([math.fsum(v[i][j] for i in ids)/len(ids) for j in range(3)])
        ends[h["sample"]]=cap
    baseline={}
    summary=[]
    residual=0.
    edge_summary=[]
    edges=w['records'][0]['edges']
    need(len(edges)==744 and all(len(e)==2 and len(set(e))==2 and all(type(i) is int and 0<=i<362 for i in e) for e in edges) and len({tuple(sorted(e)) for e in edges})==744,'EDGE_TOPOLOGY')
    baseline_edges={}
    for index,(row,ref,vertices) in enumerate(zip(rows,p["records"],w["records"])):
        mode=("hard","pre","in")[index//384]
        interp=("linear","smooth")[(index//192)%2]
        sample=samples[index%192]
        need(key(row)==key(ref)==key(vertices)==(mode,interp,sample),"ROW_ORDER")
        for cap,k in zip(ends[sample],("mouth_cap_world_m","far_cap_world_m")):
            need(math.dist(cap,xyz(ref[k]))<=EPS,"CAP_BINDING")
        need(len(vertices["baseline"])==len(vertices["corrected"])==362,"LIP_COVERAGE")
        if sample not in baseline:
            baseline[sample]=(vertices["baseline"],measure(vertices["baseline"],hulls[sample]))
        original,b=baseline[sample]
        need(original==vertices["baseline"],"BASELINE_DRIFT")
        c=measure(vertices["corrected"],hulls[sample])
        need(vertices["edges"]==edges,"EDGE_TOPOLOGY_DRIFT")
        if sample not in baseline_edges:
            baseline_edges[sample]=edge_screen(original,edges,hulls[sample],regions[sample])
        if index%192==0:
            edge_summary.append({"mode":mode,"interpolation":interp,"baseline":Counter(),"corrected":Counter()})
        edge_summary[-1]["baseline"].update(baseline_edges[sample])
        edge_summary[-1]["corrected"].update(edge_screen(vertices["corrected"],edges,hulls[sample],regions[sample]))
        residual=max(residual,compare(b,row["baseline"]),compare(c,row["corrected"]))
        if index%192==0:
            summary.append({"mode":mode,"interpolation":interp,"baseline_inside_samples":0,"corrected_inside_samples":0,"corrected_min_margin_m":math.inf})
        s=summary[-1]
        s["baseline_inside_samples"]+=int(b[0]>0)
        s["corrected_inside_samples"]+=int(c[0]>0)
        s["corrected_min_margin_m"]=min(s["corrected_min_margin_m"],c[3])
    need(len(d["summary"])==len(summary),"SUMMARY_COVERAGE")
    for actual,claimed in zip(summary,d["summary"]):
        for k in actual:
            if k=="corrected_min_margin_m":
                need(math.isfinite(claimed[k]) and abs(actual[k]-claimed[k])<=RESIDUAL,"SUMMARY_MARGIN")
            else:
                need(actual[k]==claimed[k],"SUMMARY_COUNT")
    return {"schema":"scp.r03.independent_signed_straw.v0","signed_packet_sha256":sha(raw),"poses":len(hulls),"rows":len(rows),"max_margin_residual_m":residual,"summary":summary,"edge_screen":{"schema":"scp.r03.strict_interior_indexed_edges.v0","controls":edge_controls(),"semantics":"EPS_ERODED_SUPPORTING_HALFSPACES_SAMPLED_EDGES_ONLY","directional_counts":"LEGACY_INDEX_ORDER_DIAGNOSTIC_ONLY","boundary_counts":"UNDIRECTED_NEAR_ACTIVE_REGION_SETS","region_tie_m":REGION_TIE_M,"summary":edge_summary},"physical_contact":"UNKNOWN","physical_or_activity_acceptance":False}

def controls():
    v=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(0.,0.,1.)]
    f=[(0,2,1),(0,1,3),(0,3,2),(1,2,3)]
    h=reconstruct(v,f)
    m=measure([(.1,.1,.1),(0.,.1,.1),(-.2,.1,.1)],h)
    need(m[:3]==(1,1,1) and abs(m[3]+.1)<1e-12,"ANALYTIC")
    claim=dict(zip(("strict_inside_vertices","boundary_band_vertices","outside_vertices","min_signed_plane_margin_m"),m))
    need(compare(m,claim)==0,"REPLAY")
    bad=[lambda:reconstruct(v,f[:-1]),lambda:reconstruct(v,[tuple(reversed(t)) for t in f]),lambda:reconstruct(v,f+[f[0]]),lambda:measure([(float("nan"),0,0)],h),lambda:compare(m,{**claim,"strict_inside_vertices":0}),lambda:compare(m,{**claim,"min_signed_plane_margin_m":0}),lambda:compare(m,{**claim,"min_signed_plane_margin_m":float("nan")})]
    for test in bad:
        try:
            test()
        except ValueError:
            continue
        raise RuntimeError("NEGATIVE_ACCEPTED")
    return len(bad)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    count=controls()
    edge_count=edge_controls()
    if args.self_test:
        print(json.dumps({"negative_controls":count,"edge_controls":edge_count}))
        return
    need(args.artifact is not None,"ARTIFACT_REQUIRED")
    result=verify(args.artifact)
    result["negative_controls"]=count
    print(json.dumps(result,allow_nan=False,sort_keys=True))

if __name__=="__main__":
    main()
