#!/usr/bin/env python3
"""One actual native Aaron body-shell pair: source-bound ephemeral physical handoff."""
import hashlib,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"freesewing-aaron-native-20261209"))
import gmsh
from curve_verify import verify,verify_pairs,integral,packet
from gmsh_quality import native_mesh,audit
from mesh_quality import need,polygon_area,metrics
from synchronized_mesh import check_native_pair

def metric(a,b):
    need(len(a)==len(b) and len(a)>1,"pair count")
    x=[math.dist(p,q) for p,q in zip(a,a[1:])]
    y=[math.dist(p,q) for p,q in zip(b,b[1:])]
    need(all(t>0 for t in x+y),"zero seam edge")
    return dict(front_mm=math.fsum(x),back_mm=math.fsum(y),
       signed_mm=math.fsum(v-u for u,v in zip(x,y)),integrated_absolute_mm=math.fsum(abs(v-u) for u,v in zip(x,y)),
       max_relative=max(abs(v-u)/max(u,v) for u,v in zip(x,y)),max_local_mm=max(abs(v-u) for u,v in zip(x,y)))
def bind(source,plan,meshes,links):
    # Incidence alone does not bind a chain to the originating seam.
    need(len(links)==len(source["seamPairs"])==4,"pair count")
    for p,s in zip(links,source["seamPairs"]):
        need((p["role"],p["copy"],p["front_segment"],p["back_segment"])==(s["role"],s["copy"],s["front"],s["back"]),"semantic pair")
        for i,k in ((0,"front"),(1,"back")):
            c=plan["panels"][i]["chains"][s[k]]
            need(p[k+"_indices"]==c["indices"],"source chain binding")
            need(all(math.dist(meshes[i]["vertices"][j],plan["panels"][i]["vertices"][j])<1e-8 for j in c["indices"]),"source boundary node binding")
def main():
    lines=Path(sys.argv[1]).read_text().splitlines();fold=packet(lines,"FOLD_RECEIPT_BEGIN")
    source_row=next(r for r in fold["rows"] if (r["scale"],r["chest"],r["sa"])==(.9,.96,0))
    q=[json.loads(l[len("EXACT_CURVE_PAIR "):]) for l in lines if l.startswith("EXACT_CURVE_PAIR ")]
    q=next(r for r in q if r["source_sha256"]==source_row["geometry_sha256"])
    raw=q["source_json"];source=json.loads(raw);digest=hashlib.sha256(raw.encode()).hexdigest()
    need(digest==q["source_sha256"]==source_row["geometry_sha256"],"native source hash")
    need(source["units"]=="mm" and source["treatments"]=={"scale":.9,"chest":.96,"sa":0},"selected fictional source")
    plan=next(p for p in q["plans"] if p["cap_mm"]==12)
    verify_pairs(source,plan);meshes=[]
    gmsh.initialize(["gmsh","-nopopup"],readConfigFiles=False)
    try:
        for i,side in enumerate(("front","back")):
            p=plan["panels"][i];verify(source[side],p,12.)
            v,f,e,elapsed,rev=native_mesh(p["vertices"],6,12.)
            a=audit(v,f,len(p["vertices"]),polygon_area(p["vertices"]));quality=metrics(v,f)
            need(quality["below_5_deg"]==0 and quality["max_edge_mm"]<=20.,"physical screening mesh gate")
            meshes.append(dict(side=side,vertices=v,faces=f,boundary_nodes=len(p["vertices"]),area_mm2=a,quality=quality))
    finally:gmsh.finalize()
    links=plan["links"];bind(source,plan,meshes,links)
    check_native_pair(meshes[0]["vertices"],meshes[0]["faces"],meshes[1]["vertices"],meshes[1]["faces"],links,meshes[0]["boundary_nodes"],meshes[1]["boundary_nodes"])
    seam_metrics=[]
    for p,s in zip(links,source["seamPairs"]):
        a,b=[ [meshes[i]["vertices"][j] for j in p[side+"_indices"]] for i,side in enumerate(("front","back"))]
        m=metric(a,b);m.update(role=p["role"],copy=p["copy"],
          source_front_arc_mm=integral(source["front"]["segments"][s["front"]],1.),
          source_back_arc_mm=integral(source["back"]["segments"][s["back"]],1.))
        seam_metrics.append(m)
    # Shifted chain preserves adjacency but violates semantic source binding.
    bad=json.loads(json.dumps(links));n=meshes[1]["boundary_nodes"]
    bad[0]["back_indices"]=[(j+1)%n for j in bad[0]["back_indices"]]
    try:bind(source,plan,meshes,bad)
    except ValueError:pass
    else:raise ValueError("shifted chain accepted")
    # Common subdivision must preserve integrated signed and absolute length mismatch.
    a=[[0,0],[12,0],[24,0]];b=[[0,0],[18,0],[24,0]]
    def refine(v):return [v[0],[(v[0][i]+v[1][i])/2 for i in range(2)],v[1],[(v[1][i]+v[2][i])/2 for i in range(2)],v[2]]
    x,y=metric(a,b),metric(refine(a),refine(b))
    need(x["signed_mm"]==y["signed_mm"]==0 and x["integrated_absolute_mm"]==y["integrated_absolute_mm"]==12 and y["max_local_mm"]<x["max_local_mm"],"integrated seam falsifier")
    payload=dict(schema="research.aaron.native_shell_handoff.v1",units="mm",source_json=raw,source_sha256=digest,plan=plan,
      meshes=meshes,links=links,seam_metrics=seam_metrics,scope="original parametric front/back shell only; no bindings or human assets")
    raw=json.dumps(payload,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
    Path(sys.argv[2]).write_bytes(raw)
    print("HANDOFF_EXPORT_RECEIPT_BEGIN")
    print(json.dumps(dict(source_sha256=digest,packet_sha256=hashlib.sha256(raw).hexdigest(),
      panels=[{k:m[k] for k in ("side","boundary_nodes","area_mm2","quality")}|dict(vertices=len(m["vertices"]),faces=len(m["faces"])) for m in meshes],
      seam_metrics=seam_metrics,paired_nodes=sum(len(p["front_indices"]) for p in links),negative_controls=2),sort_keys=True))
    print("HANDOFF_EXPORT_RECEIPT_END")
if __name__=="__main__":main()
