"""Bounded midpoint/Lipschitz contact witness for projected moving convex patches.
Linear vertex trajectories or rigid origin rotations, linear radius.
UNKNOWN at finite budget; ordinary floating-point with conservative fixture margin,
not interval-arithmetic-certified general mesh CCD.
"""
import json, math

EPS=1e-10
def need(ok,why):
    if not ok: raise RuntimeError(why)
def valid(v):
    return len(v) in (2,3) and all(len(p)==2 and all(math.isfinite(x) and abs(x)<=1 for x in p) for p in v)
def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def edge(a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    d=dx*dx+dy*dy
    t=0. if d==0 else max(0.,min(1.,-(a[0]*dx+a[1]*dy)/d))
    return math.hypot(a[0]+t*dx,a[1]+t*dy)
def distance(v):
    if len(v)==2: return edge(*v)
    area=cross(*v)
    if area!=0.:
        s=[cross(v[i],v[(i+1)%3],(0.,0.)) for i in range(3)]
        if (area>0 and min(s)>=0) or (area<0 and max(s)<=0): return 0.
    return min(edge(v[i],v[(i+1)%3]) for i in range(3))
def classify(v0,v1,r0,r1,angle=None,depth=12):
    if not valid(v0) or not valid(v1) or len(v0)!=len(v1) or not all(math.isfinite(r) and 0<r<=1 for r in (r0,r1)) or not isinstance(depth,int) or not 0<=depth<=16:
        raise ValueError("outside bounded fixture")
    if angle is None:
        speed=max(math.dist(a,b) for a,b in zip(v0,v1))
        def positions(t):
            return [((1-t)*a[0]+t*b[0],(1-t)*a[1]+t*b[1]) for a,b in zip(v0,v1)]
    else:
        if not math.isfinite(angle) or abs(angle)>2*math.pi or v1!=v0:
            raise ValueError("rotation only around origin")
        speed=abs(angle)*max(math.hypot(*p) for p in v0)
        def positions(t):
            co,si=math.cos(angle*t),math.sin(angle*t)
            return [(co*x-si*y,si*x+co*y) for x,y in v0]
    L=speed+abs(r1-r0)
    def gap(t): return distance(positions(t))-((1-t)*r0+t*r1)
    count=0; unknown=0; min_bound=math.inf
    stack=[(0.,1.,0)]
    while stack:
        lo,hi,d=stack.pop();mid=(lo+hi)/2
        g=gap(mid);count+=1
        if g < -EPS:
            return dict(status="penetration",t=mid,gap=g,visits=count,speed_bound=L)
        bound=g-L*(hi-lo)/2
        if bound>EPS:
            min_bound=min(min_bound,bound)
        elif d==depth:
            unknown+=1
        else:
            stack.extend(((mid,hi,d+1),(lo,mid,d+1)))
    return dict(status="unknown" if unknown else "clear",unknown_intervals=unknown,visits=count,speed_bound=L,lower_bound=None if unknown else min_bound)
def main():
    rows=[]
    def record(label,v,w,r0,r1,expected=None,angle=None,depth=12):
        out=classify(v,w,r0,r1,angle,depth)
        if expected is not None: need(out["status"]==expected,label+" expected "+expected+" got "+str(out))
        # An independent time/barycentric grid can falsify false CLEAR, not certify CLEAR.
        best=math.inf
        for i in range(65):
            t=i/64
            if angle is None: pts=[((1-t)*a[0]+t*b[0],(1-t)*a[1]+t*b[1]) for a,b in zip(v,w)]
            else: pts=[(x*math.cos(angle*t)-y*math.sin(angle*t),x*math.sin(angle*t)+y*math.cos(angle*t)) for x,y in v]
            r=(1-t)*r0+t*r1
            if len(pts)==2: weights=[(1-j/32,j/32) for j in range(33)]
            else: weights=[(i/16,j/16,1-(i+j)/16) for i in range(17) for j in range(17-i)]
            for ws in weights:
                best=min(best,math.hypot(sum(p[0]*a for p,a in zip(pts,ws)),sum(p[1]*a for p,a in zip(pts,ws)))-r)
        need(not(out["status"]=="clear" and best < -EPS),"grid falsified clearance")
        rows.append(dict(label=label,expected=expected,grid_min=best,**out))
    for offset in (0.,.06,.24,.4):
        for h in (.03,.07):
            for r in (.1,.15):
                v=[(-.3,offset-h),(-.3,offset+h)];w=[(.3,offset-.12),(.3,offset+.12)]
                expect="penetration" if offset<=.06 else "clear" if offset==.4 else None
                record("deforming_edge",v,w,r,r,expect)
    for x in (.06,.2):
        for r in (.1,.15):
            for a in (math.pi/2,math.pi):
                v=[(x,-.06),(x,.06)]
                record("rotating_edge",v,v,r,r,"penetration" if x<r else "clear",a)
                tri=[(x,-.06),(x,.06),(x+.06,0.)]
                record("rotating_triangle",tri,tri,r,r,"penetration" if x<r else "clear",a)
    for y in (0.,.4):
        for r in (.1,.15):
            v=[(-.3,y-.04),(-.3,y+.04),(-.23,y)]
            w=[(.3,y-.12),(.3,y+.1),(.4,y)]
            record("deforming_triangle",v,w,r,r,"penetration" if y==0 else "clear")
    for x,expect in ((.05,"penetration"),(.1,"unknown"),(.2,"clear")):
        v=[(x,-.04),(x,0.),(x,.04)]
        record("stationary_degenerate",v,v,.1,.1,expect,depth=6)
    v=[(.2,-.06),(.2,.06)]
    record("budget_abstention",v,v,.1,.1,"unknown",angle=math.pi,depth=0)
    v=[(.1,-.04),(.1,.04)]
    record("growing_radius",v,v,.05,.2,"penetration")
    try: classify([(math.nan,0),(0,0)],[(0,0),(0,0)],.1,.1)
    except ValueError: pass
    else: raise RuntimeError("nonfinite admitted")
    need(len(rows)==41,"fixture census")
    print(json.dumps(dict(lane="contact",cases=len(rows),counts={s:sum(r["status"]==s for r in rows) for s in ("clear","penetration","unknown")},max_visits=max(r["visits"] for r in rows),rows=rows),sort_keys=True,allow_nan=False))
if __name__=="__main__": main()
