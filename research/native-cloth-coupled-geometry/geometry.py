#!/usr/bin/env python3
"""Frozen coupled exponent transfer to new physical geometry, native synthetic only."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native-cloth-coupled-holdout"))
import holdout as h
d=h.d
GEOMETRIES={"scaled":(.36,.18),"square":(.24,.24)}
GRIDS=((5,5),(6,10),(10,6))

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    d.c.need(len(args)==2 and args[0] in GEOMETRIES and args[1] in h.MODES,"geometry/mode")
    geometry,mode=args
    d.L,d.W=GEOMETRIES[geometry]
    d.K=.5
    h.controls()
    h.GRIDS=GRIDS
    rows=[]
    for nx,nz in GRIDS:
        for diag in d.DIAGONALS:
            d.geometry_controls(nx,nz,diag)
            d.mass=lambda x,z,m:h.mass(x,z,diag,m)
            try:
                for a in d.LOADS:
                    row=d.run(nx,nz,diag,a,mode)
                    d.c.need(abs(row["mass_parameter"]-h.mass(nx,nz,diag,mode))<1e-6,"observed mass")
                    rows.append(row)
            finally:
                d.mass=h.original_mass
    h.coverage(rows)
    try:
        h.coverage(rows[:-1]+[rows[0]])
    except RuntimeError as err:
        d.c.need(str(err)=="coupled matrix coverage","wrong negative")
    else:
        raise RuntimeError("matrix falsifier accepted")
    idx={h.key(r):r for r in rows}
    fits=[]
    for nx,nz in GRIDS:
        for diag in d.DIAGONALS:
            rs=[idx[nx,nz,diag,a] for a in d.LOADS]
            es=[r["tail_mean_axial_strain"]-rs[0]["tail_mean_axial_strain"] for r in rs]
            slope=d.c.slope([(1.,es[1]),(2.,es[2])])
            fits.append(dict(nx=nx,nz=nz,diagonal=diag,compliance=slope,
                heldout_relative_error=abs(slope*6-es[3])/max(abs(es[3]),1e-12),
                all_settled=all(r["settled"] for r in rs),
                monotone_positive=all(a<=b for a,b in zip(es,es[1:]))))
    ratios=[]
    for diag in d.DIAGONALS:
        reference=next(f["compliance"] for f in fits if (f["nx"],f["nz"],f["diagonal"])==(5,5,diag))
        d.c.need(reference>0,"positive reference")
        for f in fits:
            if f["diagonal"]!=diag:continue
            ratio=f["compliance"]/reference
            ratios.append(dict(nx=f["nx"],nz=f["nz"],diagonal=diag,ratio=ratio,
                signed_relative_drift=ratio-1,absolute_relative_drift=abs(ratio-1)))
    d.c.need(len(rows)==24 and len(fits)==6 and len(ratios)==6,"receipt census")
    print("COUPLED_GEOMETRY_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native synthetic geometry transfer; not calibrated physical cloth",
        geometry=geometry,length_m=d.L,width_m=d.W,mode=mode,stiffness=d.K,
        frozen_exponents=h.EXPONENTS,grids=GRIDS,rows=rows,fits=fits,ratios=ratios,
        geometry_control_groups=6,matrix_duplicate_rejected=True),sort_keys=True,allow_nan=False))
    print("COUPLED_GEOMETRY_RECEIPT_END")

if __name__=="__main__":
    main()
