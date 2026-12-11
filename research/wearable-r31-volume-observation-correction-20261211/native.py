"""Original Blender fixtures: analytic subframe path and external reduced reciprocal solve.
No actual Blender cloth/tissue force solver or measured physical materials.
"""
import bpy
import hashlib, json, math, sys
from pathlib import Path

def need(ok,msg):
    if not ok: raise ValueError(msg)

def near(a,b,tol=2e-6):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.fps=24
    return s

def cube(name):
    bpy.ops.mesh.primitive_cube_add(size=2)
    o=bpy.context.object
    o.name=name
    return o

def measured(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        vs=[ev.matrix_world@v.co for v in m.vertices]
        m.calc_loop_triangles()
        edges={}
        for p in m.polygons:
            ids=list(p.vertices)
            for a,b in zip(ids,ids[1:]+ids[:1]):
                e=tuple(sorted((a,b))); edges[e]=edges.get(e,0)+1
        need(len(vs)==8 and all(v==2 for v in edges.values()),"not closed")
        lo=[min(v[i] for v in vs) for i in range(3)]
        hi=[max(v[i] for v in vs) for i in range(3)]
        vol=math.fsum(vs[i].dot(vs[j].cross(vs[k]))/6 for i,j,k in (tuple(t.vertices) for t in m.loop_triangles))
        need(vol>0 and near(vol,math.prod(b-a for a,b in zip(lo,hi))),"volume oracle")
        return vol,lo,hi
    finally:
        ev.to_mesh_clear()

def drive(o,prop,index,expr):
    d=o.driver_add(prop,index).driver
    d.type="SCRIPTED"
    d.expression=expr
    need(d.is_simple_expression,"non-simple driver")

def build_volume():
    reset()
    baseline=cube("linear-independent")
    body=cube("coupled-volume")
    core=cube("core")
    support=cube("constant-density-support")
    core.scale=(.08,.08,.20)
    baseline.scale.z=body.scale.z=.25
    a="(0.2-0.025*(frame-1))"
    b="(0.04/"+a+")"
    sx="(0.001*0.2/"+b+")"
    drive(baseline,"scale",0,a)
    drive(baseline,"scale",1,"0.2+0.05*(frame-1)")
    drive(body,"scale",0,a)
    drive(body,"scale",1,b)
    drive(support,"scale",0,sx)
    drive(support,"scale",1,"0.7*"+b)
    support.scale.z=.18
    drive(support,"location",0,a+"+0.003+"+sx)
    support["density_kg_m3"]=1500.
    support["mass_kg"]=8*.001*.14*.18*1500
    support.hide_render=True
    support.modifiers.new("synthetic-collider","COLLISION")

def support_precision(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    try:
        # Keep the actual evaluated mesh and transform; require exact cube domain.
        local=[tuple(float(x) for x in v.co) for v in mesh.vertices]
        need(len(local)==8 and set(local)=={(x,y,z) for x in (-1.,1.) for y in (-1.,1.) for z in (-1.,1.)},"support local topology")
        M=[[float(ev.matrix_world[i][j]) for j in range(4)] for i in range(4)]
        need(all(M[i][j]==0 for i in range(3) for j in range(3) if i!=j) and all(M[i][i]>0 for i in range(3)),"unsupported transform")
        ideal=[tuple(math.fsum([M[i][j]*p[j] for j in range(3)]+[M[i][3]]) for i in range(3)) for p in local]
        world=[tuple(float(x) for x in ev.matrix_world@v.co) for v in mesh.vertices]
        spans=lambda vs:[max(p[i] for p in vs)-min(p[i] for p in vs) for i in range(3)]
        widths=spans(ideal); observed=spans(world)
        determinant=8*math.prod(M[i][i] for i in range(3))
        need(abs(math.prod(widths)-determinant)<1e-13,"determinant/coordinate oracle")
        # Independent stable signed-tetra integral over readback coordinates.
        center=tuple(math.fsum(p[i] for p in world)/len(world) for i in range(3))
        w=[tuple(p[i]-center[i] for i in range(3)) for p in world]
        def triple(a,b,c):
            return math.fsum([a[0]*(b[1]*c[2]-b[2]*c[1]),a[1]*(b[2]*c[0]-b[0]*c[2]),a[2]*(b[0]*c[1]-b[1]*c[0])])
        mesh.calc_loop_triangles()
        world_volume=math.fsum(triple(*(w[i] for i in t.vertices))/6 for t in mesh.loop_triangles)
        need(abs(world_volume-math.prod(observed))<1e-13,"stable world tetra/box")
        # Bound coordinate rounding independently using two binary32 ULPs at
        # the magnitude of the ideal point or operands, then propagate extents.
        eps=[]
        for i in range(3):
            mag=max(abs(M[i][3])+abs(M[i][i]),max(abs(p[i]) for p in ideal))
            eps.append(2*2.**(math.floor(math.log2(mag))-23))
        actual=[max(abs(p[i]-q[i]) for p,q in zip(world,ideal)) for i in range(3)]
        need(all(a<=e for a,e in zip(actual,eps)),"coordinate error guard")
        low=math.prod(max(0.,w-2*e) for w,e in zip(widths,eps))
        high=math.prod(w+2*e for w,e in zip(widths,eps))
        need(low-1e-13<=world_volume<=high+1e-13,"world volume bound")
        return determinant,world_volume,max(determinant-low,high-determinant),max(actual)
    finally:
        ev.to_mesh_clear()

def volume():
    s=bpy.context.scene
    need(s.render.fps==24,"clock")
    b0,body,core,support=[bpy.data.objects[n] for n in ("linear-independent","coupled-volume","core","constant-density-support")]
    target=.08
    support_target=8*.001*.14*.18
    baseline_max=corrected_max=mass_max=gap_max=0.
    legacy_max=world_mass_max=world_bound_max=coordinate_max=0.
    legacy_failures=0; precision_rows=[]
    rows=[]
    for i in range(33):
        t=i/8
        s.frame_set(1+int(t),subframe=t-int(t))
        bpy.context.view_layer.update()
        v0,_,_=measured(b0)
        v,lo,hi=measured(body)
        cv,cl,ch=measured(core)
        sv,sl,sh=measured(support)
        a=.2-.025*t
        want0=8*a*(.2+.05*t)*.25
        need(near(v0,want0) and near(v,target),"volume/analytic")
        need(near(hi[0],a) and near(hi[1],.04/a),"driven coordinates")
        need(near(cv,.01024) and all(lo[j]<cl[j]<ch[j]<hi[j] for j in range(3)),"core")
        det,world_vol,bound,coord=support_precision(support)
        density=support["density_kg_m3"]; declared=support["mass_kg"]
        legacy_mass=sv*density
        old_pass=near(sv,support_target,2e-9) and near(legacy_mass,declared,2e-6)
        legacy_failures+=not old_pass
        legacy_max=max(legacy_max,abs(legacy_mass-declared))
        world_mass_max=max(world_mass_max,abs(world_vol*density-declared))
        world_bound_max=max(world_bound_max,bound*density)
        coordinate_max=max(coordinate_max,coord)
        mass=det*density
        print("R31_PRECISION "+json.dumps(dict(sample=i,legacy_volume=sv,stable_world_volume=world_vol,affine_volume=det,world_bound_m3=bound,declared_mass=declared,legacy_pass=old_pass),sort_keys=True),flush=True)
        need(near(det,support_target,2e-9) and near(mass,declared,2e-6),"affine mass/density")
        need(not near(det*density,declared*2,2e-6),"wrong mass negative")
        precision_rows.append([i,round(sv,14),round(world_vol,14),round(det,14),round(bound,14),old_pass])
        gap=sl[0]-hi[0]
        need(near(gap,.003) and support.hide_render and any(m.type=="COLLISION" for m in support.modifiers),"support")
        baseline_max=max(baseline_max,abs(v0-target)/target)
        corrected_max=max(corrected_max,abs(v-target)/target)
        mass_max=max(mass_max,abs(mass-support["mass_kg"]))
        gap_max=max(gap_max,abs(gap-.003))
        rows.append([i,round(v0,10),round(v,10),round(det,12),round(gap,10)])
    need(near(rows[0][1],target) and near(rows[-1][1],target) and baseline_max>.12,"endpoint-only negative")
    need(legacy_failures>0,"original observation RED not reproduced")
    return dict(lane="volume",samples=len(rows),baseline_max_relative_error=round(baseline_max,9),corrected_max_relative_error=round(corrected_max,9),mass_max_abs_kg=round(mass_max,10),gap_max_abs_m=round(gap_max,10),legacy_failures=legacy_failures,legacy_mass_max_abs_kg=round(legacy_max,10),stable_world_mass_max_abs_kg=round(world_mass_max,10),world_rounding_mass_bound_max_kg=round(world_bound_max,10),coordinate_max_abs_m=round(coordinate_max,12),rows=rows,precision_rows=precision_rows)

def equilibrium(a0,core,rest,kb,kg,beta):
    # External reduced constitutive solve; bisection of derivative of convex energy.
    need(0<core<a0 and rest>0 and kb>0 and kg>0 and beta>=0,"invalid parameters")
    def force(x):
        d=a0-x
        return kg*max(0.,x-rest)-kb*d-beta*d**3
    if rest>=a0:
        return a0
    if force(core)>=0:
        return core
    lo,hi=core,a0
    for _ in range(64):
        mid=(lo+hi)/2
        if force(mid)>0: hi=mid
        else: lo=mid
    a=(lo+hi)/2
    need(abs(force(a))<1e-8,"external solve residual")
    return a

def solve():
    s=reset()
    body=cube("body")
    garment=cube("garment")
    coreobj=cube("fixed-core")
    rows=[]
    i=0
    for kb in (40.,160.):
        for kg in (30.,300.):
            for rest in (.04,.12,.24):
                for beta in (0.,5000.):
                    a0=.2; core=.08
                    a=equilibrium(a0,core,rest,kb,kg,beta)
                    # Independent linear closed form where beta=0.
                    if beta==0:
                        exact=a0 if rest>=a0 else max(core,(kb*a0+kg*rest)/(kb+kg))
                        need(abs(a-exact)<1e-12,"linear oracle")
                    body.scale=(a,.04/a,.25)
                    coreobj.scale=(core,core,.2)
                    garment.scale=(.001,.07,.18)
                    # A slack garment sits at its rest position; a loaded one contacts the body.
                    garment.location=(max(a,rest)+.001,0,0)
                    bpy.context.view_layer.update()
                    v,lo,hi=measured(body)
                    cv,cl,ch=measured(coreobj)
                    gv,gl,gh=measured(garment)
                    ra=hi[0]
                    rg=gl[0]
                    gap=rg-ra
                    fb=kb*(a0-ra)+beta*(a0-ra)**3
                    fg=kg*max(0.,rg-rest)
                    reaction=fg-fb
                    if a==core:
                        need(reaction>=-1e-4,"core reaction")
                    else:
                        need(abs(reaction)<1e-4,"native-coordinate inferred force balance")
                    need(gap>=-2e-6 and near(v,.08) and near(cv,.01024),"geometry")
                    if rest>=a0:
                        need(gap>0 and abs(fb)<1e-4 and abs(fg)<1e-4,"slack")
                    else:
                        need(abs(gap)<2e-6 and fg>0,"loaded contact")
                    # Independent energy difference and local minimum in reduced model.
                    def energy(x):return kb*(a0-x)**2/2+beta*(a0-x)**4/4+kg*max(0.,x-rest)**2/2
                    for dx in (-.0001,.0001):
                        if core<=a+dx<=a0:
                            need(energy(a+dx)>=energy(a)-1e-12,"energy minimum")
                    i+=1
                    rows.append(dict(case=i,kb=kb,kg=kg,rest=rest,beta=beta,axis=round(ra,9),gap=round(gap,9),body_force_inferred=round(fb,7),garment_force_inferred=round(fg,7),core_reaction_inferred=round(max(0.,reaction) if a==core else 0.,7),core_limited=a==core,slack=rest>=a0,volume=round(v,9)))
    return dict(lane="solve",cases=len(rows),slack=sum(r["slack"] for r in rows),core_limited=sum(r["core_limited"] for r in rows),max_free_force_residual_n=max(abs(r["body_force_inferred"]-r["garment_force_inferred"]) for r in rows if not r["core_limited"]),rows=rows)

args=sys.argv[sys.argv.index("--")+1:]
mode,out=args[0],Path(args[1])
if mode=="capture":
    build_volume()
    result=volume()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"volume.blend"))
elif mode=="reopen":
    result=volume()
elif mode=="solve":
    result=solve()
else: raise ValueError("mode")
data=json.dumps(result,sort_keys=True,separators=(",",":"))
(out/(mode+".json")).write_text(data,encoding="utf-8")
print("R31_NATIVE "+data,flush=True)
