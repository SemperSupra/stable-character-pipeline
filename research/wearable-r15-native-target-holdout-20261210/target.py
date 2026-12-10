"""Original native axial target transfer; not measured mass/modulus or bending fit."""
import json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native-cloth-coupled-holdout"))
import holdout as h
d=h.d
need=d.c.need
TARGET=.22*.24/(2*120.)  # declared synthetic rhoA*L/(2 EA), strain per m/s^2
GRID=((5,5),(5,9),(7,13))
K_VALUES=(.25,.75,2.25)
def run(nx,nz,k,a,policy):
    d.K=k
    diag="alternating"
    d.geometry_controls(nx,nz,diag)
    old=d.mass
    d.mass=lambda x,z,m:h.mass(x,z,diag,m)
    try:
        row=d.run(nx,nz,diag,a,policy)
    finally:
        d.mass=old
    need(abs(row["mass_parameter"]-h.mass(nx,nz,diag,policy))<1e-6,"native mass readback")
    need(math.isfinite(row["tail_mean_axial_strain"]),"nonfinite strain")
    return row
def response(zero,loaded,a):
    return (loaded["tail_mean_axial_strain"]-zero["tail_mean_axial_strain"])/a
def main():
    h.controls()
    need(abs(TARGET-.00022)<1e-15,"declared target")
    training=[]
    for k in K_VALUES:
        z=run(5,5,k,0.,"inverse_axial")
        l=run(5,5,k,2.,"inverse_axial")
        c=response(z,l,2.)
        training.append(dict(k=k,compliance=c,relative_error=abs(c/TARGET-1),settled=z["settled"] and l["settled"],zero=z,loaded=l))
    eligible=[r for r in training if r["settled"] and r["compliance"]>0]
    # Do not silently use an unqualified calibration.
    need(bool(eligible),"no settled positive calibration candidate")
    selected=min(eligible,key=lambda r:(r["relative_error"],r["k"]))
    k=selected["k"]
    holdouts=[]
    for nx,nz in GRID:
        for mode in (("inverse_axial",) if (nx,nz)==(5,5) else h.MODES):
            z=run(nx,nz,k,0.,mode)
            l=run(nx,nz,k,6.,mode)
            c=response(z,l,6.)
            holdouts.append(dict(nx=nx,nz=nz,mode=mode,compliance=c,relative_error=abs(c/TARGET-1),settled=z["settled"] and l["settled"],zero=z,loaded=l))
    need(len(holdouts)==5 and len(training)==3,"DOE coverage")
    print("R15_NATIVE_TARGET_BEGIN")
    print(json.dumps(dict(scope="synthetic projected axial response only, not measured physical mass or modulus",blender=d.c.bpy.app.version_string,target_compliance=TARGET,selected_k=k,training=training,holdouts=holdouts,target_gate=all(r["settled"] and r["relative_error"]<=.05 for r in holdouts),calibration_gate=selected["relative_error"]<=.05),sort_keys=True,allow_nan=False))
    print("R15_NATIVE_TARGET_END")
if __name__=="__main__":
    main()
