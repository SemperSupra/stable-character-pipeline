"""R13 native sensitivity experiment; not a calibrated mass or textile model."""
import bpy
import hashlib
import json
import math
from pathlib import Path
import sys

PIN = "fdd960723710a76a6e7451e7a2a6d5c788ce6d3d"

def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def run_case(n, policy, on):
    p = Path(__file__).resolve().parents[2] / "research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py"
    raw = p.read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest() == PIN, "source pin changed")
    mass = .2 if policy == "fixed" else .2*16/n
    old = "st.mass=.2;"
    source = raw.decode("utf-8")
    require(source.count(old)==1, "source mass assignment changed")
    replacement = "st.mass="+repr(mass)+";"
    derived = source.replace(old,replacement)
    ns = {"__name__":"r13_derived_fixture"}
    exec(compile(derived,str(p),"exec"),ns)
    sampled = ns["sampled"]
    frames = []
    def observe(obj):
        coords = sampled(obj)
        if obj.name=="OriginalClothSleeve":
            actual = obj.modifiers["ClothSolver"].settings.mass
            require(math.isclose(actual,mass,rel_tol=1e-6), "mass setting did not read back")
            require(len(coords)==4*n,"vertex census mismatch")
            frames.append(bpy.context.scene.frame_current)
        return coords
    ns["sampled"] = observe
    receipt = ns["run"](n,.14,on)
    require(frames==list(range(1,73)),"missing native observation")
    require(receipt["frames"]==72 and receipt["collision"]==on,"fixture census mismatch")
    return {"policy":policy,"mass_setting":mass,"nominal_vertex_count_times_mass":4*n*mass,
            "source_blob":PIN,"derived_source_sha256":hashlib.sha256(derived.encode()).hexdigest(),
            "observed_frames":len(frames),"receipt":receipt}

def main():
    args=sys.argv[sys.argv.index("--")+1:]
    require(len(args)==1 and args[0] in ("16","24","32"),"invalid density")
    n=int(args[0])
    cases=[run_case(n,"fixed",True)]
    if n!=16:
        cases.append(run_case(n,"inverse_n",True))
    cases.append(run_case(n,"inverse_n",False))
    off=cases[-1]["receipt"]
    require(off["free_clearance_frame36_m"]<0,"collision-off negative not discriminating")
    for case in cases[:-1]:
        require(case["receipt"]["free_clearance_frame36_m"]>off["free_clearance_frame36_m"],"native collision contrast absent")
    print("R13_MASS_RECEIPT_BEGIN")
    print(json.dumps({"scope":"72f native cylinder/sleeve; mass setting sensitivity, not physical mass calibration or convergence acceptance","n":n,"blender":bpy.app.version_string,"cases":cases},sort_keys=True,allow_nan=False))
    print("R13_MASS_RECEIPT_END")

if __name__=="__main__":
    main()
