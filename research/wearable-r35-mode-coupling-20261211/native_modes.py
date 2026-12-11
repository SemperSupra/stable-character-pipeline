#!/usr/bin/env python3
"""R35 native synthetic independent shear/bending excitation vs axial-only null modes.

Uses pinned original Blender 5.2.5 / R21 mesh and R23 acquisition. Reports
sensitivity and any unidentifiability; never infers a physical Young modulus.
"""
import json, math, statistics, sys
from pathlib import Path
need_args=sys.argv.index('--') if '--' in sys.argv else -1
if need_args<0 or len(sys.argv[need_args+1:])!=2:raise ValueError('require -- <pinned-research-root> shear|bend')
root=Path(sys.argv[need_args+1]);mode=sys.argv[need_args+2]
if mode not in ('shear','bend'):raise ValueError('unsupported native mode')
sys.path.insert(0,str(root/'wearable-r21-matched-mass-20261210'))
sys.path.insert(0,str(root/'native-blender-sew-plane-20261209'))
import matched as m
import coupon as c

G=(7,9,'alternating','uniform')
BASE={'tension_stiffness':1.275,'compression_stiffness':1.275,'shear_stiffness':.425,'bending_stiffness':.0255}
KINDS=('baseline','tension_stiffness','compression_stiffness','shear_stiffness','bending_stiffness')

def need(ok,why):
    if not ok: raise ValueError(why)

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))

def measure(pts,rest,nx,nz):
    # True 3D deformed angle between each original horizontal and vertical
    # material edge, normalized by each evaluated deformed edge length.
    skew=[]
    for j in range(nz-1):
        for i in range(nx-1):
            at=j*nx+i; h=sub(pts[at+1],pts[at]);v=sub(pts[at+nx],pts[at])
            d=norm(h)*norm(v)
            need(d>1e-15,'collapsed material edge')
            skew.append(dot(h,v)/d)
    means=[]
    for j in (0,nz//2,nz-1):
        means.append([statistics.mean(pts[j*nx+i][axis] for i in range(nx)) for axis in range(3)])
    upper=sub(means[1],means[0]);lower=sub(means[2],means[1]);
    angle=math.atan2(upper[2]*lower[1]-upper[1]*lower[2],upper[2]*lower[2]+upper[1]*lower[1])
    return [means[-1][0]-means[0][0],means[-1][1]-means[0][1],statistics.mean(skew),angle,
            statistics.mean(pts[i][2]-rest[i][2] for i in range(nx)),
            statistics.mean(pts[i][0]-rest[i][0] for i in range(nx)),
            statistics.mean(pts[i][1]-rest[i][1] for i in range(nx))]

def simulate(kind,load):
    v,f,pins=m.fixture(*G);nx,nz=G[:2]
    need(len(v)==63 and len(f)==96 and len(pins)==7,'mesh geometry source census')
    gravity=(load,0.,-4.) if mode=='shear' else (0.,load,-4.)
    scene=c.fresh(gravity,90)
    obj=c.mesh_object('R35OriginalSynthetic_'+mode,v,f)
    vg=obj.vertex_groups.new(name='TopPins')
    vg.add(pins,1.,'REPLACE')
    cloth=c.cloth(obj,10,False,0.,False,90)
    p=cloth.settings;p.vertex_group_mass=vg.name;p.mass=1/9;p.air_damping=5.
    requested=BASE.copy()
    if kind!='baseline':requested[kind]*=2
    actual={}
    for k,target in sorted(requested.items()):
        setattr(p,k,target);actual[k]=float(getattr(p,k))
        need(abs(actual[k]-target)<1e-5,'native setting readback '+k)
    need(p.vertex_group_mass==vg.name and abs(float(p.mass)-1/9)<1e-6,'pins/mass readback')
    need(sum(abs(actual[k]-BASE[k])>1e-5 for k in BASE)==(kind!='baseline'),'isolated parameter mutation')
    tail=[];mp=0.;peak=0.;first=None
    for frame in range(1,91):
        scene.frame_set(frame);c.bpy.context.view_layer.update()
        x=c.eval_points(obj)
        q=measure(x,v,nx,nz)
        need(len(q)==7 and all(math.isfinite(z) for z in q),'nonfinite observation')
        mp=max(mp,max(math.dist(x[i],v[i]) for i in pins))
        peak=max(peak,max(math.dist(a,b) for a,b in zip(x,v)))
        if frame==1:first=q
        if frame>=76:tail.append(q)
    need(mp<1e-5 and max(abs(x) for x in first)<1e-5,'pin/frame-one guard')
    means=[statistics.mean(r[k] for r in tail) for k in range(7)]
    spans=[max(r[k] for r in tail)-min(r[k] for r in tail) for k in range(7)]
    settled=max(spans[:2]+[spans[4],spans[5],spans[6]])<.0002
    return dict(load=load,kind=kind,gravity=gravity,settings=actual,mean=means,spans=spans,
                max_pin_drift=mp,peak_displacement=peak,settled=settled)

def main():
    need(c.bpy.app.version[:2]==(5,2),'unapproved Blender family')
    pre=m.preflight()
    rows=[]
    for kind in KINDS:
        zero=simulate(kind,0.);perturb=simulate(kind,4.)
        delta=[a-b for a,b in zip(perturb['mean'],zero['mean'])]
        row=dict(parameter=kind,zero=zero,loaded=perturb,difference_in_differences=delta)
        rows.append(row)
        print('R35_NATIVE_MODE_CASE '+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    anchor=rows[0]['difference_in_differences']
    sensitivity=[]
    for row in rows[1:]:
        change=[x-y for x,y in zip(row['difference_in_differences'],anchor)]
        need(all(math.isfinite(x) for x in change),'nonfinite response sensitivity')
        sensitivity.append(dict(parameter=row['parameter'],change=change,max_abs_change=max(map(abs,change)),
                                observed_above_1e_8=max(map(abs,change))>1e-8,
                                settled=row['zero']['settled'] and row['loaded']['settled']))
    need(len(rows)==5 and len(sensitivity)==4,'parameter census')
    print('R35_NATIVE_MODE_RESULT '+json.dumps(dict(lane=mode,build=c.bpy.app.version_string,simulations=10,
      frames=900,preflight=pre,source_fixture=list(G),gravity_base=[0.,0.,-4.],
      mode_load='in_plane_x' if mode=='shear' else 'out_of_plane_y',
      gauges=['bottom_minus_top_dx','bottom_minus_top_dy','mean_material_skew_cos','sagittal_bend_angle_rad','bottom_dz','bottom_dx','bottom_dy'],
      sensitivity=sensitivity,baseline_delta=anchor,
      scope='native Blender synthetic membrane; no calibrated modulus or authentic character contact'),sort_keys=True,allow_nan=False),flush=True)
if __name__=='__main__':main()
