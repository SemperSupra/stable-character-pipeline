#!/usr/bin/env python3
"""Native Blender cloth-modifier research: original two-panel seam and floor fixtures."""
import bpy, json, math, sys, statistics

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def fresh(gravity,frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.use_gravity=True;s.gravity=gravity
    return s
def grid(n,x0,x1,y0,y1,z,offset):
    v=[(x0+(x1-x0)*i/(n-1),y0+(y1-y0)*j/(n-1),z) for j in range(n) for i in range(n)]
    f=[]
    for j in range(n-1):
        for i in range(n-1):
            a=offset+j*n+i;b=a+1;c=a+n;d=c+1
            if (i+j)%2:f.extend([(a,b,c),(b,d,c)])
            else:f.extend([(a,b,d),(a,d,c)])
    return v,f
def mesh_object(name,v,f,loose=()):
    m=bpy.data.meshes.new(name+"Mesh");m.from_pydata(v,list(loose),f);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o;o.select_set(True)
    return o
def cloth(obj,quality,sewing,force,collision,frames):
    mod=obj.modifiers.new("NativeCloth","CLOTH");s=mod.settings;c=mod.collision_settings
    s.quality=quality;s.mass=.2
    s.tension_stiffness=15.;s.compression_stiffness=15.;s.shear_stiffness=5.;s.bending_stiffness=.3
    s.use_sewing_springs=sewing;s.sewing_force_max=force
    c.use_collision=collision;c.use_self_collision=False;c.distance_min=.008;c.collision_quality=3
    mod.point_cache.frame_start=1;mod.point_cache.frame_end=frames
    need(s.use_sewing_springs==sewing and c.use_collision==collision,"native property readback")
    return mod
def eval_points(o):
    deps=bpy.context.evaluated_depsgraph_get();ev=o.evaluated_get(deps)
    me=ev.to_mesh()
    try:out=[tuple(ev.matrix_world @ v.co) for v in me.vertices]
    finally:ev.to_mesh_clear()
    need(len(out)==len(o.data.vertices) and all(math.isfinite(a) for p in out for a in p),"native nonfinite or topology changed")
    return out
def structural_edges(faces):
    return sorted({tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1])})
def observe(points,rest,links,pairs):
    gaps=[math.dist(points[a],points[b]) for a,b in pairs]
    strain=[abs(math.dist(points[a],points[b])/math.dist(rest[a],rest[b])-1.) for a,b in links]
    return {"minimum_z_m":min(p[2] for p in points),"max_abs_edge_strain":max(strain),
            "mean_seam_gap_m":statistics.mean(gaps) if gaps else None,"max_seam_gap_m":max(gaps) if gaps else None,
            "centroid":[statistics.mean(p[c] for p in points) for c in range(3)]}
def seam_case(n,force,enabled):
    s=fresh((0,0,0),40)
    v1,f1=grid(n,-.21,-.03,-.12,.12,.15,0)
    v2,f2=grid(n,.03,.21,-.12,.12,.15,n*n)
    v=v1+v2;f=f1+f2;pairs=[(j*n+n-1,n*n+j*n) for j in range(n)]
    o=mesh_object("OriginalSewingPanels",v,f,pairs)
    links=structural_edges(f)
    native={tuple(sorted(e.vertices)) for e in o.data.edges}
    need(native-set(links)==set(pairs),"loose-edge sewing census")
    mod=cloth(o,7,enabled,force,False,40)
    rows=[]
    for i in range(1,41):
        s.frame_set(i);bpy.context.view_layer.update();p=eval_points(o)
        row=observe(p,v,links,pairs)
        if i in (1,5,10,20,30,40):rows.append(dict(frame=i,**row))
    need(abs(rows[0]["mean_seam_gap_m"]-.06)<1e-6,"sewing initial metric")
    return dict(n=n,force=force,sewing=enabled,loose_edge_count=len(pairs),rows=rows,final=rows[-1])
def floor_case(n,quality,collision):
    s=fresh((0,0,-9.81),42)
    v,f=grid(n,-.13,.13,-.13,.13,.24,0)
    floor=mesh_object("OriginalPlane",[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[(0,1,2,3)])
    floor.modifiers.new("NativeCollider","COLLISION")
    if floor.collision:floor.collision.thickness_outer=.008
    floor.select_set(False)
    o=mesh_object("OriginalFallingPatch",v,f)
    links=structural_edges(f);mod=cloth(o,quality,False,0.,collision,42)
    rows=[];minimum=math.inf
    for i in range(1,43):
        s.frame_set(i);bpy.context.view_layer.update();p=eval_points(o)
        row=observe(p,v,links,())
        minimum=min(minimum,row["minimum_z_m"])
        if i in (1,5,10,15,20,30,42):rows.append(dict(frame=i,**row))
    need(abs(rows[0]["minimum_z_m"]-.24)<1e-6,"floor initial metric")
    return dict(n=n,quality=quality,collision=collision,rows=rows,min_over_frames_m=minimum,final=rows[-1])
def main():
    lane=sys.argv[sys.argv.index("--")+1]
    cases=[];pairs=[]
    if lane=="sewing":
        for n in (5,8):
            for force in (5.,20.):
                a=seam_case(n,force,False);b=seam_case(n,force,True)
                cases.extend((a,b))
                baseline=a["final"]["mean_seam_gap_m"];observed=b["final"]["mean_seam_gap_m"]
                pairs.append(dict(n=n,force=force,disabled_final_gap_m=baseline,enabled_final_gap_m=observed,
                  relative_reduction=1-observed/max(baseline,1e-12),baseline_stable=abs(baseline-.06)<.001,
                  qualified=abs(baseline-.06)<.001 and observed<.03))
    elif lane=="floor":
        for n in (5,8):
            for quality in (5,10):
                a=floor_case(n,quality,False);b=floor_case(n,quality,True)
                cases.extend((a,b))
                pairs.append(dict(n=n,quality=quality,disabled_min_z_m=a["min_over_frames_m"],enabled_min_z_m=b["min_over_frames_m"],
                    enabled_final_min_z_m=b["final"]["minimum_z_m"],negative_detected=a["min_over_frames_m"]<-.05,
                    qualified=a["min_over_frames_m"]<-.05 and b["min_over_frames_m"]>=-.005 and abs(b["final"]["minimum_z_m"])<.05))
    else:raise ValueError("lane")
    need(len(cases)==8 and len(pairs)==4,"DOE coverage")
    print("NATIVE_CLOTH_RECEIPT_BEGIN")
    print(json.dumps({"scope":"native original synthetic Blender cloth modifier; no human, self-contact, calibrated material or garment fit", 
        "blender":bpy.app.version_string,"lane":lane,"cases":cases,"contrasts":pairs,
        "qualified_contrasts":sum(p["qualified"] for p in pairs)},sort_keys=True,allow_nan=False))
    print("NATIVE_CLOTH_RECEIPT_END")
if __name__=="__main__":main()
