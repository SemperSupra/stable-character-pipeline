#!/usr/bin/env python3
"""Native Gmsh donor screening on exact ephemeral Aaron panel boundaries."""
import collections,hashlib,json,math,sys,time
import gmsh
from mesh_quality import need,edge,area,polygon_area,incidence,metrics

def native_mesh(boundary,algorithm,size):
    gmsh.clear()
    gmsh.model.add("original_panel")
    for option,value in (("General.Terminal",0),("General.NumThreads",2),("Mesh.Algorithm",algorithm),
                         ("Mesh.ElementOrder",1),("Mesh.RecombineAll",0),("Mesh.MeshSizeMin",size),
                         ("Mesh.MeshSizeMax",size),("Mesh.MeshSizeExtendFromBoundary",0),
                         ("Mesh.MeshSizeFromPoints",1),("Mesh.MeshSizeFromCurvature",0)):
        gmsh.option.setNumber(option,value)
    n=len(boundary)
    point_tags=[gmsh.model.geo.addPoint(float(x),float(y),0.,size) for x,y in boundary]
    curves=[gmsh.model.geo.addLine(point_tags[i],point_tags[(i+1)%n]) for i in range(n)]
    signed=math.fsum(a[0]*b[1]-a[1]*b[0] for a,b in zip(boundary,boundary[1:]+boundary[:1]))
    loop=gmsh.model.geo.addCurveLoop(curves if signed>0 else [-x for x in curves[::-1]])
    surface=gmsh.model.geo.addPlaneSurface([loop])
    gmsh.model.geo.synchronize()
    for c in curves:gmsh.model.mesh.setTransfiniteCurve(c,2)
    start=time.perf_counter();gmsh.model.mesh.generate(2);seconds=time.perf_counter()-start
    tags,coords,_=gmsh.model.mesh.getNodes()
    points={int(t):[float(coords[3*i]),float(coords[3*i+1])] for i,t in enumerate(tags)}
    need(all(abs(float(coords[3*i+2]))<1e-8 for i in range(len(tags))),"nonplanar donor mesh")
    order=[];residual=0.
    for original,pt in zip(boundary,point_tags):
        tag,_,_=gmsh.model.mesh.getNodes(0,pt)
        need(len(tag)==1,"source point lost")
        t=int(tag[0]);order.append(t)
        residual=max(residual,math.dist(original,points[t]))
    need(len(set(order))==n and residual<1e-7,"boundary position or identity changed")
    for c,a,b in zip(curves,order,order[1:]+order[:1]):
        tags1,_,_=gmsh.model.mesh.getNodes(1,c,includeBoundary=True)
        need(set(map(int,tags1))=={a,b},"donor inserted unpaired boundary node")
    order+=sorted(set(points)-set(order));index={t:i for i,t in enumerate(order)}
    v=[points[t] for t in order]
    types,_,nodes=gmsh.model.mesh.getElements(2,surface)
    need(len(types)==1 and int(types[0])==2,"not linear triangle mesh")
    flat=list(map(int,nodes[0]));need(len(flat)%3==0,"element arity")
    faces=[[index[x] for x in flat[i:i+3]] for i in range(0,len(flat),3)]
    reversed_count=sum(area(v,f)<0 for f in faces)
    need(reversed_count in (0,len(faces)),"mixed native orientation")
    if reversed_count:faces=[f[::-1] for f in faces]
    return v,faces,residual,seconds,reversed_count
def audit(v,f,boundary_count,expected_area):
    n=len(v);b=boundary_count
    need(n>b and len(f)==2*n-b-2,"interior disk Euler count")
    need(set(i for t in f for i in t)==set(range(n)),"unused vertex")
    need(all(len(set(t))==3 and area(v,t)>1e-10 for t in f),"invalid triangle")
    inc=incidence(f);bd={edge(i,(i+1)%b) for i in range(b)}
    need(set(e for e,ids in inc.items() if len(ids)==1)==bd,"actual boundary changed")
    need(all(len(ids)==(1 if e in bd else 2) for e,ids in inc.items()),"edge incidence")
    need(n-len(inc)+len(f)==1,"Euler")
    dirs=collections.Counter((a,b) for t in f for a,b in zip(t,t[1:]+t[:1]))
    need(all(dirs[a,b]==dirs[b,a]==1 for (a,b),ids in inc.items() if len(ids)==2),"internal orientation")
    total=math.fsum(area(v,t) for t in f)
    need(abs(total-expected_area)<=1e-7*max(1.,expected_area),"area conservation")
    return total
def main():
    need(gmsh.__version__=="4.15.2","unexpected donor version")
    gmsh.initialize(["gmsh","-nopopup"],readConfigFiles=False)
    rows=[]
    try:
        for line in open(sys.argv[1],encoding="utf-8"):
            if not line.startswith("FULL_MESH_PAIR "):continue
            packet=json.loads(line[len("FULL_MESH_PAIR "):])
            if packet["scale"] not in (.9,1.1) or packet["chest"]!=.96 or packet["sa"]!=0:continue
            raw=packet["geometry_json"]
            need(hashlib.sha256(raw.encode()).hexdigest()==packet["sha256"],"source mesh hash")
            for side,m in zip(("front","back"),json.loads(raw)):
                boundary=m["vertices"];baseline=metrics(boundary,m["faces"]);n=len(boundary);expected=polygon_area(boundary)
                for algorithm in (5,6):
                    row=dict(scale=packet["scale"],pitch=packet["pitch"],side=side,algorithm=algorithm,target_size_mm=12,baseline_faces=len(m["faces"]),baseline=baseline,source_pair_sha256=packet["sha256"])
                    try:
                        v,f,r,t,rev=native_mesh(boundary,algorithm,12.)
                        a=audit(v,f,n,expected)
                        q=metrics(v,f)
                        row.update(status="VALID_BOUNDARY_MESH",vertices=len(v),interior_vertices=len(v)-n,faces=len(f),boundary_nodes=n,
                                   boundary_error_mm=r,area_error_mm2=abs(a-expected),native_reversed_faces=rev,meshing_seconds=t,quality=q,
                                   below5_fraction=q["below_5_deg"]/len(f),baseline_below5_fraction=baseline["below_5_deg"]/len(m["faces"]))
                        try:audit(v,f[:-1],n,expected)
                        except ValueError:row["missing_face_rejected"]=True
                        else:raise ValueError("missing-face control accepted")
                    except Exception as exc:
                        row.update(status="HOLD_DONOR_OR_VALIDATION",error_type=type(exc).__name__,reason=str(exc)[:240])
                    rows.append(row)
    finally:gmsh.finalize()
    need(len(rows)==16,"representative DOE coverage")
    print("GMSH_QUALITY_RECEIPT_BEGIN")
    print(json.dumps({"scope":"representative native Aaron exact-boundary constrained donor mesh; not simulation acceptance","gmsh":gmsh.__version__,"cases":len(rows),
         "valid":sum(r["status"]=="VALID_BOUNDARY_MESH" for r in rows),"rows":rows},sort_keys=True,allow_nan=False))
    print("GMSH_QUALITY_RECEIPT_END")
if __name__=="__main__":main()
