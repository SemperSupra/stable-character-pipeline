"""R21 original native axial coupon: separate mass setting, layout and spacing.
No physical mass/modulus calibration; exact R18 source remains immutable.
"""
import itertools, json, math, statistics, sys
from pathlib import Path

L,W,K=.24,.12,.085
GRIDS=((7,9),(9,7))
LAYOUTS=('alternating','single','mirror')
MASSES=(1/9,1/7)

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def fixture(nx,nz,layout,spacing):
    v=[(-W/2+W*i/(nx-1)+(W/(nx-1)/4 if spacing=='x' and i%2 else 0),0.,
        .06+L*j/(nz-1)+(L/(nz-1)/4 if spacing=='z' and j%2 else 0))
       for j in range(nz) for i in range(nx)]
    f=[]
    for j in range(nz-1):
        for i in range(nx-1):
            a=j*nx+i; b=a+1; e=a+nx; d=e+1
            reverse=layout=='mirror' or (layout=='alternating' and (i+j)%2)
            f.extend(((a,b,e),(b,d,e)) if reverse else ((a,b,d),(a,d,e)))
    return v,f,list(range((nz-1)*nx,nx*nz))

def gauges(v,f,nx,nz):
    tris=[]; edges=set()
    for a,b,c in f:
        dx1=v[b][0]-v[a][0]; dz1=v[b][2]-v[a][2]
        dx2=v[c][0]-v[a][0]; dz2=v[c][2]-v[a][2]
        det=dx1*dz2-dx2*dz1
        need(det>0,'winding/degenerate')
        tris.append((a,b,c,det/2,-dx2/det,dx1/det))
        edges.update(tuple(sorted(e)) for e in ((a,b),(b,c),(c,a)))
    vertical=[(a,b,math.dist(v[a],v[b])) for a,b in sorted(edges) if abs(v[a][0]-v[b][0])<1e-12]
    need(len(vertical)==nx*(nz-1),'vertical census')
    total=math.fsum(t[3] for t in tris)
    need(abs(total-W*L)<1e-12,'footprint')
    def measure(x):
        need(len(x)==len(v) and all(math.isfinite(z) for p in x for z in p),'native census/finite')
        vals=[]
        for a,b,c,area,u,w in tris:
            dz=math.sqrt(sum((u*(x[b][k]-x[a][k])+w*(x[c][k]-x[a][k]))**2 for k in range(3)))
            vals.append((area,dz-1))
        area_strain=math.fsum(a*s for a,s in vals)/total
        count_strain=statistics.mean(s for a,s in vals)
        edge_strain=math.fsum(math.dist(x[a],x[b])-r for a,b,r in vertical)/math.fsum(r for a,b,r in vertical)
        projected=(statistics.mean(q[2] for q in v[:nx])-statistics.mean(q[2] for q in x[:nx]))/L
        return area_strain,count_strain,edge_strain,projected
    areas=[t[3] for t in tris]
    return measure,dict(faces=len(f),vertices=len(v),area=total,area_cv=statistics.pstdev(areas)/statistics.mean(areas))

def cells(mode):
    if mode in ('low','high'):
        return [(nx,nz,layout,'uniform',MASSES[mode=='high']) for (nx,nz),layout in itertools.product(GRIDS,LAYOUTS)]
    if mode=='spacing':
        return [(nx,nz,'alternating',spacing,MASSES[0]) for (nx,nz),spacing in itertools.product(GRIDS,('uniform','x','z'))]
    raise RuntimeError('invalid mode')

