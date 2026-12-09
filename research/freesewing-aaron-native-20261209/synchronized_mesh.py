#!/usr/bin/env python3
"""Native Gmsh on synchronized subdivisions of exact, already sampled panel boundaries."""
import hashlib,json,math,sys,statistics
import gmsh
from gmsh_quality import native_mesh,audit
from mesh_quality import need,polygon_area,metrics,incidence

CAPS=(6.,12.)
def key(r):return (r["scale"],r["chest"],r["sa"])
def blend(a,b,t):return [a[c]+(b[c]-a[c])*t for c in range(2)]
def counts(v,cap):
    return [max(1,math.ceil(math.dist(p,v[(i+1)%len(v)])/cap)) for i,p in enumerate(v)]
def ordered(chain,n):
    need(len(chain)>=2 and len(set(chain))==len(chain),"chain identity")
    need(all(type(i) is int and 0<=i<n for i in chain),"chain range")
    need(all(b==(a+1)%n for a,b in zip(chain,chain[1:])),"chain direction")
def split(v,c):
    out=[];starts=[]
    for i,p in enumerate(v):
        starts.append(len(out));out.append(p)
        out.extend(blend(p,v[(i+1)%len(v)],k/c[i]) for k in range(1,c[i]))
    return out,starts
def expanded_chain(chain,starts,c,n):
    idx=[]
    for a,b in zip(chain,chain[1:]):
        need(b==(a+1)%n,"nonboundary link")
        idx.extend(range(starts[a],starts[a]+c[a]))
    idx.append(starts[chain[-1]])
    return idx
def check_split(old,new,starts,c,cap):
    need(len(new)==sum(c) and len(starts)==len(old),"split census")
    need(all(new[j]==old[i] for i,j in enumerate(starts)),"old vertex moved")
    maxedge=0.;maxdev=0.
    for i,p in enumerate(old):
        q=old[(i+1)%len(old)]
        for k in range(c[i]+1):
            j=(starts[i]+k)%len(new);expected=blend(p,q,k/c[i])
            maxdev=max(maxdev,math.dist(new[j],expected))
            if k<c[i]:maxedge=max(maxedge,math.dist(new[j],new[(j+1)%len(new)]))
    need(maxdev<1e-8 and maxedge<=cap+1e-8,"chord split violated")
    need(abs(polygon_area(old)-polygon_area(new))<1e-7*max(1.,polygon_area(old)),"polygon area changed")
    return maxedge,maxdev
def pair_split(front,back,links,cap):
    fv,bv=front["vertices"],back["vertices"];fc,bc=counts(fv,cap),counts(bv,cap)
    fe=set();be=set()
    for p in links:
        a,b=p["front_indices"],p["back_indices"]
        ordered(a,len(fv));ordered(b,len(bv))
        need(len(a)==len(b),"source paired counts")
        for i,j in zip(a[:-1],b[:-1]):
            need(i not in fe and j not in be,"paired edge repeated")
            fe.add(i);be.add(j);m=max(fc[i],bc[j]);fc[i]=bc[j]=m
    f,fs=split(fv,fc);b,bs=split(bv,bc)
    fm,fd=check_split(fv,f,fs,fc,cap);bm,bd=check_split(bv,b,bs,bc,cap)
    pairs=[];gap=0.;subdivisions=0
    for p in links:
        af,ab=p["front_indices"],p["back_indices"]
        ai=expanded_chain(af,fs,fc,len(fv));bi=expanded_chain(ab,bs,bc,len(bv))
        need(len(ai)==len(bi),"refined chain mismatch");ordered(ai,len(f));ordered(bi,len(b))
        need(all(fc[i]==bc[j] for i,j in zip(af[:-1],ab[:-1])),"paired subdivision mismatch")
        # Each refined chord has the same fractional subdivision on the corresponding old edge.
        for i,j in zip(af[:-1],ab[:-1]):
            for k in range(fc[i]+1):
                u=k/fc[i]
                need(math.dist(f[(fs[i]+k)%len(f)],blend(fv[i],fv[(i+1)%len(fv)],u))<1e-8,"front fraction")
                need(math.dist(b[(bs[j]+k)%len(b)],blend(bv[j],bv[(j+1)%len(bv)],u))<1e-8,"back fraction")
            subdivisions+=fc[i]-1
        for i,j,k,l in zip(ai,ai[1:],bi,bi[1:]):gap=max(gap,abs(math.dist(f[i],f[j])-math.dist(b[k],b[l])))
        pairs.append(dict(role=p["role"],copy=p["copy"],front_indices=ai,back_indices=bi))
    return f,b,pairs,dict(old_nodes=len(fv)+len(bv),new_nodes=len(f)+len(b),inserted=len(f)+len(b)-len(fv)-len(bv),
      paired_insertions=subdivisions,paired_nodes=sum(len(p["front_indices"]) for p in pairs),max_paired_chord_gap_mm=gap,
      boundary_max_mm=max(fm,bm),chord_residual_mm=max(fd,bd))
