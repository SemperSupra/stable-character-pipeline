"""Reconstruct metrics from measured Blender vertices and evaluated face diagonals."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import grid
from grid import design, experiment, require
import observe
from attachment import unique
from validation import identical, close, vector
from clearance import measure


def header(h,c,version):
    require(h["schema"]=="sleeve/2" and identical(h["blender"],version)
            and identical(h["case"],c) and h["build"],"identity")
    require(h["fps"]==24 and close(h["units_m"],1.) and vector(h["gravity"],3)
            and math.dist(h["gravity"],(0,0,-9.81))<1e-6,"clock or units")
    base,faces,pins=grid.mesh(c)
    require(identical(h["faces"],faces) and identical(h["pins"],pins)
            and identical(h["support_faces"],design.support(experiment.surface(c,1))[1]),"topology")
    require(h["collision"] is True and h["collider"] is True
            and h["collision_quality"]==c.get("contact_iterations",5) and close(h["distance_m"],.0015)
            and close(h["thickness_m"],.0015),"contact")
    p=h["settings"]
    require(p["quality"]==c["quality"] and close(p["time_scale"],1)
            and p["vertex_group_mass"]=="Upper rim" and all(close(p[k+"_stiffness"],v)
            for k,v in (("tension",15),("compression",15),("bending",.3),("shear",5))),"solver")
    label,desc,lo,hi=h["mass_property"]
    require("vertex" in (label+" "+desc).lower() and "mass" in (label+" "+desc).lower()
            and lo<=grid.mass(c)<=hi and close(p["mass"],grid.mass(c),grid.mass(c)*1e-6),"vertex mass")
    return base,faces,pins


def points(stream,n):
    data=stream.read(n*12)
    require(len(data)==n*12,"short positions")
    return [list(p) for p in struct.iter_unpack("<fff",data)]


def triangles(faces,mask):
    require(len(mask)==len(faces) and all(t in (0,1) for t in mask),"diagonals")
    return [t for (a,b,c,d),bit in zip(faces,mask,strict=True) for t in
            (((a,b,c),(a,c,d)) if bit==0 else ((a,b,d),(b,c,d)))]


def edges(base,n):
    w=24*n
    adjacent=[(i,i-i%w+(i+1)%w) for i in range(len(base))]
    spans=[(j*w+i,j*w+(i+n)%w) for j in range(0,10*n+1,n) for i in range(0,w,n)]
    def bind(pairs):
        return [(i,j,math.dist(base[i],base[j])) for i,j in pairs]
    return bind(adjacent),bind(spans),bind([(i,i+w) for i in range(len(base)-w)])


def p95(values):
    return sorted(values)[math.ceil(.95*len(values))-1]


def inspect(path,c,version):
    rows=[]
    with path.open("rb") as stream:
        h=json.loads(stream.readline(),object_pairs_hook=unique)
        v,q,pins=header(h,c,version)
        hoop,span,axial=edges(v,c["mesh"])
        for f in range(1,73):
            require(stream.read(4)==struct.pack("<I",f),"frame")
            skin=points(stream,720)
            profile=experiment.surface(c,f)
            theta=.08*math.sin(math.pi*(f-1)/18)
            surface_error=max(math.hypot(math.hypot(x,y)-profile[i//48][1],
                profile[i//48][1]*math.remainder(math.atan2(y,x)-theta-(i%48)*math.pi/24,math.tau),
                z-profile[i//48][0]) for i,(x,y,z) in enumerate(skin))
            require(all(vector(p,3) for p in skin) and surface_error<1e-6,"support drift")
            xyz=points(stream,len(v))
            tri=triangles(q,stream.read(len(q)))
            if f==1:
                require(max(map(math.dist,xyz,v))<1e-6,"rest drift")
            gap=measure(xyz,tri,profile)
            def strain(pairs):
                return [100*abs(math.dist(xyz[i],xyz[j])/d-1) for i,j,d in pairs]
            eps=strain(hoop)
            rows.append(dict(frame=f,hoop_pct=max(eps),p95_pct=p95(eps),
                span_pct=max(strain(span)),axial_pct=max(strain(axial)),
                migration_mm=1000*max(abs(x[2]-y[2]) for x,y in zip(xyz,v)),
                tracking_um=1e6*experiment.error(xyz,v,pins,theta),
                surface_um=1e6*surface_error,gap_mm=1000*gap["gap_m"],
                witness=gap["witness_m"],triangle=gap["triangle"]))
        require(not stream.read(1),"trailing observations")
    m=h["settings"]["mass"]
    area=grid.area(v,q)
    peaks={k:max(r[k] for r in rows) for k in ("hoop_pct","span_pct","p95_pct",
           "axial_pct","tracking_um","migration_mm","surface_um")}
    margin=min(r["gap_mm"] for r in rows)
    return dict(case=c,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        vertex_count=len(v),pinned_count=len(pins),build=h["build"],mass_property=h["mass_property"],
        area_m2=area,setting=m,total_per_area=m*len(v)/area,
        active_per_area=m*(len(v)-len(pins))/area,pinned_mass=m*len(pins),
        gap_mm=margin,eligible=margin>.001 and peaks["tracking_um"]<10,**peaks,samples=rows)


def replay(lane,root,version):
    cases=grid.plan(lane)
    require(sorted(p.name for p in root.iterdir())==sorted(c["id"]+".bin" for c in cases),"census")
    return dict(schema="sleeve-metrics/2",lane=lane,blender=version,allowable_strain=None,
        results={c["id"]:inspect(root/(c["id"]+".bin"),c,version) for c in cases})


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lane",choices=grid.ALL_LANES)
    cli.add_argument("directory",type=Path)
    cli.add_argument("--compatibility",action="store_true")
    args=cli.parse_args()
    version=[4,3,2] if args.compatibility else [5,2,5]
    print(json.dumps(replay(args.lane,args.directory,version),sort_keys=True,allow_nan=False))
