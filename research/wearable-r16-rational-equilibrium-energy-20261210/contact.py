"""Exact rational linear projected convex-patch/circular-collider witness.
Not arbitrary nonlinear trajectories, 3D mesh CCD, or native solver qualification.
Input fractions are exact; finite subdivision budget must abstain.
"""
from fractions import Fraction as Q
import json

def need(ok,why):
    if not ok: raise RuntimeError(why)
def pt(x,y): return Q(str(x)),Q(str(y))
def norm2(a): return a[0]*a[0]+a[1]*a[1]
def sub(a,b): return a[0]-b[0],a[1]-b[1]
def dot(a,b): return a[0]*b[0]+a[1]*b[1]
def cross(a,b): return a[0]*b[1]-a[1]*b[0]
def edge2(a,b):
    d=sub(b,a)
    den=norm2(d)
    if den==0: return norm2(a)
    s=max(Q(0),min(Q(1),-dot(a,d)/den))
    return norm2((a[0]+s*d[0],a[1]+s*d[1]))
def hull2(v):
    if len(v)==2: return edge2(*v)
    area=cross(sub(v[1],v[0]),sub(v[2],v[0]))
    signs=[cross(sub(v[(i+1)%3],v[i]),(-v[i][0],-v[i][1])) for i in range(3)]
    if (area>0 and min(signs)>=0) or (area<0 and max(signs)<=0): return Q(0)
    return min(edge2(v[i],v[(i+1)%3]) for i in range(3))
def classify(v,w,r,s,depth=12,budget=4096):
    if len(v) not in (2,3) or len(v)!=len(w) or not all(len(p)==2 and all(isinstance(z,Q) and abs(z)<=1 for z in p) for p in (*v,*w)) or not all(isinstance(x,Q) and 0<x<=1 for x in (r,s)) or type(depth)!=int or not 0<=depth<=16 or type(budget)!=int or not 1<=budget<=65536:
        raise ValueError("outside exact rational fixture domain")
    # Convex hull Hausdorff displacement bounded by max vertex L1 speed.
    L=max(sum(abs(x-y) for x,y in zip(a,b)) for a,b in zip(v,w))+abs(s-r)
    stack=[(Q(0),Q(1),0)];visits=0;unknown=0;clear=0
    while stack:
        if visits==budget:
            return dict(status="unknown",visits=visits,clear_intervals=clear,unknown_intervals=unknown+len(stack),reason="budget")
        lo,hi,d=stack.pop()
        mid=(lo+hi)/2
        points=[tuple((1-mid)*x+mid*y for x,y in zip(a,b)) for a,b in zip(v,w)]
        rad=(1-mid)*r+mid*s
        q=hull2(points);visits+=1
        if q<rad*rad:
            return dict(status="penetration",visits=visits,witness_t=str(mid),witness_squared_gap=str(q-rad*rad))
        # Exact comparison avoids irrational square roots, cancellation and tolerance.
        if q>(rad+L*(hi-lo)/2)**2:
            clear+=1
        elif d==depth or L==0:
            unknown+=1
        else:
            stack.extend(((mid,hi,d+1),(lo,mid,d+1)))
    return dict(status="unknown" if unknown else "clear",visits=visits,clear_intervals=clear,unknown_intervals=unknown,reason="unresolved" if unknown else "exact_bounds")
def main():
    rows=[]
    def record(label,v,w,r,s,expected=None,depth=12,budget=4096):
        result=classify(v,w,r,s,depth,budget)
        if expected is not None: need(result["status"]==expected,label+" "+str(result))
        # Independent exact barycentric sample falsifier, not proof of CLEAR.
        sample_penetration=False
        for i in range(17):
            t=Q(i,16)
            rad=(1-t)*r+t*s
            p=[tuple((1-t)*x+t*y for x,y in zip(a,b)) for a,b in zip(v,w)]
            weights=([(Q(j,8),1-Q(j,8)) for j in range(9)] if len(p)==2 else
                     [(Q(j,8),Q(k,8),1-Q(j+k,8)) for j in range(9) for k in range(9-j)])
            if any(norm2(tuple(sum(a*q[axis] for a,q in zip(ws,p)) for axis in (0,1)))<rad*rad for ws in weights):
                sample_penetration=True
        need(not(sample_penetration and result["status"]=="clear"),"exact sample contradicts clearance")
        rows.append(dict(label=label,expected=expected,sample_penetration=sample_penetration,**result))
    r=Q(1,10)
    for dx in (Q(-1,10**18),Q(0),Q(1,10**18)):
        for y in (Q(0),Q(1,20)):
            x=r+dx
            v=[(x,-y),(x,Q(0)),(x,y)]
            record("degenerate_near_tangent",v,v,r,r,"penetration" if dx<0 else "clear" if dx>0 else "unknown")
    for x in (Q(1,20),Q(1,5)):
        for eps in (Q(0),Q(1,10**24),Q(-1,10**24)):
            v=[(x,Q(-1,20)),(x+eps,Q(0)),(x,Q(1,20))]
            record("nearly_collinear",v,v,r,r,"penetration" if x<r else "clear")
    for y in (Q(0),Q(1,20),Q(1,4),Q(2,5)):
        for half in (Q(1,50),Q(1,20)):
            v=[(-Q(3,10),y-half),(-Q(3,10),y+half)]
            w=[(Q(3,10),y-Q(2,25)),(Q(3,10),y+Q(2,25))]
            record("deforming_edge",v,w,r,r,"penetration" if y<=Q(1,20) else "clear")
            tri=v+[(-Q(1,4),y)]
            end=w+[(Q(7,20),y)]
            record("deforming_triangle",tri,end,r,r,"penetration" if y<=Q(1,20) else "clear")
    v=[pt(.25,-.03),pt(.25,.03)]
    record("parallel_translation",v,[pt(.25,.1),pt(.25,.16)],r,r,"clear")
    record("growing_radius",v,v,r,Q(3,10),"penetration")
    v=[pt(.12,-.1),pt(.12,.1)]
    record("budget_abstention",v,[pt(.12,.2),pt(.12,.4)],r,r,"unknown",depth=0,budget=1)
    try: classify([(float("nan"),Q(0)),pt(0,0)],[pt(0,0),pt(0,0)],r,r)
    except ValueError: pass
    else: raise RuntimeError("unadmitted floating input")
    need(len(rows)==31,"census")
    print(json.dumps(dict(lane="contact",cases=len(rows),counts={s:sum(r["status"]==s for r in rows) for s in ("clear","penetration","unknown")},max_visits=max(r["visits"] for r in rows),sample_false_clear=sum(r["status"]=="clear" and r["sample_penetration"] for r in rows),rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
