#!/usr/bin/env python3
"""Frozen directional mass hypotheses on new synthetic native grids.

No fit on the holdouts; only projected-strain response, not material calibration.
Run each mode/stiffness in a separate Blender process.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native-blender-sew-plane-20261209"))
import coupon_directional as d

GRIDS = ((5, 5), (6, 10), (10, 6), (8, 12), (12, 8))
EXPONENTS = {"alternating": (1.7871, -.5029), "single": (1.4637, -.2690)}
MODES = ("inverse_axial", "coupled_frozen")
STIFFNESSES = (.5, 1.5)
original_mass = d.mass

def mass(nx, nz, diagonal, mode):
    d.c.need(mode in MODES and diagonal in EXPONENTS, "mass domain")
    if mode == "inverse_axial":
        return original_mass(nx, nz, mode)
    az, ax = EXPONENTS[diagonal]
    return .2 * (5 / nz)**az * (5 / nx)**ax

def controls():
    for diag, (az, ax) in EXPONENTS.items():
        d.c.need(abs(mass(5, 5, diag, "coupled_frozen")-.2)<1e-14, "reference normalization")
        d.c.need(math.isclose(mass(5, 10, diag, "coupled_frozen")/.2, 2**(-az), rel_tol=1e-13), "axial exponent")
        d.c.need(math.isclose(mass(10, 5, diag, "coupled_frozen")/.2, 2**(-ax), rel_tol=1e-13), "width exponent")
    d.c.need(mass(6,10,"alternating","coupled_frozen") != mass(6,10,"single","coupled_frozen"), "topology distinction")
    try:
        mass(5,5,"unknown","coupled_frozen")
    except RuntimeError as err:
        d.c.need(str(err)=="mass domain","wrong negative")
    else:
        raise RuntimeError("invalid topology accepted")

def key(row):
    return row["nx"],row["nz"],row["diagonal"],row["load_accel_m_s2"]

def coverage(rows):
    expected={(nx,nz,diag,a) for nx,nz in GRIDS for diag in d.DIAGONALS for a in d.LOADS}
    keys=[key(row) for row in rows]
    d.c.need(len(keys)==len(expected) and set(keys)==expected,"coupled matrix coverage")

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    d.c.need(len(args)==2,"mode and stiffness required")
    mode,k=args[0],float(args[1])
    d.c.need(mode in MODES and k in STIFFNESSES,"mode/stiffness domain")
    controls()
    rows=[]
    d.K=k
    for nx,nz in GRIDS:
        for diag in d.DIAGONALS:
            d.geometry_controls(nx,nz,diag)
            # Original driver takes mass by (nx,nz,mode), so bind this
            # one topology in the isolated process. Always restore it.
            d.mass=lambda x,z,m:mass(x,z,diag,m)
            try:
                for a in d.LOADS:
                    row=d.run(nx,nz,diag,a,mode)
                    d.c.need(abs(row["mass_parameter"]-mass(nx,nz,diag,mode))<1e-6,"observed mass")
                    rows.append(row)
            finally:
                d.mass=original_mass
    coverage(rows)
    try:
        coverage(rows[:-1]+[rows[0]])
    except RuntimeError as err:
        d.c.need(str(err)=="coupled matrix coverage","wrong matrix negative")
    else:
        raise RuntimeError("duplicate/omission accepted")
    index={key(r):r for r in rows}
    fits=[]
    for nx,nz in GRIDS:
        for diag in d.DIAGONALS:
            rs=[index[nx,nz,diag,a] for a in d.LOADS]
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
            ratios.append(dict(nx=f["nx"],nz=f["nz"],diagonal=diag,ratio=ratio,absolute_relative_drift=abs(ratio-1)))
    d.c.need(len(rows)==40 and len(fits)==10 and len(ratios)==10,"receipt census")
    print("COUPLED_HOLDOUT_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native synthetic holdout; no calibrated physical cloth",mode=mode,stiffness=k,
                          frozen_exponents=EXPONENTS,grids=GRIDS,rows=rows,fits=fits,ratios=ratios,
                          geometry_control_groups=10,matrix_duplicate_rejected=True),sort_keys=True,allow_nan=False))
    print("COUPLED_HOLDOUT_RECEIPT_END")

if __name__=="__main__":
    main()
