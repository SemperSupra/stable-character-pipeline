#!/usr/bin/env python3
"""Native original deforming cloth with visible vs hidden load-bearing plane."""
import bpy,json,math,sys
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def grid(n,z):
    v=[(-.13+.26*i/(n-1),-.13+.26*j/(n-1),z) for j in range(n) for i in range(n)]
    faces=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1
            if (i+j)%2:faces.extend(((a,b,c),(b,d,c)))
            else:faces.extend(((a,b,d),(a,d,c)))
    return v,faces
def native_points(o):
    dg=bpy.context.evaluated_depsgraph_get();ev=o.evaluated_get(dg)
    me=ev.to_mesh()
    try:out=[tuple(ev.matrix_world @ q.co) for q in me.vertices]
    finally:ev.to_mesh_clear()
    need(all(math.isfinite(x) for p in out for x in p),"nonfinite cloth result")
    return out
def run(n,hidden,enabled):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.frame_start=1;s.frame_end=42;s.render.fps=24
    s.use_gravity=True;s.gravity=(0,0,-9.81)
    m=bpy.data.meshes.new("OriginalSupportPlaneMesh")
    m.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
    m.update()
    ground=bpy.data.objects.new("OriginalMechanicalSupport",m)
    bpy.context.collection.objects.link(ground)
    ground.hide_render=hidden
    ground["design_hidden"]=hidden
    ground["mechanically_active"]=enabled
    ground["source_class"]="original_synthetic"
    if enabled:
        ground.modifiers.new("NativeMechanicalCollider","COLLISION")
        if ground.collision:ground.collision.thickness_outer=.008
    verts,faces=grid(n,.24)
    cloth_mesh=bpy.data.meshes.new("OriginalFallingClothMesh")
    cloth_mesh.from_pydata(verts,[],faces);cloth_mesh.update()
    cloth=bpy.data.objects.new("OriginalFallingCloth",cloth_mesh)
    bpy.context.collection.objects.link(cloth)
    bpy.context.view_layer.objects.active=cloth;cloth.select_set(True)
    mod=cloth.modifiers.new("OriginalCloth","CLOTH")
    st=mod.settings;co=mod.collision_settings
    st.quality=7;st.mass=.2;st.tension_stiffness=15.;st.compression_stiffness=15.
    st.shear_stiffness=5.;st.bending_stiffness=.3
    co.use_collision=True;co.use_self_collision=False;co.distance_min=.008;co.collision_quality=3
    mod.point_cache.frame_start=1;mod.point_cache.frame_end=42
    rows=[]
    for frame in range(1,43):
        s.frame_set(frame);bpy.context.view_layer.update()
        points=native_points(cloth)
        height=min(p[2] for p in points)
        if frame in (1,10,20,30,42):
            rows.append({"frame":frame,"min_z_m":height})
    need(len(rows)==5 and abs(rows[0]["min_z_m"]-.24)<1e-6,
         "source geometry invalid")
    return {"n":n,"hidden":hidden,"collider":enabled,
      "min_sampled_z_m":min(r["min_z_m"] for r in rows),
      "final_min_z_m":rows[-1]["min_z_m"],"rows":rows,
      "support_vertices":len(ground.data.vertices),
      "support_hide_render":bool(ground.hide_render),
      "collider_modifier":any(m.type=="COLLISION" for m in ground.modifiers)}
def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args)==1 and args[0] in ("5","8"),"mesh sample")
    n=int(args[0])
    cases=[run(n,False,True),run(n,True,True),run(n,True,False)]
    visible,hidden,off=cases
    need(visible["collider_modifier"] and hidden["collider_modifier"] and not off["collider_modifier"],"collider census")
    need(not visible["support_hide_render"] and hidden["support_hide_render"] and off["support_hide_render"],"view/render metadata")
    delta=abs(visible["final_min_z_m"]-hidden["final_min_z_m"])
    need(delta<.004,"hidden support changed cloth deformation")
    need(hidden["final_min_z_m"]>off["final_min_z_m"]+.08,"hidden support not load bearing")
    need(off["min_sampled_z_m"]<-.05,"collision-off adverse control did not fall")
    need(hidden["min_sampled_z_m"]>-.02,"support-on cloth penetrated plane")
    print("R7_NATIVE_RECEIPT_BEGIN")
    print(json.dumps({"lane":"hidden_mechanics","scope":"original native Blender cloth versus hidden collider, NOT wearable skin/pressure fit",
      "blender":bpy.app.version_string,"n":n,"cases":cases,
      "visible_hidden_final_height_difference_m":delta,
      "hidden_support_mechanically_active":True,"source_original":True},
      sort_keys=True,allow_nan=False))
    print("R7_NATIVE_RECEIPT_END")
if __name__=="__main__":main()
