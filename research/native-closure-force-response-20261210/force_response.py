#!/usr/bin/env python3
"""Frozen original-only closure force-setting DOE; no physical material or hardware law."""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native-garment-closures-and-skin-uv-20261210"))
import closure as c

FORCES=(0.,.05,.2,1.,5.,10.,30.)
MODES=("endpoints","full")

def expected_keys():
    return {(mode,force) for mode in MODES for force in FORCES}|{("none",.2),("none",10.)}

def coverage(rows):
    keys=[(r["mode"],r["force"]) for r in rows]
    c.need(len(keys)==len(expected_keys()) and set(keys)==expected_keys(),"force matrix coverage")

def run(n,mode,force):
    r=c.run(n,mode,force)
    obj=c.bpy.data.objects["OriginalFastenerPanel"]
    settings=obj.modifiers["NativeCloth"].settings
    c.need(math.isclose(settings.sewing_force_max,force,rel_tol=1e-6,abs_tol=1e-7),"force property readback")
    c.need(settings.use_sewing_springs==(mode!="none"),"sewing enable readback")
    c.need([row["frame"] for row in r["rows"]]==[1,12,24,36],"sample clock")
    c.need(all(row["max_anchor_drift_m"]<=1e-5 for row in r["rows"]),"sampled anchor drift")
    c.need(all(row["max_boundary_gap_m"]>=row["mean_boundary_gap_m"]>=0 for row in r["rows"]),"gap metric domain")
    return dict(r,force_setting_readback=settings.sewing_force_max,
                sewing_enabled_readback=settings.use_sewing_springs,
                sampled_peak_abs_strain=max(x["peak_structural_abs_strain"] for x in r["rows"]))

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    c.need(len(args)==1 and args[0] in ("5","8"),"n")
    n=int(args[0])
    rows=[run(n,mode,force) for mode,force in sorted(expected_keys())]
    coverage(rows)
    try:coverage(rows[:-1]+[rows[0]])
    except RuntimeError as err:c.need(str(err)=="force matrix coverage","wrong coverage falsifier")
    else:raise RuntimeError("duplicate matrix accepted")
    index={(r["mode"],r["force"]):r for r in rows}
    for force in (.2,10.):
        c.need(abs(index["none",force]["final"]["mean_boundary_gap_m"]-.06)<.001,"unfastened baseline")
    comparisons=[]
    for mode in MODES:
        baseline=index[mode,10.]["final"]["mean_boundary_gap_m"]
        for force in FORCES:
            r=index[mode,force]
            comparisons.append(dict(mode=mode,force=force,final_gap_m=r["final"]["mean_boundary_gap_m"],
                  gap_delta_to_setting10_m=r["final"]["mean_boundary_gap_m"]-baseline,
                  sampled_peak_abs_strain=r["sampled_peak_abs_strain"]))
    print("CLOSURE_FORCE_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native synthetic static loose-edge coverage and force property; not hardware or calibrated material",
         blender=c.bpy.app.version_string,n=n,frames=36,rows=rows,comparisons=comparisons,
         duplicate_matrix_rejected=True,zero_force_semantics="measured separately; no assumed meaning"),sort_keys=True,allow_nan=False))
    print("CLOSURE_FORCE_RECEIPT_END")

if __name__=="__main__":main()
