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


def plan(lane):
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
