#!/usr/bin/env python3
"""R36-C: frozen R35 original out-of-plane bend holdout through 240 native frames.

No retuning or cherry-picked windows. Source-original, no anatomical calibration.
"""
import json,math,statistics,sys
from pathlib import Path
if '--' not in sys.argv or len(sys.argv[sys.argv.index('--')+1:])!=1:raise ValueError('require -- pinned-research-root')
root=Path(sys.argv[sys.argv.index('--')+1]);sys.path.insert(0,str(root/'wearable-r21-matched-mass-20261210'));sys.path.insert(0,str(root/'native-blender-sew-plane-20261209'))
import matched as m
import coupon as c
G=(7,9,'alternating','uniform')
BASE={'tension_stiffness':1.275,'compression_stiffness':1.275,'shear_stiffness':.425,'bending_stiffness':.0255}
WINDOWS={'early':(76,90),'middle':(166,180),'late':(226,240)}

def need(ok,why):
    if not ok:raise ValueError(why)

def vector(x,y):return tuple(a-b for a,b in zip(x,y))

def gauge(pts,rest):
    nx,nz=G[:2]
    centroids=[]
    for j in (0,nz//2,nz-1):
        centroids.append([statistics.mean(pts[j*nx+i][axis] for i in range(nx)) for axis in range(3)])
    a=vector(centroids[1],centroids[0]);b=vector(centroids[2],centroids[1])
    angle=math.atan2(a[2]*b[1]-a[1]*b[2],a[2]*b[2]+a[1]*b[1])
    bottom_y=statistics.mean(pts[i][1]-rest[i][1] for i in range(nx))
    bottom_z=statistics.mean(pts[i][2]-rest[i][2] for i in range(nx))
    return [bottom_y,angle,bottom_z]

def native(kind,load):
    v,f,pins=m.fixture(*G);s=c.fresh((0.,load,-4.),240)
    o=c.mesh_object('R36FrozenOriginalBend',v,f)
    vg=o.vertex_groups.new(name='TopPins');vg.add(pins,1.,'REPLACE')
    mod=c.cloth(o,10,False,0.,False,240);p=mod.settings
    p.vertex_group_mass=vg.name;p.mass=1/9;p.air_damping=5.
    desired=BASE.copy()
    if kind=='bending_stiffness':desired[kind]*=2
    for k,target in sorted(desired.items()):
        setattr(p,k,target);need(abs(float(getattr(p,k))-target)<1e-5,'native readback')
    series={k:[] for k in WINDOWS};mp=0.;peak=0.
    for frame in range(1,241):
        s.frame_set(frame);c.bpy.context.view_layer.update();pts=c.eval_points(o)
        q=gauge(pts,v)
        need(len(q)==3 and all(math.isfinite(x) for x in q),'nonfinite bending metric')
        mp=max(mp,max(math.dist(pts[i],v[i]) for i in pins))
        peak=max(peak,max(math.dist(a,b) for a,b in zip(pts,v)))
        if frame==1:need(max(map(abs,q))<1e-5,'frame-one identity')
        for name,(lo,hi) in WINDOWS.items():
            if lo<=frame<=hi:series[name].append(q)
    need(mp<1e-5,'pin drift')
    windows={}
    for name,q in series.items():
        need(len(q)==15,'window coverage')
        mu=[statistics.mean(r[k] for r in q) for k in range(3)]
        span=[max(r[k] for r in q)-min(r[k] for r in q) for k in range(3)]
        windows[name]=dict(clock_frames=list(WINDOWS[name]),mean=mu,span=span,settled=max(span[0],span[2])<.0002)
    return dict(parameter=kind,load=load,windows=windows,max_pin_drift=mp,peak_displacement=peak)

def main():
    need(c.bpy.app.version[:2]==(5,2),'unexpected Blender family')
    pre=m.preflight()
    samples=[]
    for kind in ('baseline','bending_stiffness'):
        a=native(kind,0.);b=native(kind,4.)
        samples.append(dict(parameter=kind,zero=a,excited=b))
        print('R36_BEND_CASE '+json.dumps(samples[-1],sort_keys=True,allow_nan=False),flush=True)
    deltas={}
    for name in WINDOWS:
        diffs=[]
        for r in samples:
            zero=r['zero']['windows'][name]['mean'];exc=r['excited']['windows'][name]['mean']
            diffs.append([x-y for x,y in zip(exc,zero)])
        s=[x-y for x,y in zip(diffs[1],diffs[0])]
        deltas[name]=dict(baseline=diffs[0],bending=diffs[1],sensitivity=s,
                          max_abs_change=max(map(abs,s)),
                          settled=all(r['zero']['windows'][name]['settled'] and r['excited']['windows'][name]['settled'] for r in samples))
    need(len(samples)==2 and len(deltas)==3,'result census')
    print('R36_BEND_RESULT '+json.dumps(dict(lane='bend_240',build=c.bpy.app.version_string,
         simulations=4,frames=960,pinned_original_source=list(G),preflight=pre,
         original_gravity=[0.,0.,-4.],excitation=[0.,4.,-4.],windows=WINDOWS,readout=deltas,
         no_recalibration=True,scope='native original bend transient/settling falsifier; not calibrated textile'),sort_keys=True,allow_nan=False),flush=True)
if __name__=='__main__':main()
