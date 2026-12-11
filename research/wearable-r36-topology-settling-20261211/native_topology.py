#!/usr/bin/env python3
"""R36-A/B: pinned original Blender 5.2.5 triangle vs quad native cloth contrast.
The material index, vertex coordinates, pins, gravity, and times are matched.
"""
import json,math,statistics,sys
from pathlib import Path
if '--' not in sys.argv or len(sys.argv[sys.argv.index('--')+1:])!=2:raise ValueError('require -- pinned-research-root tri|quad')
root=Path(sys.argv[sys.argv.index('--')+1]);topology=sys.argv[sys.argv.index('--')+2]
if topology not in ('tri','quad'):raise ValueError('topology')
sys.path.insert(0,str(root/'wearable-r21-matched-mass-20261210'))
sys.path.insert(0,str(root/'native-blender-sew-plane-20261209'))
import matched as m
import coupon as c
G=(7,9,'alternating','uniform')
PARAM={'tension_stiffness':1.275,'compression_stiffness':1.275,'shear_stiffness':.425,'bending_stiffness':.0255}

def need(ok,msg):
    if not ok:raise ValueError(msg)

def fixture():
    v,tris,pins=m.fixture(*G);nx,nz=G[:2]
    quad=[]
    for j in range(nz-1):
        for i in range(nx-1):
            a=j*nx+i;b=a+1;e=a+nx;d=e+1
            quad.append((a,b,d,e))
    need(len(v)==63 and len(tris)==96 and len(quad)==48 and len(pins)==7,'mesh census')
    # Pure topology change; retain exact 3D vertex positions and material IDs.
    return v,tris if topology=='tri' else quad,pins

def do_measure(pts,rest):
    nx,nz=G[:2]
    skews=[]
    for j in range(nz-1):
        for i in range(nx-1):
            at=j*nx+i
            h=tuple(pts[at+1][a]-pts[at][a] for a in range(3))
            v=tuple(pts[at+nx][a]-pts[at][a] for a in range(3))
            dot=sum(x*y for x,y in zip(h,v))
            lengths=math.sqrt(sum(x*x for x in h)*sum(x*x for x in v))
            need(lengths>1e-14,'collapsed live edge')
            skews.append(dot/lengths)
    lower=statistics.mean(pts[i][0]-rest[i][0] for i in range(nx))
    bottom_z=statistics.mean(pts[i][2]-rest[i][2] for i in range(nx))
    return [lower,statistics.mean(skews),bottom_z]

def one(kind,load):
    verts,faces,pins=fixture();s=c.fresh((load,0.,-4.),90)
    o=c.mesh_object('R36_'+topology,verts,faces)
    vg=o.vertex_groups.new(name='TopPins');vg.add(pins,1.,'REPLACE')
    mod=c.cloth(o,10,False,0.,False,90);p=mod.settings
    p.vertex_group_mass=vg.name;p.mass=1/9;p.air_damping=5.
    requested=PARAM.copy()
    if kind!='baseline':requested[kind]*=2
    actual={}
    for k,target in sorted(requested.items()):
        setattr(p,k,target)
        actual[k]=float(getattr(p,k))
        need(abs(actual[k]-target)<1e-5,'source property readback')
    need(p.vertex_group_mass==vg.name and abs(float(p.mass)-1/9)<1e-6,'pin/material')
    tail=[];mp=0.;peak=0.
    for frame in range(1,91):
        s.frame_set(frame);c.bpy.context.view_layer.update();x=c.eval_points(o)
        q=do_measure(x,verts)
        need(all(math.isfinite(z) for z in q),'nonfinite observation')
        mp=max(mp,max(math.dist(x[i],verts[i]) for i in pins))
        peak=max(peak,max(math.dist(a,b) for a,b in zip(x,verts)))
        if frame==1:need(max(map(abs,q))<1e-5,'frame-one identity')
        if frame>=76:tail.append(q)
    need(mp<1e-5,'pin drift')
    mean=[statistics.mean(r[k] for r in tail) for k in range(3)]
    span=[max(r[k] for r in tail)-min(r[k] for r in tail) for k in range(3)]
    return dict(parameter=kind,load=load,mesh_faces=len(faces),face_vertices=len(faces[0]),
                settings=actual,mean=mean,span=span,pin_drift=mp,peak_displacement=peak,
                settled=max(span[0],span[2])<.0002)

def main():
    need(c.bpy.app.version[:2]==(5,2),'unexpected Blender family')
    pre=m.preflight()
    rows=[]
    for kind in ('baseline','shear_stiffness','tension_stiffness'):
        a=one(kind,0.);b=one(kind,4.)
        delta=[v-u for u,v in zip(a['mean'],b['mean'])]
        row=dict(parameter=kind,zero=a,loaded=b,delta=delta)
        rows.append(row)
        print('R36_TOPOLOGY_CASE '+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    base=rows[0]['delta']
    sensitivity=[dict(parameter=x['parameter'],change=[a-b for a,b in zip(x['delta'],base)],
                       max_abs_change=max(abs(a-b) for a,b in zip(x['delta'],base)),
                       settled=x['zero']['settled'] and x['loaded']['settled']) for x in rows[1:]]
    need(len(rows)==3 and len(sensitivity)==2,'case census')
    print('R36_TOPOLOGY_RESULT '+json.dumps(dict(lane=topology,build=c.bpy.app.version_string,
         simulations=6,frames=540,vertices=63,faces=96 if topology=='tri' else 48,
         preflight=pre,matched_original_fixture=list(G),
         source_only_spring_hypothesis='5.2.x dedicated shear springs for n-gon >3; exact 5.2.5 runtime outcome measured here',
         gauge_names=['bottom_dx','mean_material_skew_cos','bottom_dz'],sensitivity=sensitivity,
         scope='same original synthetic membrane face topology A/B; no real fabric calibration'),sort_keys=True,allow_nan=False),flush=True)
if __name__=='__main__':main()
