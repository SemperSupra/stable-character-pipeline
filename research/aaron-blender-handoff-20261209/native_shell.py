#!/usr/bin/env python3
"""Native Blender source-bound Aaron front/back assembly over original sphere proxy."""
import bpy,hashlib,json,math,statistics,sys
from collections import Counter
from pathlib import Path
from mathutils import Vector

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def bernstein(p,t):
    if len(p)==2:return [(1-t)*a+t*b for a,b in zip(*p)]
    return [math.fsum((p[0][i]*(1-t)**3,3*p[1][i]*t*(1-t)**2,3*p[2][i]*t*t*(1-t),p[3][i]*t**3)) for i in range(2)]
def validate(packet):
    need(packet["schema"]=="research.aaron.native_shell_handoff.v1" and packet["units"]=="mm","units/schema")
    src=json.loads(packet["source_json"]);need(hashlib.sha256(packet["source_json"].encode()).hexdigest()==packet["source_sha256"],"source artifact identity")
    need(src["units"]=="mm" and src["treatments"]=={"scale":.9,"chest":.96,"sa":0},"fixture source")
    plan=packet["plan"];meshes=packet["meshes"]
    need(len(meshes)==2 and len(packet["links"])==len(src["seamPairs"])==4,"coverage")
    for i,side in enumerate(("front","back")):
        m=meshes[i];p=plan["panels"][i];v=m["vertices"];faces=m["faces"];b=m["boundary_nodes"];n=len(v)
        need(m["side"]==side and b==len(p["vertices"]) and n>b and len(faces)==2*n-b-2,"mesh census")
        need(all(len(a)==2 and all(math.isfinite(x) for x in a) for a in v),"nonfinite input")
        need(all(math.dist(a,c)<1e-8 for a,c in zip(v[:b],p["vertices"])),"native boundary identity")
        edges=Counter();used=set()
        for f in faces:
            need(len(f)==3 and len(set(f))==3 and all(type(k) is int and 0<=k<n for k in f),"face indices")
            used.update(f)
            a,c,d=[v[k] for k in f]
            need((c[0]-a[0])*(d[1]-a[1])-(c[1]-a[1])*(d[0]-a[0])>0,"face winding")
            edges.update(tuple(sorted((a,c))) for a,c in zip(f,f[1:]+f[:1]))
        bd={tuple(sorted((j,(j+1)%b))) for j in range(b)}
        need(set(k for k,c in edges.items() if c==1)==bd and all(c==(1 if k in bd else 2) for k,c in edges.items()) and used==set(range(n)),"boundary incidence")
        seen=[]
        for j,c in enumerate(p["chains"]):
            ids=c["indices"];ts=c["t"]
            need(c["segment"]==j and len(ids)==len(ts) and len(ids)>=2 and ts[0]==0 and ts[-1]==1 and all(a<z for a,z in zip(ts,ts[1:])),"source curve chain")
            need(all(0<=a<b and z==(a+1)%b for a,z in zip(ids,ids[1:])),"source order")
            seen+=ids[:-1]
            for k,t in zip(ids,ts):need(math.dist(v[k],bernstein(src[side]["segments"][j],t))<1e-8,"source parameter point")
        need(seen==list(range(b)),"source boundary coverage")
    for p,s in zip(packet["links"],src["seamPairs"]):
        need((p["role"],p["copy"],p["front_segment"],p["back_segment"])==(s["role"],s["copy"],s["front"],s["back"]),"source semantic identity")
        for i,side in enumerate(("front","back")):
            need(p[side+"_indices"]==plan["panels"][i]["chains"][s[side]]["indices"],"exact source chain")
        need(len(p["front_indices"])==len(p["back_indices"]),"paired count")
    return src
