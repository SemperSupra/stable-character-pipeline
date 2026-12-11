"""R34-D: native 5.2.5 parameter readback + isolated sensitivity; no material adoption."""
import json, math, statistics, sys
from pathlib import Path
root=Path(sys.argv[sys.argv.index('--')+1])
sys.path.insert(0,str(root/'wearable-r21-matched-mass-20261210'))
sys.path.insert(0,str(root/'native-blender-sew-plane-20261209'))
import matched as m
import coupon as c

G=(7,9,'alternating','uniform')
SETTINGS={'tension_stiffness':1.275,'compression_stiffness':1.275,'shear_stiffness':.425,'bending_stiffness':.0255}

def need(ok,why):
    if not ok: raise RuntimeError(why)

def simulate(kind,load):
    v,f,pins=m.fixture(*G);measure,geo=m.gauges(v,f,*G[:2])
    scene=c.fresh((0.,0.,-load),90);o=c.mesh_object('R34OriginalSyntheticCoupon',v,f)
    vg=o.vertex_groups.new(name='TopPins');vg.add(pins,1.,'REPLACE')
    mod=c.cloth(o,10,False,0.,False,90);p=mod.settings
    p.vertex_group_mass=vg.name;p.mass=1/9;p.air_damping=5.
    specified=SETTINGS.copy()
    if kind!='baseline':specified[kind]*=2
    actual={}
    for key,val in sorted(specified.items()):
        setattr(p,key,val);actual[key]=float(getattr(p,key))
        need(abs(actual[key]-val)<1e-5,'native parameter readback: '+key)
    need(p.vertex_group_mass==vg.name and abs(p.mass-1/9)<1e-6,'pin/mass readback')
    need(sum(abs(actual[k]-SETTINGS[k])>1e-5 for k in SETTINGS)==(kind!='baseline'),'single-parameter change')
    tail=[];mp=0.;motion=0.
    for frame in range(1,91):
        scene.frame_set(frame);c.bpy.context.view_layer.update();evaluated=c.eval_points(o)
        q=measure(evaluated)
        need(all(math.isfinite(x) for x in q),'nonfinite native gauge')
        mp=max(mp,max(math.dist(evaluated[i],v[i]) for i in pins))
        motion=max(motion,max(math.dist(x,y) for x,y in zip(evaluated,v)))
        if frame==1:need(max(abs(x) for x in q)<1e-6,'frame-one identity')
        if frame>=76:tail.append(q)
    need(mp<1e-5,'pin drift')
    if load==0:need(motion<1e-5,'zero-load change')
    mean=[statistics.mean(r[k] for r in tail) for k in range(4)]
    span=[max(r[k] for r in tail)-min(r[k] for r in tail) for k in range(4)]
    return dict(kind=kind,load=load,settings=actual,mean=mean,span=span,settled=max(span)*.24<=.0002,pin_drift=mp,max_motion=motion)

def main():
    need(c.bpy.app.version[:2]==(5,2),'unexpected Blender family')
    before=m.preflight()
    rows=[]
    for kind in ('baseline','tension_stiffness','compression_stiffness','shear_stiffness','bending_stiffness'):
        z=simulate(kind,0.);loaded=simulate(kind,4.)
        value=[a-b for a,b in zip(loaded['mean'],z['mean'])]
        row=dict(parameter=kind,zero=z,loaded=loaded,delta=value)
        rows.append(row)
        print('R34_PARAMETER_CASE '+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    anchor=rows[0]['delta'];sensitivity=[]
    for row in rows[1:]:
        delta=[a-b for a,b in zip(row['delta'],anchor)]
        diff=max(abs(v) for v in delta)
        # Record rather than assume independent material identifiability.
        sensitivity.append(dict(parameter=row['parameter'],max_delta=diff,identified=diff>1e-6,settled=row['zero']['settled'] and row['loaded']['settled']))
    need(len(rows)==5 and len(sensitivity)==4,'case census')
    print('R34_NATIVE_RESULT '+json.dumps(dict(lane='native_settings',build=c.bpy.app.version_string,simulations=10,frames=900,preflight=before,sensitivity=sensitivity,baseline_delta=anchor,claim='isolated UI-setting response, not physical modulus or full wearability'),sort_keys=True,allow_nan=False),flush=True)
if __name__=='__main__':main()
