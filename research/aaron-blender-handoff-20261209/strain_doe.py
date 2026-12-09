#!/usr/bin/env python3
"""Native Aaron strain localization and controlled assembly DOE, same admitted shell."""
import bpy, hashlib, json, math, statistics, sys
from pathlib import Path
from collections import deque,defaultdict
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_shell import need,validate,placement,clearance,eval_points

FRAMES=24
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return math.fsum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def basis(a,b,c):
    u=sub(b,a);v=sub(c,a);x=norm(u);y=dot(u,v)/x;z=norm(cross(u,v))/x
    need(x>0 and z>1e-12,"rest triangle")
    return x,y,z,.5*x*z
def principal(a,b,c,rest):
    x,y,z,area=rest;u=sub(b,a);v=sub(c,a)
    U=tuple(q/x for q in u);V=tuple((q-y*t)/z for q,t in zip(v,U))
    aa,bb,cc=dot(U,U),dot(V,V),dot(U,V)
    top=max(0.,(aa+bb+math.hypot(aa-bb,2*cc))/2)
    smax=math.sqrt(top)
    smin=norm(cross(U,V))/smax if smax>0 else 0.
    return smin,smax
def controls():
    r=basis((0,0,0),(2,0,0),(0,1,0))
    tests=[(((0,0,0),(2,0,0),(0,1,0)),(1,1)),
           (((1,2,3),(1,4,3),(0,2,3)),(1,1)),
           (((0,0,0),(3,0,0),(0,.5,0)),(.5,1.5)),
           (((0,0,0),(2,0,0),(1,1,0)),((math.sqrt(5)-1)/2,(math.sqrt(5)+1)/2))]
    for p,w in tests:need(max(abs(a-b) for a,b in zip(principal(*p,r),w))<1e-12,"principal strain oracle")
    return len(tests)
def hops(adj,seeds):
    dist={i:0 for i in seeds};q=deque(seeds)
    while q:
        i=q.popleft()
        for j in adj[i]:
            if j not in dist:dist[j]=dist[i]+1;q.append(j)
    need(len(dist)==len(adj),"disconnected region")
    return dist
def quantile(values,q):
    a=sorted(values);return a[math.ceil(q*len(a))-1]
def area_quantile(rows,q):
    s=0.;target=q*math.fsum(w for _,w in rows)
    for value,weight in sorted(rows):
        s+=weight
        if s>=target:return value
    return max(a for a,w in rows)
def prepare(v,f,pairs,pins,front_n):
    edges=sorted({tuple(sorted((a,b))) for face in f for a,b in zip(face,face[1:]+face[:1])})
    adj=[set() for _ in v]
    for a,b in edges:adj[a].add(b);adj[b].add(a)
    seam={i for p in pairs for i in p}
    hp,hs=hops(adj,pins),hops(adj,seam)
    def region(ids):
        side="front" if ids[0]<front_n else "back"
        need(all((i<front_n)==(ids[0]<front_n) for i in ids),"cross-panel structural element")
        label="support" if min(hp[i] for i in ids)<=1 else "seam" if min(hs[i] for i in ids)<=1 else "interior"
        return side+"/"+label
    ep=[(a,b,math.dist(v[a],v[b]),region((a,b))) for a,b in edges]
    tp=[(face,basis(*(v[i] for i in face)),region(face)) for face in f]
    need(min(e[2] for e in ep)>0,"zero rest edge")
    return ep,tp,hp,hs
