"""R18: pinned native coupon response and curved trajectory falsifiers.
Source-safe original geometry. A and B execute independently.
"""
import itertools, json, math, statistics, sys
from pathlib import Path

K=.085
L,W=.24,.12
GRIDS=((7,9),(9,7))
LAYOUTS=('alternating','single','mirror')

def fixture(nx,nz,layout):
    v=[(-W/2+W*i/(nx-1),0.,.06+L*j/(nz-1)) for j in range(nz) for i in range(nx)]
    f=[]
    for j in range(nz-1):
        for i in range(nx-1):
            a=j*nx+i; b=a+1; e=a+nx; d=e+1
            reverse=layout=='mirror' or (layout=='alternating' and (i+j)%2)
            f.extend(((a,b,e),(b,d,e)) if reverse else ((a,b,d),(a,d,e)))
    return v,f,list(range((nz-1)*nx,nx*nz))

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def geom(v,f):
    areas=[abs((v[b][0]-v[a][0])*(v[c][2]-v[a][2])-(v[b][2]-v[a][2])*(v[c][0]-v[a][0]))/2 for a,b,c in f]
    require(min(areas)>0 and abs(sum(areas)-W*L)<1e-12,'footprint')
    return dict(mean_area=statistics.mean(areas),min_area=min(areas),max_area=max(areas),faces=len(f))

def gap(x,r):
    return abs(x)-r

def interpolation_bound(amplitude,h):
    # x(t)=x0-amplitude*4*t*(1-t), max |x''|=8*amplitude.
    return amplitude*h*h

def interval_class(x0,x1,r,err):
    lo=0. if x0*x1<=0 else min(abs(x0),abs(x1))
    hi=min(abs(x0),abs(x1))
    return 'CLEAR' if lo-r>err else 'PENETRATION' if hi-r< -err else 'UNKNOWN'

def preflight():
    for nx,nz,layout in itertools.product((7,9),(7,9),LAYOUTS):
        v,f,pins=fixture(nx,nz,layout);g=geom(v,f)
        require(len(pins)==nx and g['faces']==2*(nx-1)*(nz-1),'census')
    n=0
    for a,h in itertools.product((0.,.04,.12,.20),(1.,.5,.25,.125)):
        for j in range(round(1/h)):
            l=j*h;r=l+h; q=lambda t:.20-4*a*t*(1-t)
            e=interpolation_bound(a,h)
            for k in range(17):
                s=k/16;t=l+s*h
                require(abs(q(t)-((1-s)*q(l)+s*q(r)))<=e+1e-14,'envelope')
                n+=1
    require(interval_class(.2,.2,.1,0)=='CLEAR' and interval_class(.2,.2,.1,.2)=='UNKNOWN','endpoint alias control')
    return {'geometry_cells':12,'envelope_samples':n}