def placement(packet,src):
    v=[];f=[];offsets=[];pins=[];pairs=[];roles=[]
    for i,side in enumerate(("front","back")):
        m=packet["meshes"][i];p=packet["plan"]["panels"][i];off=len(v);offsets.append(off)
        hem=src[side]["segments"][0][0]
        neck_i=next(j for j,s in enumerate(src[side]["semantic"]) if s["role"]=="neck" and s["copy"]=="original")
        neck=src[side]["segments"][neck_i][-1]
        axis=[neck[j]-hem[j] for j in range(2)];l=math.hypot(*axis);up=[a/l for a in axis];right=[-up[1],up[0]]
        h=src[side]["segments"][0][-1]
        if sum((h[j]-hem[j])*right[j] for j in range(2))<0:right=[-a for a in right]
        xyz=lambda a:(sum((a[j]-hem[j])*right[j] for j in range(2))*.001,.16 if i==0 else -.16,.25+sum((a[j]-hem[j])*up[j] for j in range(2))*.001)
        vv=[xyz(a) for a in m["vertices"]]
        for face in m["faces"]:
            a,b,c=[Vector(vv[j]) for j in face];n=(b-a).cross(c-a)
            need(abs(n.y)>1e-12,"placement degenerate")
            ff=face if n.y*(1 if i==0 else -1)>0 else list(reversed(face))
            f.append([off+j for j in ff])
        for a,b in zip(m["vertices"],vv):need(all(math.isfinite(x) for x in b),"placement nonfinite")
        pins.append(off+p["chains"][neck_i]["indices"][-1]);v.extend(vv)
    for p in packet["links"]:
        for a,b in zip(p["front_indices"],p["back_indices"]):
            pair=(offsets[0]+a,offsets[1]+b);need(pair not in pairs and not any(i in pins for i in pair),"duplicate or pinned seam")
            pairs.append(pair);roles.append(p["role"]+"/"+p["copy"])
    need(len(set(a for a,b in pairs))==len(pairs)==len(set(b for a,b in pairs)),"one-to-one loose edges")
    return v,f,pairs,pins,roles
def segment2(a,b):
    d=b-a;t=max(0.,min(1.,-a.dot(d)/d.length_squared)) if d.length_squared>1e-20 else 0.
    return (a+t*d).length_squared
def triangle2(a,b,c):
    u=b-a;v=c-a;n=u.cross(v);den=n.length_squared
    if den>1e-24:
        q=n*(a.dot(n)/den);w=q-a
        aa=u.dot(u);ab=u.dot(v);bb=v.dot(v);dd=aa*bb-ab*ab
        if dd>1e-24:
            s=(bb*w.dot(u)-ab*w.dot(v))/dd;t=(aa*w.dot(v)-ab*w.dot(u))/dd
            if s>=0 and t>=0 and s+t<=1:return q.length_squared
    return min(segment2(a,b),segment2(b,c),segment2(c,a))
def eval_points(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:out=[tuple(e.matrix_world @ q.co) for q in m.vertices]
    finally:e.to_mesh_clear()
    need(len(out)==len(o.data.vertices) and all(math.isfinite(x) for p in out for x in p),"native evaluated geometry")
    return out
def clearance(v,f,center,r):
    q=[Vector(p)-center for p in v];vertex=min(a.length for a in q)-r
    surface=math.sqrt(max(0.,min(triangle2(*(q[i] for i in face)) for face in f)))-r
    need(surface<=vertex+1e-6,"triangle oracle inconsistent")
    return vertex,surface
def run(v,f,pairs,pins,roles,sew,coll):
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
    s.frame_start=1;s.frame_end=24;s.render.fps=24;s.gravity=(0,0,-9.81)
    center=Vector((0,0,.25+.38*(max(x[2] for x in v)-.25)));r=.135
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=r,location=center)
    sphere=bpy.context.object;sphere.name="OriginalAnalyticSphere";sphere.modifiers.new("NativeCollider","COLLISION");sphere.collision.thickness_outer=.004
    sphere.select_set(False)
    m=bpy.data.meshes.new("AaronSourceShell");m.from_pydata(v,pairs,f);m.update()
    o=bpy.data.objects.new("AaronOriginalShell",m);bpy.context.collection.objects.link(o);bpy.context.view_layer.objects.active=o;o.select_set(True)
    edges={tuple(sorted((a,b))) for face in f for a,b in zip(face,face[1:]+face[:1])}
    need({tuple(sorted(e.vertices)) for e in m.edges}-edges==set(pairs),"native loose seam edge custody")
    need(len(m.polygons)==len(f) and len(m.vertices)==len(v),"native mesh census")
    vg=o.vertex_groups.new(name="NeckCenterSupport");vg.add(pins,1.,"REPLACE")
    mod=o.modifiers.new("NativeCloth","CLOTH");p=mod.settings;c=mod.collision_settings
    p.quality=5;p.mass=.02;p.tension_stiffness=15.;p.compression_stiffness=15.;p.shear_stiffness=5.;p.bending_stiffness=.3
    p.use_sewing_springs=sew;p.sewing_force_max=20.;p.vertex_group_mass=vg.name
    c.use_collision=coll;c.use_self_collision=False;c.distance_min=.004;c.collision_quality=3
    mod.point_cache.frame_start=1;mod.point_cache.frame_end=24
    need(p.use_sewing_springs==sew and c.use_collision==coll and p.vertex_group_mass==vg.name,"native settings")
    rest=[math.dist(v[a],v[b]) for a,b in sorted(edges)];need(min(rest)>0,"zero structural edge")
    rows=[];min_surface=math.inf;min_vertex=math.inf;peak_strain=0.;peak_pin=0.
    for frame in range(1,25):
        s.frame_set(frame);bpy.context.view_layer.update();xyz=eval_points(o)
        vc,sc=clearance(xyz,f,center,r);gaps=[math.dist(xyz[a],xyz[b]) for a,b in pairs]
        strain=max(abs(math.dist(xyz[a],xyz[b])/l-1.) for (a,b),l in zip(sorted(edges),rest))
        pin=max(math.dist(xyz[i],v[i]) for i in pins)
        min_surface=min(min_surface,sc);min_vertex=min(min_vertex,vc);peak_strain=max(peak_strain,strain);peak_pin=max(peak_pin,pin)
        if frame in (1,5,10,15,24):
            rows.append(dict(frame=frame,mean_gap_m=statistics.mean(gaps),max_gap_m=max(gaps),triangle_clearance_m=sc,vertex_clearance_m=vc,
               pin_drift_m=pin,max_edge_strain=strain,by_role={role:statistics.mean(g for g,k in zip(gaps,roles) if k==role) for role in sorted(set(roles))}))
    need(rows[0]["triangle_clearance_m"]>0 and abs(rows[0]["mean_gap_m"]-.32)<.03,"initial placement clearance/seam")
    return dict(sewing=sew,collision=coll,rows=rows,final=rows[-1],min_surface_m=min_surface,min_vertex_m=min_vertex,peak_strain=peak_strain,max_pin_drift_m=peak_pin,proxy_radius_m=r,proxy_center=list(center))
