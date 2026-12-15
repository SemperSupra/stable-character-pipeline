"""Numerical R39 design. Lengths in metres, synthetic reference density only."""
from pathlib import Path
import math
import sys
# R38's standalone fitter also edits sys.path. Restore our runner precedence.
_here = Path(__file__).resolve().parent
sys.path.insert(0,str(_here.parent/"wearable-r38-sleeve"))
import design
from robust import experiment
sys.path.insert(0,str(_here))

LANES = [s+"-"+m for s in design.SHAPES for m in experiment.CUTS]+["refine"]
TOL = 1e-6


def require(ok, label):
    if not ok:
        raise ValueError(label)


PROBES = {"more-contact":(12,10,"total"),"more-steps":(48,5,"total"),
          "combined":(48,10,"total"),"equal-active":(12,5,"active"),
          "unscaled":(12,5,"fixed")}


def plan(lane):
    if lane in PROBES:
        q,it,mode=PROBES[lane]
        return [dict(id="probe-"+lane,shape="regular",method="profile",
                     variant="challenge",mesh=3,quality=q,mass=mode,rim="corrected",
                     contact_iterations=it)]
    if lane.startswith("direct-"):
        # Independent command control, frozen original observations stay intact.
        return [dict(c,id="direct-"+c["id"],rim="direct")
                for c in plan(lane.removeprefix("direct-")) if c["quality"]==24]
    require(lane in LANES, "lane")
    if lane=="refine":
        shape,method = "regular","profile"
        cells = [(1,48,"total"),(2,48,"total"),(3,12,"total"),(3,24,"total")]
    else:
        shape,method = lane.split("-")
        cells = [(n,q,"total") for n in (1,2) for q in (12,24)]
        cells += [(1,12,"active"),(2,12,"active"),(2,12,"fixed")]
    return [dict(id=f"{shape}-{method}-{n}-{q}-{mode}", shape=shape, method=method,
                 variant="challenge", mesh=n, quality=q, mass=mode, rim="corrected")
            for n,q,mode in cells]


def lerp(a,b,t):
    return tuple(x+t*(y-x) for x,y in zip(a,b))


def mesh(c):
    # Subdivide planar trapezoids in place. Projecting points onto circles
    # would change the original shell geometry and invalidate the comparison.
    v,faces,pins = experiment.shell(c)
    n=c["mesh"]
    if n==1:
        return v,faces,pins
    width=24*n
    xyz,quads=[],[]
    for j in range(10*n+1):
        a=min(j//n,9)
        for i in range(width):
            p,q,r,s=faces[24*a+i//n]
            u,t=(i%n)/n,j/n-a
            xyz.append(lerp(lerp(v[p],v[q],u),lerp(v[s],v[r],u),t))
            if j<10*n:
                x,y=j*width+i,j*width+(i+1)%width
                quads.append((x,y,y+width,x+width))
    return xyz,quads,list(range(len(xyz)-width,len(xyz)))


def area(v,faces):
    def tri(a,b,c):
        x,y,z=(s-t for s,t in zip(v[b],v[a]))
        p,q,r=(s-t for s,t in zip(v[c],v[a]))
        return .5*math.hypot(y*r-z*q,z*p-x*r,x*q-y*p)
    return math.fsum(tri(a,b,c)+tri(a,c,d) for a,b,c,d in faces)


REF_AREA=area(*experiment.shell(dict(shape="regular",method="profile"))[:2])
RHO=.01*264/REF_AREA


def mass(c):
    v,q,p=mesh(c)
    if c["mass"]=="fixed":
        return .01
    if c["mass"]=="active":
        return RHO*(240/264)*area(v,q)/(len(v)-len(p))
    require(c["mass"]=="total","unknown mass mode")
    return RHO*area(v,q)/len(v)


def commands(c):
    q=c["quality"]
    prior=0.
    for f in range(1,73):
        target=design.rotation(c,f)
        prior=target if c["rim"]=="direct" else (q*target+prior)/(q+1)
        yield prior

ALL_LANES = list(PROBES) + LANES + ["direct-"+lane for lane in LANES]