def check_native_pair(vf,ff,vb,fb,pairs,nf,nb):
    fe=incidence(ff);be=incidence(fb)
    for p in pairs:
        a,b=p["front_indices"],p["back_indices"]
        ordered(a,nf);ordered(b,nb);need(len(a)==len(b),"native pair length")
        for i,j,k,l in zip(a,a[1:],b,b[1:]):
            need(len(fe.get(tuple(sorted((i,j))),()))==1 and len(be.get(tuple(sorted((k,l))),()))==1,"native seam not boundary")
def main():
    need(gmsh.__version__=="4.15.2","donor version")
    lines=open(sys.argv[1],encoding="utf-8").read().splitlines()
    ix=lines.index("MATCHED_BOUNDARY_RECEIPT_BEGIN");parent=json.loads(lines[ix+1]);summaries={key(r):r for r in parent["rows"]}
    gmsh.initialize(["gmsh","-nopopup"],readConfigFiles=False);rows=[];controls=0;plans=[]
    try:
        for line in lines:
            if not line.startswith("FULL_MESH_PAIR "):continue
            p=json.loads(line[len("FULL_MESH_PAIR "):]);k=key(p)
            is_reference=p["scale"] in (.9,1.1) and p["chest"]==.96 and p["sa"]==0
            is_holdout=p["scale"]==1. and p["chest"]==1.04 and p["sa"]==0
            if not (is_reference or is_holdout):continue
            raw=p["geometry_json"];digest=hashlib.sha256(raw.encode()).hexdigest()
            summary=next(m for m in summaries[k]["meshes"] if m["pitch"]==p["pitch"])
            need(digest==p["sha256"]==summary["mesh_sha256"],"source binding")
            front,back=json.loads(raw);links=summary["links"]
            for cap in CAPS:
                f,b,pairs,stats=pair_split(front,back,links,cap)
                # Reversed source chain must be rejected before native execution.
                mutant=[dict(q) for q in links];mutant[0]["back_indices"]=mutant[0]["back_indices"][::-1]
                try:pair_split(front,back,mutant,cap)
                except ValueError:controls+=1
                else:raise ValueError("reversed source chain accepted")
                plan=dict(scale=k[0],chest=k[1],sa=k[2],pitch=p["pitch"],cap_mm=cap,cohort="reference" if is_reference else "holdout",source_sha256=digest,**stats)
                plans.append(plan)
                for alg in (5,6):
                    row=dict(**plan,algorithm=alg,interior_size_mm=12.)
                    try:
                        result={}
                        meshes=[]
                        for side,v in (("front",f),("back",b)):
                            out,faces,residual,elapsed,rev=native_mesh(v,alg,12.)
                            a=audit(out,faces,len(v),polygon_area(v));q=metrics(out,faces)
                            result[side]=dict(vertices=len(out),faces=len(faces),interior=len(out)-len(v),boundary_residual_mm=residual,
                               area_error_mm2=abs(a-polygon_area(v)),quality=q,below5_fraction=q["below_5_deg"]/len(faces))
                            meshes.append((out,faces))
                        check_native_pair(*meshes[0],*meshes[1],pairs,len(f),len(b))
                        row.update(status="VALID_SYNCHRONIZED_BOUNDARY",panels=result)
                        # Perturb the actual refined index correspondence, independent of geometry generation.
                        bad=[dict(q) for q in pairs];bad[0]["back_indices"]=bad[0]["back_indices"][::-1]
                        try:check_native_pair(*meshes[0],*meshes[1],bad,len(f),len(b))
                        except ValueError:row["reversed_native_chain_rejected"]=True
                        else:raise ValueError("native reversal accepted")
                    except Exception as exc:
                        row.update(status="HOLD_DONOR_OR_VALIDATION",error_type=type(exc).__name__,reason=str(exc)[:240])
                    rows.append(row)
    finally:gmsh.finalize()
    need(len(plans)==12 and len(rows)==24 and controls==12,"DOE coverage")
    print("SYNCHRONIZED_MESH_RECEIPT_BEGIN")
    print(json.dumps({"scope":"chord-level source-preserving synchronized subdivision, not curve resampling or physical fit","plans":plans,
      "pair_treatments":len(rows),"valid_pair_treatments":sum(r["status"]=="VALID_SYNCHRONIZED_BOUNDARY" for r in rows),
      "source_reversal_controls":controls,"rows":rows},sort_keys=True,allow_nan=False))
    print("SYNCHRONIZED_MESH_RECEIPT_END")
if __name__=="__main__":main()