def analyze(v,xyz,ep,tp,hp,hs,frame):
    vals=[];regions=defaultdict(list);worst=None
    for a,b,rest,region in ep:
        length=math.dist(xyz[a],xyz[b]);s=length/rest-1.;value=abs(s);vals.append(value);regions[region].append(value)
        if worst is None or value>worst["absolute"]:
            worst=dict(frame=frame,edge=[a,b],region=region,signed=s,absolute=value,rest_length_m=rest,deformed_length_m=length,
              rest_endpoints=[v[a],v[b]],current_endpoints=[xyz[a],xyz[b]],support_hops=min(hp[a],hp[b]),seam_hops=min(hs[a],hs[b]))
    tri=[];worst_tri=None
    for face,rest,region in tp:
        lo,hi=principal(*(xyz[i] for i in face),rest);s=max(abs(lo-1),abs(hi-1));w=rest[3];tri.append((s,w))
        if worst_tri is None or s>worst_tri["absolute"]:
            worst_tri=dict(frame=frame,face=face,region=region,min_stretch=lo,max_stretch=hi,absolute=s,rest_area_m2=w)
    total=math.fsum(w for s,w in tri)
    return dict(max_edge=worst["absolute"],edge_p95=quantile(vals,.95),edge_p99=quantile(vals,.99),worst_edge=worst,
      regional={k:dict(edges=len(a),maximum=max(a),p95=quantile(a,.95)) for k,a in sorted(regions.items())},
      max_principal=worst_tri["absolute"],principal_area_p95=area_quantile(tri,.95),
      area_above_25pct=math.fsum(w for s,w in tri if s>.25)/total,area_above_100pct=math.fsum(w for s,w in tri if s>1.)/total,worst_triangle=worst_tri)
def supports(packet,src,v,pairs,pins,mode):
    if mode=="point":return list(pins)
    out=set(pins);off=0;seam={i for p in pairs for i in p}
    for side,basepin,m,p in zip(("front","back"),pins,packet["meshes"],packet["plan"]["panels"]):
        for j,s in enumerate(src[side]["semantic"]):
            if s["role"]=="neck":
                for i in p["chains"][j]["indices"]:
                    k=i+off
                    if k not in seam and math.dist(v[k],v[basepin])<=.03:out.add(k)
        off+=len(m["vertices"])
    need(len(out)>len(pins) and not out&seam,"distributed support")
    return sorted(out)
def force_at(frame,mode):
    return 20. if mode=="constant" else .25+19.75*min(1.,(frame-1)/17)
