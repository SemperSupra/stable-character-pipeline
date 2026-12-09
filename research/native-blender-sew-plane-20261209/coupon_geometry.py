#!/usr/bin/env python3
"""Frozen coupon mass-scaling hypothesis across held-out size/aspect and load.
No cross-geometry compliance equality is assumed; compare density within geometry.
Original coupon implementation is imported unchanged. No material calibration.
"""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coupon as c

GEOMETRIES = (("scaled_1p5", .36, .18), ("square", .24, .24))
DENSITIES = (5, 7, 11)
STIFFNESS = (.5, 1.5)
LOADS = (0., 1., 2., 6.)
MODES = ("fixed_parameter", "inverse_vertex_count", "inverse_linear")


def geometry_controls(length, width):
    v, faces, pins = c.fixture(5)
    c.need(len(v) == 25 and len(faces) == 32 and len(pins) == 5, "coupon topology")
    c.need(abs(max(p[2] for p in v)-min(p[2] for p in v)-length) < 1e-12, "fixture length")
    c.need(abs(max(p[0] for p in v)-min(p[0] for p in v)-width) < 1e-12, "fixture width")
    c.need(max(abs(x) for x in c.response(v, 5, v)) < 1e-12, "rest strain")
    top = max(p[2] for p in v)
    extended = [(x*.9, y, top-(top-z)*1.1) for x,y,z in v]
    a,b = c.response(extended,5,v)
    c.need(abs(a-.1)<1e-12 and abs(b+.1)<1e-12, "affine strain control")
    c.need(abs(c.slope([(1., .02),(2., .04)])*6-.12)<1e-12, "linear heldout control")


def case_key(row):
    return row["geometry"],row["n"],row["stiffness_factor"],row["load_accel_m_s2"]


def exact_matrix(rows):
    expected = {(g,n,k,a) for g,_,_ in GEOMETRIES for n in DENSITIES
                for k in STIFFNESS for a in LOADS}
    keys = [case_key(r) for r in rows]
    c.need(len(keys)==len(expected) and set(keys)==expected, "geometry matrix coverage")


def main():
    mode = sys.argv[sys.argv.index("--")+1]
    c.need(mode in MODES, "mass mode")
    rows = []
    for name,length,width in GEOMETRIES:
        c.L,c.W=length,width
        geometry_controls(length,width)
        for n in DENSITIES:
            for k in STIFFNESS:
                for a in LOADS:
                    row=c.run(n,k,a,mode)
                    rows.append(dict(geometry=name,length_m=length,width_m=width,**row))
    exact_matrix(rows)
    # Duplicating one row while omitting another must fail even at unchanged count.
    try:
        exact_matrix(rows[:-1]+[rows[0]])
    except RuntimeError as err:
        c.need(str(err)=="geometry matrix coverage","wrong matrix falsifier")
    else:
        raise RuntimeError("duplicate matrix admitted")
    indexed={case_key(r):r for r in rows}
    fits=[]
    for name,length,width in GEOMETRIES:
        for n in DENSITIES:
            for k in STIFFNESS:
                r0,r1,r2,r6=[indexed[name,n,k,a] for a in LOADS]
                e0=r0["tail_mean_axial_strain"]
                strains=[r["tail_mean_axial_strain"]-e0 for r in (r0,r1,r2,r6)]
                m=c.slope([(1.,strains[1]),(2.,strains[2])])
                truth=strains[3]; prediction=m*6
                fits.append(dict(geometry=name,n=n,stiffness_factor=k,
                    acceleration_compliance=m,heldout_accel=6.,
                    heldout_measured=truth,heldout_predicted=prediction,
                    heldout_absolute_error=abs(prediction-truth),
                    heldout_relative_error=abs(prediction-truth)/max(abs(truth),1e-12),
                    all_settled=all(r["settled"] for r in (r0,r1,r2,r6)),
                    monotone_positive=all(x<=y for x,y in zip(strains,strains[1:]))))
    ratios=[]
    for name,_,_ in GEOMETRIES:
        for k in STIFFNESS:
            same=[f for f in fits if f["geometry"]==name and f["stiffness_factor"]==k]
            ref=next(f["acceleration_compliance"] for f in same if f["n"]==5)
            c.need(math.isfinite(ref) and ref>0,"positive geometry reference")
            for f in same:
                ratio=f["acceleration_compliance"]/ref
                ratios.append(dict(geometry=name,n=f["n"],stiffness_factor=k,
                    compliance_ratio_to_n5=ratio,absolute_relative_drift=abs(ratio-1)))
    c.need(len(rows)==48 and len(fits)==12 and len(ratios)==12,"geometry receipt coverage")
    print("GEOMETRY_COUPON_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native synthetic heldout size/aspect and load; no calibrated physical cloth",
        blender=c.bpy.app.version_string,mass_mode=mode,rows=rows,fits=fits,density_ratios=ratios,
        geometry_controls=12,matrix_duplicate_rejected=True),sort_keys=True,allow_nan=False))
    print("GEOMETRY_COUPON_RECEIPT_END")


if __name__=="__main__":
    main()