def coupon(mode):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-blender-sew-plane-20261209'))
    import coupon as c
    rows=[]
    # Equal nominal area at swapped grid spacing; mirror layout is a fresh holdout.
    # Freeze reference K; double bending independently. Same mass law as R16 inverse_axial.
    for (nx,nz),layout,bmult in itertools.product(GRIDS,LAYOUTS,(1.,2.)):
        v,f,pins=fixture(nx,nz,layout);g=geom(v,f)
        a=(0.,0.,-4.) if mode=='axial' else (0.,.1,0.)
        s=c.fresh(a,90);o=c.mesh_object('R18Coupon',v,f)
        edges=c.structural_edges(f);rest=[math.dist(v[i],v[j]) for i,j in edges]
        vg=o.vertex_groups.new(name='TopPins');vg.add(pins,1.,'REPLACE')
        mod=c.cloth(o,10,False,0.,False,90);p=mod.settings
        p.vertex_group_mass=vg.name;p.mass=.2*5/nz;p.air_damping=5.
        for prop,val in (('tension_stiffness',15*K),('compression_stiffness',15*K),('shear_stiffness',5*K),('bending_stiffness',.3*K*bmult)):
            setattr(p,prop,val);require(abs(getattr(p,prop)-val)<1e-5,'property readback')
        require(abs(p.mass-.2*5/nz)<1e-6,'mass readback')
        tail=[];mp=0.;peak=0.
        axial=[(i,j,rr) for (i,j),rr in zip(edges,rest) if abs(v[i][0]-v[j][0])<1e-12]
        require(bool(axial),'axial edges')
        for frame in range(1,91):
            s.frame_set(frame);c.bpy.context.view_layer.update();x=c.eval_points(o)
            require(len(x)==len(v) and all(math.isfinite(z) for q in x for z in q),'evaluated points')
            mp=max(mp,max(math.dist(x[i],v[i]) for i in pins))
            peak=max(peak,max(abs(math.dist(x[i],x[j])/rr-1) for (i,j),rr in zip(edges,rest)))
            ar=math.fsum(math.dist(x[i],x[j])-rr for i,j,rr in axial)/math.fsum(rr for i,j,rr in axial)
            pr=(statistics.mean(q[2] for q in v[:nx])-statistics.mean(q[2] for q in x[:nx]))/L
            lateral=statistics.mean(q[1] for q in x[:nx])
            if frame==1: require(max(abs(ar),abs(pr),abs(lateral))<1e-6,'initial')
            if frame>=76: tail.append((ar,pr,lateral))
        require(mp<=1e-5,'pin drift')
        mean=[statistics.mean(t[k] for t in tail) for k in range(3)]
        span=[max(t[k] for t in tail)-min(t[k] for t in tail) for k in range(3)]
        rows.append(dict(nx=nx,nz=nz,layout=layout,bending_multiplier=bmult,geom=g,mass=float(p.mass),tail_axial_edge_strain=mean[0],tail_projected_strain=mean[1],tail_lateral_m=mean[2],span=span,peak_edge=peak,pin_drift=mp,settled=span[0]*L<=.0002 and span[1]*L<=.0002 and span[2]<=.0002))
    require(len(rows)==12,'matrix census')
    print('R18_COUPON '+json.dumps(dict(mode=mode,blender=c.bpy.app.version_string,rows=rows),allow_nan=False))

def trajectory():
    import bpy
    scene=bpy.context.scene
    rows=[]
    for a in (0.,.04,.10,.12,.20):
        mesh=bpy.data.meshes.new('R18OriginalEdge');mesh.from_pydata([(0.,-.03,0.),(0.,.03,0.)],[(0,1)],[]);mesh.update()
        ob=bpy.data.objects.new('R18OriginalEdge',mesh);scene.collection.objects.link(ob)
        drv=ob.driver_add('location',0).driver;drv.type='SCRIPTED';drv.expression=f'0.2-4*{a}*((frame-1)/2)*(1-(frame-1)/2)'
        errors=[];xs=[]
        for i in range(33):
            f=1+i/16;fi=math.floor(f);scene.frame_set(fi,subframe=f-fi);bpy.context.view_layer.update()
            ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());points=[ev.matrix_world@v.co for v in ev.data.vertices]
            x=float(points[0].x);q=.2-4*a*(i/32)*(1-i/32);errors.append(abs(x-q));xs.append(x)
            require(abs(points[1].x-x)<1e-7 and points[0].y<0<points[1].y and max(abs(p.z) for p in points)<1e-7,'geometry witness')
        require(max(errors)<1e-6,'native analytic path mismatch')
        by_grid=[]
        for step in (32,16,8,4):
            h=step/32;err=interpolation_bound(a,h)+1e-6
            states=[interval_class(xs[j],xs[j+step],.1,err) for j in range(0,32,step)]
            by_grid.append(dict(step=step,error_bound=err,states=states))
            for j,state in zip(range(0,32,step),states):
                true=[gap(x,.1) for x in xs[j:j+step+1]]
                require(state!='CLEAR' or min(true)>0,'sample false clear')
                require(state!='PENETRATION' or min(true)<0,'sample false penetration')
        rows.append(dict(amplitude=a,min_native_gap=min(gap(x,.1) for x in xs),max_native_analytic_error=max(errors),endpoint_only=interval_class(xs[0],xs[-1],.1,0.),bounded=by_grid))
        bpy.data.objects.remove(ob,do_unlink=True);bpy.data.meshes.remove(mesh)
    require(rows[-1]['endpoint_only']=='CLEAR' and rows[-1]['min_native_gap']<0,'endpoint alias negative')
    print('R18_TRAJECTORY '+json.dumps(dict(blender=bpy.app.version_string,rows=rows),allow_nan=False))

if __name__=='__main__':
    mode=sys.argv[-1];print('R18_PREFLIGHT '+json.dumps(preflight()))
    if mode=='preflight': pass
    elif mode in ('axial','lateral'): coupon(mode)
    elif mode=='trajectory': trajectory()
    else: raise RuntimeError('expected preflight, axial, lateral, or trajectory')
