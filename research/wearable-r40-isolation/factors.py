"""R40 matched three-factor load isolation. Bits in G,E,R order."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"wearable-r39-refinement"))
import grid
from grid import design, experiment, require
sys.path.insert(0,str(HERE))

CELLS = [(s,m,n,q) for s,m in (("regular","profile"),("full","adaptive"))
         for n in range(1,4 if s=="regular" else 3) for q in (12,24)]
LANES = {f"{s}-{m}-{n}-{q}"+("-"+p if p else ""):(s,m,n,q,p)
         for s,m,n,q in CELLS for p in (("00","01","10","11") if n==3 else ("",))}
ALL_LANES = list(LANES)
RELIEF = [f"relief-{n}-{q}" for n in (1,2,3) for q in (12,24)]
AVAILABLE = ALL_LANES + RELIEF
# Each new control has one immutable counterfactual in the original matrix.
PROBES = {"free-regular":("regular-profile-1-12","000"),
          "free-full":("full-adaptive-2-12","000"),
          "free-fine":("regular-profile-3-24-00","000"),
          "rim-direct":("regular-profile-3-12-01","011"),
          "rim-corrected":("regular-profile-3-24-01","011")}
CAPTURES = AVAILABLE + list(PROBES)
# Rest apothem allowances in mm. Keep the 66 mm station sum and both ends.
EASE = (6,5,5,7.5,9,7.5,5,5,5,5,6)


def mesh(c):
    points, faces, pins = grid.mesh(c)
    if not c.get("panel"):
        return points, faces, pins
    require(c["panel"]=="relief" and c["shape"]=="regular" and c["method"]=="profile","panel")
    # Interpolate apothems along z. Scale each complete chord, including
    # subdivision vertices, without rounding it into a circular arc.
    n=c["mesh"]
    base=[r+.006 for z,r in experiment.surface(c,1)[2:-2]]
    result=[]
    for i,(x,y,z) in enumerate(points):
        row=i//(24*n)
        j=min(row//n,9)
        t=(row-j*n)/n
        rest=base[j]*(1-t)+base[j+1]*t
        delta=((EASE[j]-6)*(1-t)+(EASE[j+1]-6)*t)*.001
        scale=1+delta/rest
        result.append((x*scale,y*scale,z))
    return result,faces,pins


def mass(c):
    if not c.get("panel"):
        return grid.mass(c)
    require(c["mass"]=="total","relief mass convention")
    v,q,_=mesh(c)
    return grid.RHO*grid.area(v,q)/len(v)


def plan(lane):
    if lane in PROBES:
        baseline,bits=PROBES[lane]
        orig,=[c for c in plan(baseline) if c["forces"]==bits]
        edit={"collision":False} if lane.startswith("free-") else {"rim":lane.split("-")[1]}
        return [dict(orig,id=lane,**edit)]
    if lane in RELIEF:
        _,n,q=lane.split("-")
        return [dict(id=f"{lane}-{b}",shape="regular",method="profile",mesh=int(n),quality=int(q),
                     mass="total",rim="direct" if q=="24" else "corrected",
                     variant="challenge",forces=b,panel="relief") for b in ("000","010","111")]
    require(lane in LANES, "lane")
    s,m,n,q,p = LANES[lane]
    return [dict(id=f"{s}-{m}-{n}-{q}-{b}",shape=s,method=m,mesh=n,quality=q,
                 mass="total",rim="direct" if q==24 else "corrected",
                 variant="challenge",forces=b) for b in (format(i,"03b") for i in range(8))
            if b.startswith(p)]


def gravity(c):
    return (0.,0.,-9.81 if c["forces"][0]=="1" else 0.)


def surface(c,f):
    return experiment.surface(c,f if c["forces"][1]=="1" else 1)


def rotation(c,f):
    return design.rotation(c,f) if c["forces"][2]=="1" else 0.


def commands(c):
    return grid.commands(c) if c["forces"][2]=="1" else iter([0.]*72)
