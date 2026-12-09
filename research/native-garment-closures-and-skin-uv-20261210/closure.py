#!/usr/bin/env python3
"""Native Blender 4.0.2 original-only static fastener-coverage surrogate.
Compares unstitched / sparse / half / full loose seam edges under fixed outside anchors.
Not dynamic zipper, hardware latch mechanics, measured material or actual character fit.
"""
import bpy
import json
import math
import statistics
import sys

def need(ok,message):
    if not ok: raise RuntimeError(message)

def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1
    s.frame_end=36
    s.render.fps=24
    s.use_gravity=True
    s.gravity=(0.,0.,0.)
    return s

def panel(n,x0,x1,y0,y1,offset):
    v=[(x0+(x1-x0)*i/(n-1),y0+(y1-y0)*j/(n-1),.2) for j in range(n) for i in range(n)]
    faces=[]
    for j in range(n-1):
        for i in range(n-1):
            a=offset+j*n+i;b=a+1;c=a+n;d=c+1
            if (i+j)%2: faces.extend(((a,b,c),(b,d,c)))
            else: faces.extend(((a,b,d),(a,d,c)))
    return v,faces

def structural(faces):
    return sorted({tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1])})

def observe(obj):
    dg=bpy.context.evaluated_depsgraph_get()
    eo=obj.evaluated_get(dg)
    m=eo.to_mesh()
    try:
        p=[tuple(eo.matrix_world @ q.co) for q in m.vertices]
    finally:
        eo.to_mesh_clear()
    need(all(math.isfinite(x) for q in p for x in q),"nonfinite evaluated mesh")
    return p

def pairs_for(n,mode):
    allpairs=[(j*n+n-1,n*n+j*n) for j in range(n)]
    if mode=="none": return allpairs,[]
    if mode=="endpoints": return allpairs,[allpairs[0],allpairs[-1]]
    if mode=="half": return allpairs,[p for j,p in enumerate(allpairs) if j%2==0]
    if mode=="full": return allpairs,allpairs
    raise RuntimeError("invalid mode")

def validate_pairs(allpairs,selected):
    need(len(selected)==len(set(selected)),"duplicate closure edge")
    need(set(selected).issubset(set(allpairs)),"off-boundary closure edge")
    need(all(a!=b for a,b in selected),"self edge")

def run(n,mode,force):
    scene=fresh()
    v1,f1=panel(n,-.21,-.03,-.12,.12,0)
    v2,f2=panel(n,.03,.21,-.12,.12,n*n)
    vertices=v1+v2
    faces=f1+f2
    allpairs,selected=pairs_for(n,mode)
    validate_pairs(allpairs,selected)
    mesh=bpy.data.meshes.new("OriginalFastenerPanelMesh")
    mesh.from_pydata(vertices,selected,faces)
    mesh.update()
    obj=bpy.data.objects.new("OriginalFastenerPanel",mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    rest_edges=structural(faces)
    seen={tuple(sorted(e.vertices)) for e in obj.data.edges}
    need(seen-set(rest_edges)=={tuple(sorted(pair)) for pair in selected},"loose connection edge census")

    pins=[j*n for j in range(n)]+[n*n+j*n+n-1 for j in range(n)]
    group=obj.vertex_groups.new(name="OutsideBorderAnchors")
    group.add(pins,1.,"REPLACE")
    mod=obj.modifiers.new("NativeCloth","CLOTH")
    s=mod.settings;c=mod.collision_settings
    s.quality=7
    s.mass=.2
    s.tension_stiffness=15.
    s.compression_stiffness=15.
    s.shear_stiffness=5.
    s.bending_stiffness=.3
    s.vertex_group_mass=group.name
    s.use_sewing_springs=bool(selected)
    s.sewing_force_max=force
    c.use_collision=False
    c.use_self_collision=False
    mod.point_cache.frame_start=1
    mod.point_cache.frame_end=36
    need(s.vertex_group_mass==group.name and s.use_sewing_springs==bool(selected),"native closure readback")
    rest_lengths={edge:math.dist(vertices[edge[0]],vertices[edge[1]]) for edge in rest_edges}
    rows=[]
    for frame in range(1,37):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        p=observe(obj)
        need(len(p)==len(vertices),"native mesh topology changed")
        gaps=[math.dist(p[a],p[b]) for a,b in allpairs]
        strains=[abs(math.dist(p[a],p[b])/rest_lengths[a,b]-1) for a,b in rest_edges]
        drift=max(math.dist(p[i],vertices[i]) for i in pins)
        if frame in (1,12,24,36):
            rows.append(dict(frame=frame,mean_boundary_gap_m=statistics.mean(gaps),
                max_boundary_gap_m=max(gaps), selected_mean_gap_m=statistics.mean(gaps[j] for j,pair in enumerate(allpairs) if pair in selected) if selected else None,
                peak_structural_abs_strain=max(strains),max_anchor_drift_m=drift))
    need(abs(rows[0]["mean_boundary_gap_m"]-.06)<1e-6,"initial gap oracle")
    return dict(n=n,mode=mode,force=force,selected_count=len(selected),total_count=n,rows=rows,final=rows[-1])

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args)==1 and args[0] in ("5","8"),"n")
    n=int(args[0])
    allpairs,_=pairs_for(n,"full")
    try:
        validate_pairs(allpairs,[allpairs[0],allpairs[0]])
    except RuntimeError as err:
        need(str(err)=="duplicate closure edge","wrong negative")
    else:
        raise RuntimeError("duplicate closure accepted")
    try:
        validate_pairs(allpairs,[(0,1)])
    except RuntimeError as err:
        need(str(err)=="off-boundary closure edge","wrong boundary negative")
    else:
        raise RuntimeError("off-boundary closure accepted")
    cases=[]
    for force in (10.,30.):
        for mode in ("none","endpoints","half","full"):
            cases.append(run(n,mode,force))
    need(len(cases)==8,"full DOE")
    by={(r["force"],r["mode"]):r for r in cases}
    contrasts=[]
    for force in (10.,30.):
        off=by[(force,"none")]["final"]["mean_boundary_gap_m"]
        need(math.isfinite(off) and abs(off-.06)<.001,"unfastened baseline changed")
        for mode in ("endpoints","half","full"):
            target=by[(force,mode)]["final"]["mean_boundary_gap_m"]
            contrasts.append(dict(force=force,mode=mode,off_gap_m=off,on_gap_m=target,
                gap_reduction_m=off-target,
                peak_strain=by[(force,mode)]["final"]["peak_structural_abs_strain"]))
    need(len(contrasts)==6,"comparison census")
    print("NATIVE_CLOSURE_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native original-only static subset loose-edge sewing; NOT zipper/button hardware or measured fabric",
       blender=bpy.app.version_string,n=n,frames=36,cases=cases,contrasts=contrasts,
       duplicate_and_offboundary_rejected=True),sort_keys=True,allow_nan=False))
    print("NATIVE_CLOSURE_RECEIPT_END")

if __name__=="__main__":main()
