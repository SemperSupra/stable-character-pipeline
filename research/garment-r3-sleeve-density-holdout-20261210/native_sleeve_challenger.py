#!/usr/bin/env python3
"""Source-original Blender negative-ease body/collision proxy (NOT pressure).
Animated rigid cylindrical mannequin grows inside a cloth sleeve. No actual
human morphology, real pressure gauge, calibrated textile, or safety result.
"""
import bpy,json,math,sys

def require(cond,why):
    if not cond: raise RuntimeError(why)
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1;s.frame_end=72;s.render.fps=24
    s.use_gravity=True;s.gravity=(0.,0.,0.)
    return s
def cylinder(name,n,r,zs):
    v=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for z in zs for i in range(n)]
    faces=[]
    for j in range(len(zs)-1):
        for i in range(n):
            nxt=(i+1)%n
            faces.append((j*n+i,j*n+nxt,(j+1)*n+nxt,(j+1)*n+i))
    m=bpy.data.meshes.new(name+"Mesh");m.from_pydata(v,[],faces);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o;o.select_set(True)
    return o,v,faces
def sampled(obj):
    dg=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dg)
    me=ev.to_mesh()
    try:out=[tuple(ev.matrix_world @ q.co) for q in me.vertices]
    finally:ev.to_mesh_clear()
    require(all(math.isfinite(x) for p in out for x in p),"nonfinite evaluated mesh")
    return out
def run(n,restRadius,collision):
    sc=fresh()
    body,_,_=cylinder("OriginalAnimatedBodyCylinder",n,.125,[-.5,.5])
    basis=body.shape_key_add(name="BaseBody")
    expanded=body.shape_key_add(name="ExpandedBody")
    for p in expanded.data:
        p.co.x*=.155/.125
        p.co.y*=.155/.125
    for frame,value in ((1,0.),(36,1.),(72,0.)):
        expanded.value=value;expanded.keyframe_insert(data_path="value",frame=frame)
    body.modifiers.new("BodyCollision","COLLISION")
    if body.collision:body.collision.thickness_outer=.004
    cloth,rest,faces=cylinder("OriginalClothSleeve",n,restRadius,[-.30,-.10,.10,.30])
    top=list(range(3*n,4*n))
    # A flared anchored collar must remain outside the maximum body radius.
    # Otherwise the pinned ring creates an unavoidable collision independent
    # of the solver. Retain the source-original geometry and rest-edge lengths.
    pinnedRadius=max(restRadius,.175)
    for i in top:
        x,y,z=rest[i]
        scale=pinnedRadius/restRadius
        rest[i]=(x*scale,y*scale,z)
        cloth.data.vertices[i].co.x=x*scale
        cloth.data.vertices[i].co.y=y*scale
    cloth.data.update()
    vg=cloth.vertex_groups.new(name="TopRingAnchor");vg.add(top,1.,"REPLACE")
    mod=cloth.modifiers.new("ClothSolver","CLOTH")
    st=mod.settings;col=mod.collision_settings
    st.quality=7;st.mass=.2;st.tension_stiffness=15.;st.compression_stiffness=15.
    st.shear_stiffness=5.;st.bending_stiffness=.3;st.vertex_group_mass=vg.name
    col.use_collision=collision;col.use_self_collision=False;col.distance_min=.004
    mod.point_cache.frame_start=1;mod.point_cache.frame_end=72
    require(col.use_collision==collision and st.vertex_group_mass==vg.name,"native setting readback")
    edges=sorted({tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1])})
    restLens={e:math.dist(rest[e[0]],rest[e[1]]) for e in edges}
    rows=[];minClear=math.inf;minFree=math.inf;maxStrain=0.;maxAnchorDrift=0.;minAt36=None;freeAt36=None
    freeIndices=list(range(0,3*n))
    require(len(freeIndices)>0 and pinnedRadius>=.175,"clearance observation contract")
    for frame in range(1,73):
        sc.frame_set(frame);bpy.context.view_layer.update()
        coords=sampled(cloth);bodyCoords=sampled(body)
        radius=sum(math.hypot(p[0],p[1]) for p in bodyCoords)/len(bodyCoords)
        require(.124<=radius<=.156,"body scale wrong")
        clear=min(math.hypot(p[0],p[1])-radius for p in coords)
        freeClear=min(math.hypot(coords[i][0],coords[i][1])-radius for i in freeIndices)
        strained=max(abs(math.dist(coords[a],coords[b])/restLens[a,b]-1) for a,b in edges)
        drift=max(math.dist(coords[i],rest[i]) for i in top)
        minClear=min(minClear,clear);minFree=min(minFree,freeClear);maxStrain=max(maxStrain,strained);maxAnchorDrift=max(maxAnchorDrift,drift)
        if frame==36:minAt36=clear;freeAt36=freeClear
        if frame in (1,18,36,54,72):
            rows.append(dict(frame=frame,body_radius_m=radius,min_vertex_radial_clearance_m=clear,
              min_free_vertex_clearance_m=freeClear,
              max_abs_structural_edge_strain=strained,max_pin_drift_m=drift))
    require(len(rows)==5 and math.isfinite(minClear) and minAt36 is not None and freeAt36 is not None,"missing control")
    return dict(n=n,rest_radius_m=restRadius,pinned_collar_radius_m=pinnedRadius,collision=collision,frames=72,
      sampled=rows,min_clearance_all_frames_m=minClear,min_free_clearance_all_frames_m=minFree,
      clearance_frame36_m=minAt36,free_clearance_frame36_m=freeAt36,
      max_edge_strain_all_frames=maxStrain,max_pin_drift_all_frames_m=maxAnchorDrift)
def main():
    args=sys.argv[sys.argv.index("--")+1:]
    require(len(args)==1 and args[0] in ("16","24","32"),"mesh argument")
    n=int(args[0]);cases=[]
    for restRadius in (.140,.180):
        for on in (False,True):
            cases.append(run(n,restRadius,on))
    require(len(cases)==4 and len({(c["rest_radius_m"],c["collision"]) for c in cases})==4,"DOE coverage")
    paired=[]
    for radius in (.140,.180):
        a=next(c for c in cases if c["rest_radius_m"]==radius and not c["collision"])
        b=next(c for c in cases if c["rest_radius_m"]==radius and c["collision"])
        paired.append(dict(rest_radius_m=radius,
          off_at36_m=a["clearance_frame36_m"],on_at36_m=b["clearance_frame36_m"],
          free_off_at36_m=a["free_clearance_frame36_m"],free_on_at36_m=b["free_clearance_frame36_m"],
          free_difference_m=b["free_clearance_frame36_m"]-a["free_clearance_frame36_m"],
          on_has_free_vertex_penetration_at36=b["free_clearance_frame36_m"]<0))
    print("NATIVE_SLEEVE_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="original-only native Blender cylindrical moving body/collision; not a pressure or human fit simulation",
       blender=bpy.app.version_string,n=n,source_original=True,cases=cases,pairs=paired),sort_keys=True,allow_nan=False))
    print("NATIVE_SLEEVE_RECEIPT_END")
if __name__=="__main__":main()