def main():
    filename=sys.argv[sys.argv.index("--")+1];raw=Path(filename).read_bytes();packet=json.loads(raw);src=validate(packet)
    import copy
    bad=copy.deepcopy(packet);n=bad["meshes"][1]["boundary_nodes"];bad["links"][0]["back_indices"]=[(i+1)%n for i in bad["links"][0]["back_indices"]]
    try:validate(bad)
    except RuntimeError:pass
    else:raise RuntimeError("shifted chain accepted")
    q=[(2,0,0),(-2,0,0),(0,2,0)]
    a,b=clearance(q,[(0,1,2)],Vector((0,0,0)),1.);need(a>0 and b<-.999,"triangle-only penetration control")
    v,f,pairs,pins,roles=placement(packet,src)
    # Verify original metric lengths after mm-to-m isometry (not a fitted placement).
    for i,m in enumerate(packet["meshes"]):
        off=0 if i==0 else len(packet["meshes"][0]["vertices"])
        for face in m["faces"]:
            for a,b in zip(face,face[1:]+face[:1]):
                need(abs(math.dist(v[off+a],v[off+b])-.001*math.dist(m["vertices"][a],m["vertices"][b]))<1e-9,"unit or placement distortion")
    cases=[run(v,f,pairs,pins,roles,s,c) for s,c in ((False,True),(True,False),(True,True))]
    off,nocoll,both=cases
    gates=dict(closure=both["final"]["mean_gap_m"]<.01 and both["final"]["max_gap_m"]<.02 and off["final"]["mean_gap_m"]>both["final"]["mean_gap_m"]+.005,
               contact_ablation=nocoll["min_surface_m"]<-.005,endpoint_surface=both["min_surface_m"]>=-.001,
               fixed_support=max(c["max_pin_drift_m"] for c in cases)<=1e-5)
    print("AARON_NATIVE_HANDOFF_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native actual original Aaron front/back shell, artificial neck supports and analytic sphere; not full garment or human fit",
        blender=bpy.app.version_string,packet_sha256=hashlib.sha256(raw).hexdigest(),source_sha256=packet["source_sha256"],
        vertices=len(v),triangles=len(f),loose_seam_edges=len(pairs),pins=pins,cases=cases,gates=gates,
        qualified=all(gates.values()),negative_controls=2),sort_keys=True,allow_nan=False))
    print("AARON_NATIVE_HANDOFF_RECEIPT_END")
if __name__=="__main__":main()
