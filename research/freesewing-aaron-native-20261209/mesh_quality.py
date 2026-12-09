#!/usr/bin/env python3
"""Independent full-mesh audit and bounded boundary-preserving edge-flip challenger."""
import collections, hashlib, json, math, statistics, sys

def need(ok,msg):
    if not ok: raise ValueError(msg)
def edge(a,b): return tuple(sorted((a,b)))
def cross(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def area(v,f): return cross(*(v[i] for i in f))/2
def polygon_area(v): return abs(math.fsum(p[0]*q[1]-q[0]*p[1] for p,q in zip(v,v[1:]+v[:1])))/2
def incidence(faces):
    out=collections.defaultdict(list)
    for i,f in enumerate(faces):
        for a,b in zip(f,f[1:]+f[:1]): out[edge(a,b)].append(i)
    return out
def metrics(v,faces):
    angles=[];ratios=[];lengths=[]
    for f in faces:
        p,q,r=[v[i] for i in f]
        lengths.extend((math.dist(p,q),math.dist(q,r),math.dist(r,p)))
        angles.append(min(math.degrees(math.atan2(abs(cross(a,b,c)),(b[0]-a[0])*(c[0]-a[0])+(b[1]-a[1])*(c[1]-a[1]))) for a,b,c in ((p,q,r),(q,r,p),(r,p,q))))
        ratios.append(4*math.sqrt(3)*area(v,f)/(math.dist(p,q)**2+math.dist(q,r)**2+math.dist(r,p)**2))
    return dict(min_angle_deg=min(angles),median_min_angle_deg=statistics.median(angles),below_5_deg=sum(x<5 for x in angles),below_20_deg=sum(x<20 for x in angles),min_mean_ratio=min(ratios),median_mean_ratio=statistics.median(ratios),max_edge_mm=max(lengths))
def check(v,faces,chains):
    n=len(v);need(n>=3 and len(faces)==n-2,"disk size")
    need(all(len(p)==2 and all(math.isfinite(x) for x in p) for p in v),"nonfinite vertex")
    need(len({tuple(p) for p in v})==n,"duplicate vertex")
    for f in faces:
        need(len(f)==3 and len(set(f))==3 and all(type(i) is int and 0<=i<n for i in f),"face index")
        need(area(v,f)>1e-8/2,"face winding or degeneracy")
    inc=incidence(faces); boundary={edge(i,(i+1)%n) for i in range(n)}
    need(set(k for k,a in inc.items() if len(a)==1)==boundary,"boundary mismatch")
    need(all(len(a)==(1 if k in boundary else 2) for k,a in inc.items()),"edge multiplicity")
    need(n-len(inc)+len(faces)==1,"Euler characteristic")
    # Verify consistently oriented adjacent faces, not just undirected incidence.
    dirs=collections.Counter((a,b) for f in faces for a,b in zip(f,f[1:]+f[:1]))
    need(all(dirs[a,b]==dirs[b,a]==1 for (a,b),ids in inc.items() if len(ids)==2),"opposing face edge direction")
    seen=set()
    for c in chains:
        for a,b in zip(c["indices"],c["indices"][1:]):
            need(0<=a<n and b==(a+1)%n and edge(a,b) not in seen and edge(a,b) in boundary,"ordered source chain")
            seen.add(edge(a,b))
    need(seen==boundary,"chain coverage")
    adj=[[] for _ in faces]
    for ids in inc.values():
        if len(ids)==2:a,b=ids;adj[a].append(b);adj[b].append(a)
    visited={0};todo=[0]
    while todo:
        for j in adj[todo.pop()]:
            if j not in visited:visited.add(j);todo.append(j)
    need(len(visited)==len(faces),"disconnected face graph")
    a=math.fsum(area(v,f) for f in faces)
    need(abs(a-polygon_area(v))<=1e-7*max(1,a),"area conservation")
    return a
def minangle(v,f):
    p,q,r=[v[i] for i in f]
    return min(math.atan2(abs(cross(a,b,c)),(b[0]-a[0])*(c[0]-a[0])+(b[1]-a[1])*(c[1]-a[1])) for a,b,c in ((p,q,r),(q,r,p),(r,p,q)))
def ccw(v,f):
    return f if area(v,f)>0 else [f[0],f[2],f[1]]
def improve(v,faces,sweeps):
    out=[list(f) for f in faces];flips=0
    for _ in range(sweeps):
        inc=incidence(out);used=set();newedges=set();changed=0
        for (a,b),ids in sorted(inc.items()):
            if len(ids)!=2:continue
            i,j=ids
            if i in used or j in used:continue
            c=next(x for x in out[i] if x not in (a,b));d=next(x for x in out[j] if x not in (a,b))
            if c==d or edge(c,d) in inc or edge(c,d) in newedges:continue
            # Strictly convex quadrilateral on both old and new diagonals.
            if cross(v[a],v[b],v[c])*cross(v[a],v[b],v[d])>=0:continue
            if cross(v[c],v[d],v[a])*cross(v[c],v[d],v[b])>=0:continue
            x=ccw(v,[c,d,a]);y=ccw(v,[d,c,b])
            if min(area(v,x),area(v,y))<=5e-9:continue
            old=min(minangle(v,out[i]),minangle(v,out[j]));new=min(minangle(v,x),minangle(v,y))
            if new<=old+1e-9:continue
            if abs(area(v,x)+area(v,y)-area(v,out[i])-area(v,out[j]))>1e-7:continue
            out[i]=x;out[j]=y;used.update((i,j));newedges.add(edge(c,d));changed+=1
        flips+=changed
        if not changed:break
    return out,flips
def packet(lines,marker):
    i=lines.index(marker);return json.loads(lines[i+1])
def main():
    lines=open(sys.argv[1],encoding="utf-8").read().splitlines()
    compact=packet(lines,"MATCHED_BOUNDARY_RECEIPT_BEGIN")
    matches=packet(lines,"MATCHED_SEAM_RECEIPT_BEGIN")
    key=lambda r:(r["scale"],r["chest"],r["sa"])
    bykey={key(r):r for r in compact["rows"]};mb={key(r):r for r in matches["rows"]}
    observed=set();rows=[];node_count=0;bad=0;all_vertices=0;all_faces=0
    for line in lines:
        if not line.startswith("FULL_MESH_PAIR "):continue
        row=json.loads(line[len("FULL_MESH_PAIR "):]);k=key(row);pitch=row["pitch"]
        need((k,pitch) not in observed,"duplicate geometry receipt");observed.add((k,pitch))
        raw=row["geometry_json"];digest=hashlib.sha256(raw.encode()).hexdigest()
        summary=next(m for m in bykey[k]["meshes"] if m["pitch"]==pitch)
        need(digest==row["sha256"]==summary["mesh_sha256"],"geometry source binding")
        front,back=json.loads(raw)
        for link in summary["links"]:
            matched=next(m for m in mb[k]["matches"] if m["role"]==link["role"] and m["copy"]==link["copy"] and m["pitch_mm"]==pitch)
            f,b=link["front_indices"],link["back_indices"]
            need(len(f)==len(b)==len(matched["samples"]),"paired chain length")
            for fi,bi,s in zip(f,b,matched["samples"]):
                need(math.dist(front["vertices"][fi],s["front_point"])<=1e-7 and math.dist(back["vertices"][bi],s["back_point"])<=1e-7,"sample binding")
            node_count+=len(f)
        for side,mesh in (("front",front),("back",back)):
            v,f,c=mesh["vertices"],mesh["faces"],mesh["chains"]
            a=check(v,f,c)
            need(len(v)==summary[side]["vertices"] and len(f)==summary[side]["faces"],"parent census")
            need(abs(a-mesh["area_mm2"])<=1e-7*max(1,a),"native area binding")
            all_vertices+=len(v);all_faces+=len(f)
            treatments={}
            before=metrics(v,f)
            for cap in (4,16):
                refined,flips=improve(v,f,cap)
                ar=check(v,refined,c);after=metrics(v,refined)
                need(abs(ar-a)<=1e-7*max(1,a),"refinement area")
                need(after["min_angle_deg"]>=before["min_angle_deg"]-1e-8,"quality regression")
                treatments[str(cap)]={"flips":flips,"metrics":after,"faces_sha256":hashlib.sha256(json.dumps(refined,separators=(",",":")).encode()).hexdigest()}
            # Two independent negative mutations, one absent face and one reversed face.
            for mutant in (f[:-1],[f[0][::-1]]+f[1:]):
                try:check(v,mutant,c)
                except ValueError:bad+=1
                else:raise ValueError("invalid topology accepted")
            rows.append(dict(scale=k[0],chest=k[1],sa=k[2],pitch=pitch,side=side,vertices=len(v),faces=len(f),before=before,treatments=treatments))
    need(len(observed)==24 and len(rows)==48 and all_vertices==32320 and all_faces==32224 and node_count==3608,"full coverage")
    print("MESH_QUALITY_RECEIPT_BEGIN")
    print(json.dumps({"scope":"independent full planar disk audit and bounded interior edge flips, no physical solver or garment fit", "full_pairs":len(observed),"full_panels":len(rows),"vertices":all_vertices,"faces":all_faces,"paired_nodes":node_count,"negative_controls":bad,"rows":rows},sort_keys=True,allow_nan=False))
    print("MESH_QUALITY_RECEIPT_END")
if __name__=="__main__":main()
