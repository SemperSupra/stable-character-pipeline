"""Original static projected triangles and rigid-translated edges vs infinite cylinder.
Not arbitrary swept deforming edges, finite cylinders, or native mesh CCD.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

p=Path(__file__).resolve().parents[1]/"wearable-r13-mass-contact-20261210"/"radial_critic.py"
raw=p.read_bytes()
need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()=="968d57afe35bc70d2a7c1fed291e0eaab91d75ec","R13 exact critic changed")
spec=importlib.util.spec_from_file_location("r13",p)
r13=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r13)

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def triangle(v,r):
    if len(v)!=3 or not all(len(p)==2 and all(map(math.isfinite,p)) for p in v) or not math.isfinite(r) or r<=0:
        raise ValueError("invalid triangle")
    orient=cross(*v)
    if not math.isfinite(orient) or abs(orient)<=1e-15:
        raise ValueError("degenerate projected triangle outside fixture domain")
    edges=[r13.minimum(v[i],v[(i+1)%3],r,r)["q_m2"] for i in range(3)]
    edge=min(edges)
    signs=[cross(v[i],v[(i+1)%3],(0.,0.)) for i in range(3)]
    if not all(map(math.isfinite,signs)):
        raise ValueError("nonfinite orientation")
    inside=all(s>=0 for s in signs) if orient>0 else all(s<=0 for s in signs)
    return min(edge,-r*r) if inside else edge,edge

def sweep(a,b,c,d,r):
    if not all(len(v)==2 and all(map(math.isfinite,v)) for v in (a,b,c,d)):
        raise ValueError("invalid swept edge")
    # Require translation, no rotation or differential endpoint velocity.
    if any(abs((c[i]-a[i])-(d[i]-b[i]))>1e-12 for i in (0,1)):
        raise ValueError("deforming edge not admitted")
    q1,_=triangle((a,b,d),r)
    q2,_=triangle((a,d,c),r)
    frame=min(r13.minimum(a,b,r,r)["q_m2"],r13.minimum(c,d,r,r)["q_m2"])
    boundary=min(frame,r13.minimum(a,c,r,r)["q_m2"],r13.minimum(b,d,r,r)["q_m2"])
    return min(q1,q2),frame,boundary

def main():
    ts=[];ss=[]
    for r in (.1,.15,.2):
        for ratio in (1.2,2.2,3.):
            a=ratio*r
            for shift_ratio in (0.,.5,1.5,3.):
                x=shift_ratio*r
                v=((x-a/2,-math.sqrt(3)*a/2),(x+a,0.),(x-a/2,math.sqrt(3)*a/2))
                q,edge=triangle(v,r)
                oracle=max(0.,x-a/2)**2-r*r
                need(abs(q-oracle)<1e-13,"equilateral exact oracle")
                need(abs(triangle(tuple(reversed(v)),r)[0]-q)<1e-13,"winding invariant")
                ts.append(dict(radius=r,ratio=ratio,shift=shift_ratio,q=q,edge=edge,edge_false_clear=r13.classify(edge)=="clear" and r13.classify(q)=="penetration"))
        for offset in (0.,.08,.18,.30):
            for half in (.04,.12,.25):
                a=(-.3,offset-half);b=(-.3,offset+half)
                c=(.3,offset-half);d=(.3,offset+half)
                q,frame,boundary=sweep(a,b,c,d,r)
                oracle=max(0.,abs(offset)-half)**2-r*r
                need(abs(q-oracle)<1e-13,"rectangle exact oracle")
                ss.append(dict(radius=r,offset=offset,half=half,q=q,frame=frame,boundary=boundary,frame_false_clear=r13.classify(frame)=="clear" and r13.classify(q)=="penetration",boundary_false_clear=r13.classify(boundary)=="clear" and r13.classify(q)=="penetration"))
    for fn,args in ((triangle,(((0.,0.),(1.,0.),(2.,0.)),.1)),(triangle,(((math.nan,0.),(1.,0.),(0.,1.)),.1)),(sweep,((-.3,-.1),(-.3,.1),(.3,-.1),(.4,.1),.1))):
        try:
            fn(*args)
        except ValueError:
            pass
        else:
            raise RuntimeError("unadmitted geometry accepted")
    need(len(ts)==36 and len(ss)==36,"DOE census")
    need(any(x["edge_false_clear"] for x in ts) and any(x["boundary_false_clear"] for x in ss),"interior negative controls absent")
    print(json.dumps(dict(lane="contact",triangles=len(ts),triangle_edge_false_clear=sum(x["edge_false_clear"] for x in ts),sweeps=len(ss),sweep_frame_false_clear=sum(x["frame_false_clear"] for x in ss),sweep_boundary_false_clear=sum(x["boundary_false_clear"] for x in ss),triangle_rows=ts,sweep_rows=ss),sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
