"""Native Blender original synthetic closed-volume and layer geometry coupon.
Authored keyframes, not cloth simulation, real material identification, or human anatomy.
"""
import bpy
import hashlib, json, math, sys
from pathlib import Path

AXES=(.20,.18,.16,.12,.10,.20,.16,.16)
BODY_VOLUME=8*.20*.20*.25
CORE_VOLUME=8*.08*.08*.20
SUPPORT_GAP=.003
OUTER_GAP=.004
THICK=.002


def need(ok,msg):
    if not ok: raise ValueError(msg)


def near(a,b,tol=2e-6):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol


def cube(name,role,color):
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj=bpy.context.object; obj.name=name
    mat=bpy.data.materials.new(name+"-original");mat.diffuse_color=color
    obj.data.materials.append(mat)
    obj["role"]=role
    return obj,mat


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.fps=24;s.frame_start=1;s.frame_end=8
    body,_=cube("body","original-synthetic-body",(.6,.4,.3,1))
    core,_=cube("core","fixed-core",(.4,.4,.4,1))
    support,mat=cube("support","hidden-mechanical-restraint",(.2,.6,.8,1))
    outer,_=cube("outer","rigid-outer-layer",(.7,.5,.1,1))
    support.modifiers.new("public-coupon-collider","COLLISION")
    support["declared_mass_kg"]=.3
    for frame,a in enumerate(AXES,1):
        s.frame_set(frame)
        b=.20*.20/a*(1.1 if frame==8 else 1.)
        body.scale=(a,b,.25)
        core.scale=(.08,.08,.20)
        support.scale=(THICK/2,.7*b,.18)
        gap=-.002 if frame==7 else SUPPORT_GAP
        support.location=(a+gap+THICK/2,0,0)
        outer.scale=(.003,.6*b,.16)
        outer.location=(a+gap+THICK+OUTER_GAP+.003,0,0)
        support.hide_render=bool(frame%2)
        mat.diffuse_color=(.2,.6,.8,0. if support.hide_render else 1.)
        for obj in (body,core,support,outer):
            obj.keyframe_insert(data_path="scale",frame=frame)
            obj.keyframe_insert(data_path="location",frame=frame)
        support.keyframe_insert(data_path="hide_render",frame=frame)
        mat.keyframe_insert(data_path="diffuse_color",frame=frame)


def measured(name):
    obj=bpy.data.objects[name]
    dg=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dg)
    mesh=ev.to_mesh()
    try:
        vs=[ev.matrix_world@v.co for v in mesh.vertices]
        mesh.calc_loop_triangles()
        tetra=[vs[i].dot(vs[j].cross(vs[k]))/6 for i,j,k in (tuple(t.vertices) for t in mesh.loop_triangles)]
        signed=math.fsum(tetra)
        lo=[min(v[i] for v in vs) for i in range(3)]
        hi=[max(v[i] for v in vs) for i in range(3)]
        box=math.prod(y-x for x,y in zip(lo,hi))
        # Verify closed topology through edge incidence, not volume alone.
        edges={}
        for p in mesh.polygons:
            ids=list(p.vertices)
            for x,y in zip(ids,ids[1:]+ids[:1]):
                e=tuple(sorted((x,y)));edges[e]=edges.get(e,0)+1
        need(all(c==2 for c in edges.values()) and len(vs)==8,"not closed cube")
        need(signed>0 and near(signed,box),"signed/box volume discrepancy")
        topo=hashlib.sha256(json.dumps([list(p.vertices) for p in mesh.polygons],separators=(",",":")).encode()).hexdigest()
        return dict(volume=signed,lo=lo,hi=hi,topology=topo,materials=[m.name for m in mesh.materials])
    finally:ev.to_mesh_clear()


def collect():
    s=bpy.context.scene;need(s.render.fps==24,"clock")
    results=[];topo={}
    for frame,a in enumerate(AXES,1):
        s.frame_set(frame);bpy.context.view_layer.update()
        v={name:measured(name) for name in ("body","core","support","outer")}
        for name,r in v.items():
            need(r["topology"]==topo.setdefault(name,r["topology"]),"topology drift")
            need(r["materials"]==[name+"-original"],"material custody")
        body,core,sup,outer=(v[n] for n in ("body","core","support","outer"))
        gap=sup["lo"][0]-body["hi"][0]
        layergap=outer["lo"][0]-sup["hi"][0]
        obj=bpy.data.objects["support"]
        alpha=obj.data.materials[0].diffuse_color[3]
        need(obj.hide_render==bool(frame%2) and near(alpha,0. if obj.hide_render else 1.),"visibility")
        need(any(m.type=="COLLISION" for m in obj.modifiers) and obj["declared_mass_kg"]==.3,"support custody")
        need(near(core["volume"],CORE_VOLUME) and all(body["lo"][i]<core["lo"][i]<core["hi"][i]<body["hi"][i] for i in range(3)),"core")
        volume_ok=near(body["volume"],BODY_VOLUME)
        gap_ok=near(gap,SUPPORT_GAP)
        need(near(layergap,OUTER_GAP),"outer gap")
        expected=(frame!=8,frame!=7)
        need((volume_ok,gap_ok)==expected,"volume/clearance oracle or negative failed")
        results.append(dict(frame=frame,volume=round(body["volume"],9),core=round(core["volume"],9),
            support_volume=round(sup["volume"],9),gap=round(gap,9),outer_gap=round(layergap,9),
            hidden=obj.hide_render,alpha=round(alpha,6),volume_ok=volume_ok,gap_ok=gap_ok))
    return dict(build=bpy.app.version_string,topologies=topo,frames=results,positive_frames=6,negative_frames=2)


args=sys.argv[sys.argv.index("--")+1:]
mode,out=args[0],Path(args[1])
if mode=="capture":
    build()
    result=collect()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"coupon.blend"))
elif mode=="reopen":
    result=collect()
else: raise ValueError("mode")
data=json.dumps(result,sort_keys=True,separators=(",",":"))
(out/(mode+".json")).write_text(data,encoding="utf-8")
print("R30_NATIVE "+data,flush=True)
