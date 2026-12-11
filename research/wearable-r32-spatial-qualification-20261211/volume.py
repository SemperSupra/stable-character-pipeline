"""Native indexed two-tet local volume controls; authored synthetic deformation only."""
import bpy
import json, math, struct, sys
from fractions import Fraction as F
from pathlib import Path

TETS=((0,1,2,3),(0,2,1,4))
H=F(1,1024)
MODES={"uniform":(H,H),"redistributed":(H*F(3,2),H/2),"inverted":(3*H,-H),"collapsed":(2*H,F(0))}
OFFSETS=(0,16,16384)
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def det(a,b,c):return dot(a,cross(b,c))
def signed6(v,t):
    a,b,c,d=(v[i] for i in t)
    return det(sub(b,a),sub(c,a),sub(d,a))
def faces():
    active={}
    for a,b,c,d in TETS:
        for t in ((b,c,d),(a,d,c),(a,b,d),(a,c,b)):
            key=tuple(sorted(t))
            if key in active:del active[key]
            else:active[key]=t
    return tuple(active.values())
FACES=faces()
def points(mode,profile):
    h1,h2=MODES[mode]
    base=[(F(0),F(0),F(0)),(F(1,4),F(0),F(0)),(F(0),F(1,4),F(0)),(F(0),F(0),h1),(F(0),F(0),-h2)]
    out=[]
    for x,y,z in base:
        # Two exact determinant-one compositions of shears and rotation.
        if profile==1:x,y=-y,x
        x=x+y/2; y=y+z/4; z=z+x/4
        out.append((x,y,z))
    return out
def f32(x):return F(struct.unpack("<f",struct.pack("<f",float(x)))[0])
def isum(a,b):return a[0]+b[0],a[1]+b[1]
def ineg(a):return -a[1],-a[0]
def imul(a,b):
    v=[x*y for x in a for y in b];return min(v),max(v)
def idet(a,b,c):
    out=(F(0),F(0))
    for i,j,k,sign in ((0,1,2,1),(1,2,0,1),(2,0,1,1),(0,2,1,-1),(2,1,0,-1),(1,0,2,-1)):
        term=imul(imul(a[i],b[j]),c[k])
        out=isum(out,term if sign>0 else ineg(term))
    return out
def box_det(world,eps,t):
    a,b,c,d=t
    def edge(j):
        return tuple((world[j][i]-world[a][i]-eps[j][i]-eps[a][i],world[j][i]-world[a][i]+eps[j][i]+eps[a][i]) for i in range(3))
    return idet(edge(b),edge(c),edge(d))
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for profile in (0,1):
        for mode in MODES:
            for offset in OFFSETS:
                name=f"p{profile}-{mode}-{offset}"
                m=bpy.data.meshes.new(name)
                m.from_pydata([tuple(map(float,p)) for p in points(mode,profile)],[],FACES);m.update()
                obj=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(obj)
                obj.location=(offset,offset,offset)
def audit():
    rows=[];uncertain=0;wrong_global=0;lost=0
    ref=F(1,16)*H
    for profile in (0,1):
        for mode in MODES:
            for offset in OFFSETS:
                name=f"p{profile}-{mode}-{offset}"
                obj=bpy.data.objects[name]
                bpy.context.view_layer.update()
                ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
                try:
                    local=[tuple(F(float(z)) for z in v.co) for v in m.vertices]
                    world=[tuple(F(float(z)) for z in ev.matrix_world@v.co) for v in m.vertices]
                    need(local==points(mode,profile) and [tuple(p.vertices) for p in m.polygons]==list(FACES),"indexed local correspondence")
                    ideal=[tuple(x+offset for x in p) for p in local]
                    need(world==[tuple(f32(x) for x in p) for p in ideal],"independent world rounding")
                    # Bound storage quantization via two binary32 ULPs at operand scale.
                    eps=[]
                    for p in local:
                        row=[]
                        for x in p:
                            mag=max(abs(float(x))+abs(offset),2.**-126)
                            row.append(F(2.**(math.floor(math.log2(mag))-22)))
                        eps.append(tuple(row))
                    need(all(abs(x-y)<=e for p,q,r in zip(world,ideal,eps) for x,y,e in zip(p,q,r)),"coordinate bounds")
                    j=[signed6(local,t)/ref for t in TETS]
                    w=[signed6(world,t)/ref for t in TETS]
                    expect=[h/H for h in MODES[mode]]
                    need(j==expect and sum(j)==2,"local jacobian")
                    surface=sum(det(sub(local[a],local[0]),sub(local[b],local[0]),sub(local[c],local[0])) for a,b,c in FACES)
                    need(surface==sum(signed6(local,t) for t in TETS),"boundary signed volume")
                    verdicts=[]
                    for t,z,q in zip(TETS,j,w):
                        lo,hi=box_det(world,eps,t);lo/=ref;hi/=ref
                        need(lo<=z<=hi and lo<=q<=hi,"determinant enclosure")
                        status="positive" if lo>0 else "negative" if hi<0 else "UNKNOWN"
                        if status=="positive":need(z>0,"false positive")
                        if status=="negative":need(z<0,"false negative")
                        uncertain+=status=="UNKNOWN";lost+=z!=0 and q==0
                        verdicts.append(status)
                    # All global signed volumes pass; only uniform has both local J=1.
                    wrong_global+=mode!="uniform"
                    rows.append(dict(name=name,local_j=list(map(str,j)),world_j=list(map(str,w)),status=verdicts))
                finally:ev.to_mesh_clear()
    need(wrong_global==18 and uncertain>0 and lost>0,"negative controls not exercised")
    return dict(lane="volume",objects=len(rows),local_tets=2*len(rows),global_only_false_accept=wrong_global,world_sign_unknown=uncertain,nonzero_local_lost_to_world=lost,rows=rows)
args=sys.argv[sys.argv.index("--")+1:]
mode,out=args[0],Path(args[1])
if mode=="capture":
    build();r=audit()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"volume.blend"))
elif mode=="reopen":r=audit()
else:raise ValueError("mode")
raw=json.dumps(r,sort_keys=True,separators=(",",":"))
(out/(mode+".json")).write_text(raw,encoding="utf-8")
print("R32_VOLUME "+raw,flush=True)