def preflight():
    configs=set((nx,nz,l,s) for mode in ('low','high','spacing') for nx,nz,l,s,m in cells(mode))
    maxerr=0.; negatives=[]
    for nx,nz,l,s in sorted(configs):
        v,f,pins=fixture(nx,nz,l,s); measure,geo=gauges(v,f,nx,nz)
        top=max(q[2] for q in v)
        for ex in (0.,.01,-.02):
            moved=[(x,0.,top+(z-top)*(1+ex)) for x,y,z in v]
            err=max(abs(t-ex) for t in measure(moved));maxerr=max(maxerr,err);need(err<1e-12,'affine gauge')
        angle=.4
        rot=[(x,-math.sin(angle)*z,math.cos(angle)*z) for x,y,z in v]
        need(max(abs(t) for t in measure(rot)[:3])<1e-12,'rotation invariant')
        if s=='z':
            # Select first interior row: an uneven cell width makes uniform element averaging wrong.
            cut=v[nx][2]; bottom=v[0][2]; top=v[-1][2]
            moved=[(x,0.,z+.1*min(z-bottom,cut-bottom)) for x,y,z in v]
            a,b,e,p=measure(moved);truth=.1*(cut-bottom)/(top-bottom)
            need(abs(a-truth)<1e-12 and abs(e-truth)<1e-12 and abs(b-truth)>1e-4,'uneven weighting negative')
            negatives.append(abs(b-truth))
    return dict(unique_geometry=len(configs),affine_checks=len(configs)*3,max_affine_error=maxerr,uneven_negative_max=max(negatives))

def run(c,nx,nz,l,s,m,load):
    v,f,pins=fixture(nx,nz,l,s); measure,geo=gauges(v,f,nx,nz)
    scene=c.fresh((0.,0.,-load),90);o=c.mesh_object('R21Coupon',v,f)
    vg=o.vertex_groups.new(name='TopPins');vg.add(pins,1.,'REPLACE')
    mod=c.cloth(o,10,False,0.,False,90);p=mod.settings;p.vertex_group_mass=vg.name;p.mass=m;p.air_damping=5.
    for prop,val in (('tension_stiffness',15*K),('compression_stiffness',15*K),('shear_stiffness',5*K),('bending_stiffness',.3*K)):
        setattr(p,prop,val);need(abs(getattr(p,prop)-val)<1e-5,'stiffness readback')
    need(abs(p.mass-m)<1e-6 and p.vertex_group_mass==vg.name,'mass/pin readback')
    tail=[];mp=0.;md=0.
    for frame in range(1,91):
        scene.frame_set(frame);c.bpy.context.view_layer.update();x=c.eval_points(o);r=measure(x)
        mp=max(mp,max(math.dist(x[i],v[i]) for i in pins));md=max(md,max(math.dist(q,t) for q,t in zip(x,v)))
        if frame==1: need(max(abs(t) for t in r)<1e-6,'initial')
        if frame>=76: tail.append(r)
    need(mp<=1e-5,'pin drift')
    if load==0: need(md<=1e-5,'zero-load rest')
    means=[statistics.mean(t[k] for t in tail) for k in range(4)]
    spans=[max(t[k] for t in tail)-min(t[k] for t in tail) for k in range(4)]
    return dict(nx=nx,nz=nz,layout=l,spacing=s,mass=float(p.mass),load=load,geometry=geo,mean=means,span=spans,settled=max(spans)*L<=.0002,pin_drift=mp,max_displacement=md)

def main(mode):
    print('R21_PREFLIGHT '+json.dumps(preflight(),allow_nan=False))
    if mode=='preflight':return
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-blender-sew-plane-20261209'))
    import coupon as c
    pairs=[]
    for nx,nz,l,s,m in cells(mode):
        zero=run(c,nx,nz,l,s,m,0.);loaded=run(c,nx,nz,l,s,m,4.)
        comp=[(a-b)/4 for a,b in zip(loaded['mean'],zero['mean'])]
        pairs.append(dict(zero=zero,loaded=loaded,compliance=comp,settled=zero['settled'] and loaded['settled'],area_target_error=abs(comp[0]/.00022-1)))
    need(len(pairs)==6 and len({(r['loaded']['nx'],r['loaded']['nz'],r['loaded']['layout'],r['loaded']['spacing']) for r in pairs})==6,'census')
    print('R21_RESULT '+json.dumps(dict(mode=mode,blender=c.bpy.app.version_string,gauges=['area','count','edge','projected'],pairs=pairs),allow_nan=False))

if __name__=='__main__':main(sys.argv[-1])
