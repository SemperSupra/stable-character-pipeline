"""R16 axial synthetic target rebracket, no holdout refit or physical modulus claim."""
import json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"wearable-r15-native-target-holdout-20261210"))
import target as p
d,h,need=p.d,p.h,p.need
K_VALUES=(.065,.085,.11)
GRIDS=((6,11),(9,14))
def case(nx,nz,diag,k,load,mode):
    d.K=k
    d.geometry_controls(nx,nz,diag)
    old=d.mass
    d.mass=lambda x,z,m:h.mass(x,z,diag,m)
    try:
        row=d.run(nx,nz,diag,load,mode)
    finally:
        d.mass=old
    need(abs(row["mass_parameter"]-h.mass(nx,nz,diag,mode))<1e-6,"native mass readback")
    need(math.isfinite(row["tail_mean_axial_strain"]),"finite response")
    return row
def response(nx,nz,diag,k,load,mode):
    z=case(nx,nz,diag,k,0.,mode)
    l=case(nx,nz,diag,k,load,mode)
    c=p.response(z,l,load)
    return dict(nx=nx,nz=nz,diagonal=diag,k=k,load=load,mode=mode,compliance=c,
                relative_error=abs(c/p.TARGET-1),settled=z["settled"] and l["settled"],zero=z,loaded=l)
def main():
    h.controls()
    need(abs(p.TARGET-.00022)<1e-15,"target changed")
    training=[response(5,5,"alternating",k,2.,"inverse_axial") for k in K_VALUES]
    eligible=[r for r in training if r["settled"] and r["compliance"]>0]
    need(bool(eligible),"no settled positive calibration candidate")
    selected=min(eligible,key=lambda r:(r["relative_error"],r["k"]))
    k=selected["k"]
    holdouts=[response(5,5,"alternating",k,4.,"inverse_axial")]
    for nx,nz in GRIDS:
        for diag in d.DIAGONALS:
            for mode in h.MODES:
                holdouts.append(response(nx,nz,diag,k,4.,mode))
    need(len(holdouts)==9 and len(training)==3 and len({(r["nx"],r["nz"],r["diagonal"],r["mode"]) for r in holdouts})==9,"matrix census")
    print("R16_NATIVE_TARGET_BEGIN")
    print(json.dumps(dict(scope="synthetic projected axial response only; no material modulus or bending calibration",blender=d.c.bpy.app.version_string,target_compliance=p.TARGET,selected_k=k,training=training,holdouts=holdouts,bracketed=min(r["compliance"] for r in eligible)<=p.TARGET<=max(r["compliance"] for r in eligible),calibration_gate=selected["relative_error"]<=.05,target_gate=all(r["settled"] and r["relative_error"]<=.05 for r in holdouts)),sort_keys=True,allow_nan=False))
    print("R16_NATIVE_TARGET_END")
if __name__=="__main__": main()