def run(v,f,pairs,pins,roles,front_n,half,force_mode,support_mode):
    v=[(x,math.copysign(half,y),z) for x,y,z in v]
    ep,tp,hp,hs=prepare(v,f,pairs,pins,front_n)
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
    s.frame_start=1;s.frame_end=FRAMES;s.render.fps=24;s.gravity=(0,0,-9.81)
    center=Vector((0,0,.25+.38*(max(x[2] for x in v)-.25)));r=.135
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=r,location=center)
    sphere=bpy.context.object;sphere.modifiers.new("NativeCollider","COLLISION");sphere.collision.thickness_outer=.004;sphere.select_set(False)
    m=bpy.data.meshes.new("AaronStrainMesh");m.from_pydata(v,pairs,f);m.update()
    o=bpy.data.objects.new("AaronStrainShell",m);bpy.context.collection.objects.link(o);bpy.context.view_layer.objects.active=o;o.select_set(True)
    need({tuple(sorted(e.vertices)) for e in m.edges}-{(a,b) for a,b,_,_ in ep}==set(pairs),"sewing identity")
    vg=o.vertex_groups.new(name="NeckSupport");vg.add(pins,1.,"REPLACE")
    mod=o.modifiers.new("NativeCloth","CLOTH");p=mod.settings;c=mod.collision_settings
    p.quality=5;p.mass=.02;p.tension_stiffness=15.;p.compression_stiffness=15.;p.shear_stiffness=5.;p.bending_stiffness=.3
    p.use_sewing_springs=True;p.sewing_force_max=20.;p.vertex_group_mass=vg.name
    c.use_collision=True;c.use_self_collision=False;c.distance_min=.004;c.collision_quality=3
    mod.point_cache.frame_start=1;mod.point_cache.frame_end=FRAMES
    need(p.use_sewing_springs and c.use_collision and p.vertex_group_mass==vg.name,"native settings")
    if force_mode=="ramp":
        for frame in (1,18,24):
            p.sewing_force_max=force_at(frame,force_mode)
            need(p.keyframe_insert(data_path="sewing_force_max",frame=frame),"native force keyframe")
        action=o.animation_data.action
        curves=[q for q in action.fcurves if q.data_path.endswith("sewing_force_max")]
        need(len(curves)==1,"native force animation path")
        for q in curves[0].keyframe_points:q.interpolation="LINEAR"
    frames=[];peak_edge=None;peak_tri=None;min_surface=math.inf;max_pin=0.;peak_area=0.;force_error=0.
    for frame in range(1,FRAMES+1):
        s.frame_set(frame);bpy.context.view_layer.update()
        actual=p.sewing_force_max;force_error=max(force_error,abs(actual-force_at(frame,force_mode)))
        need(abs(actual-force_at(frame,force_mode))<2e-5,"native force schedule readback")
        xyz=eval_points(o);vc,sc=clearance(xyz,f,center,r);g=[math.dist(xyz[a],xyz[b]) for a,b in pairs]
        pin=max(math.dist(xyz[i],v[i]) for i in pins)
        a=analyze(v,xyz,ep,tp,hp,hs,frame)
        if peak_edge is None or a["max_edge"]>peak_edge["absolute"]:peak_edge=a["worst_edge"]
        if peak_tri is None or a["max_principal"]>peak_tri["absolute"]:peak_tri=a["worst_triangle"]
        min_surface=min(min_surface,sc);max_pin=max(max_pin,pin);peak_area=max(peak_area,a["area_above_25pct"])
        frames.append(dict(frame=frame,force=actual,mean_gap_m=statistics.mean(g),max_gap_m=max(g),triangle_clearance_m=sc,vertex_clearance_m=vc,pin_drift_m=pin,**a))
    need(frames[0]["triangle_clearance_m"]>0 and abs(frames[0]["mean_gap_m"]-2*half)<.03,"initial clearance")
    final=frames[-1]
    gates=dict(closure=final["mean_gap_m"]<.01 and final["max_gap_m"]<.02,endpoint_surface=min_surface>=-.001,fixed_support=max_pin<=1e-5)
    return dict(support=support_mode,half_separation_m=half,force_mode=force_mode,pins=len(pins),cases_frames=FRAMES,frames=frames,
      peak_edge=peak_edge,peak_triangle=peak_tri,peak_area_above_25pct=peak_area,min_surface_m=min_surface,max_pin_drift_m=max_pin,
      final_gap_m=final["mean_gap_m"],final_max_gap_m=final["max_gap_m"],force_error=force_error,gates=gates,
      geometry_pass=all(gates.values()),exploratory_25pct_edge_screen=peak_edge["absolute"]<=.25)
def main():
    args=sys.argv[sys.argv.index("--")+1:];raw=Path(args[0]).read_bytes();mode=args[1]
    need(mode in ("point","distributed"),"support mode")
    packet=json.loads(raw);src=validate(packet);v,f,pairs,pins,roles=placement(packet,src)
    pins=supports(packet,src,v,pairs,pins,mode)
    rows=[run(v,f,pairs,pins,roles,len(packet["meshes"][0]["vertices"]),half,force,mode) for half in (.16,.145) for force in ("constant","ramp")]
    # Preserve complete frame diagnostics, but never emit the full donor mesh.
    print("STRAIN_LOCALIZATION_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="actual native Aaron source shell, strain localization and support/separation/force screening only",
      support=mode,packet_sha256=hashlib.sha256(raw).hexdigest(),source_sha256=packet["source_sha256"],blender=bpy.app.version_string,
      oracle_controls=controls(),rows=rows),sort_keys=True,allow_nan=False))
    print("STRAIN_LOCALIZATION_RECEIPT_END")
if __name__=="__main__":main()
