"""Frozen native coupon held-out acceleration and topology screening, not real modulus calibration."""
import json, math, sys
from pathlib import Path
root=Path(sys.argv[sys.argv.index("--")+1])
sys.path.insert(0,str(root/"wearable-r21-matched-mass-20261210"))
sys.path.insert(0,str(root/"native-blender-sew-plane-20261209"))
import matched as m
import coupon as c

def need(ok,msg):
    if not ok: raise ValueError(msg)

def run():
    pre=m.preflight()
    anchor=(7,9,"alternating","uniform",m.MASSES[0])
    # Fit only the frozen reference load; holdouts never participate in the fit.
    zero=m.run(c,*anchor,0.)
    train=m.run(c,*anchor,4.)
    slope=(train["mean"][0]-zero["mean"][0])/4
    need(math.isfinite(slope) and slope>0 and zero["settled"] and train["settled"],"reference not eligible")
    cases=[]
    for geometry in (anchor,(7,9,"mirror","uniform",m.MASSES[0]),(9,7,"alternating","uniform",m.MASSES[0]),(7,9,"alternating","z",m.MASSES[0])):
        baseline=zero if geometry==anchor else m.run(c,*geometry,0.)
        for load in (2.,6.):
            observed=m.run(c,*geometry,load)
            strain=observed["mean"][0]-baseline["mean"][0]
            expected=slope*load
            error=abs(strain/expected-1)
            need(math.isfinite(error),"nonfinite heldout")
            cases.append(dict(geometry=list(geometry),load=load,strain=strain,predicted=expected,relative_error=error,settled=baseline["settled"] and observed["settled"],passes_5pct=baseline["settled"] and observed["settled"] and error<=.05,anchor_geometry=geometry==anchor,tail_span=observed["span"],edge_response=observed["mean"][2]))
            print("R32_HOLDOUT_CASE "+json.dumps(cases[-1],sort_keys=True,allow_nan=False),flush=True)
    need(len(cases)==8,"heldout census")
    out=dict(lane="native_holdout",build=c.bpy.app.version_string,anchor=list(anchor),training_load=4,training_slope=slope,frozen_stiffness_factor=m.K,native_simulations=13,frames=1170,preflight=pre,within_reference_pass=sum(r["passes_5pct"] for r in cases if r["anchor_geometry"]),transfer_pass=sum(r["passes_5pct"] for r in cases if not r["anchor_geometry"]),cases=cases)
    print("R32_HOLDOUT "+json.dumps(out,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":run()
