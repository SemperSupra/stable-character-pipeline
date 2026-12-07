"""Independent static double-support intervention check. Not a biped solver."""
import hashlib
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r009-paired-envelope"))
from paired_envelope import audit,load,need

WINDOWS=[[40,80]]
EPS=1e-6

def read_bound(root,label):
    p=load(root/(label+".json"))
    digest=hashlib.sha256((root/(label+".blend")).read_bytes()).hexdigest()
    need(p["scene_sha256"]==digest,"DOUBLE_SUPPORT_SCENE_DIGEST")
    return p

def peak(report,actor,side):
    return report["actors"][actor]["feet"][side]["max_induced_displacement_m"]["value"]

def check(ref,adverse,candidate):
    old=audit(ref,adverse,WINDOWS)
    new=audit(ref,candidate,WINDOWS)
    need(abs(peak(old,"a","R")-.03)<EPS,"DOUBLE_SUPPORT_ADVERSE_RETAINED")
    need(peak(new,"a","R")<EPS,"DOUBLE_SUPPORT_RIGHT")
    need(peak(new,"a","L")<EPS,"DOUBLE_SUPPORT_LEFT")
    need(len({p["scene_sha256"] for p in (ref,adverse,candidate)})==3,"DOUBLE_SUPPORT_DISTINCT_SCENES")
    for x,y in zip(adverse["rows"],candidate["rows"]):
        need(x["actors"]["a"]["markers"]==y["actors"]["a"]["markers"],"DOUBLE_SUPPORT_BODY_CHANGED")
        need(x["actors"]["b"]==y["actors"]["b"],"DOUBLE_SUPPORT_CONTROL_CHANGED")
    need(abs(new["actors"]["a"]["markers"]["root"]["max_induced_displacement_m"]["value"]-.03)<EPS,"DOUBLE_SUPPORT_ROOT")
    need(new["samples"]==1600 and new["edges"]==1599,"DOUBLE_SUPPORT_CLOCK")
    need(new["status"]=="HOLD_DIAGNOSTIC_ONLY" and new["physical_contact_accepted"] is False,"DOUBLE_SUPPORT_HOLD")
    return dict(status="PASS_NARROW_STATIC_DOUBLE_SUPPORT_PROXY", samples=new["samples"],
                adverse_right_m=peak(old,"a","R"), candidate_right_m=peak(new,"a","R"),
                candidate_left_m=peak(new,"a","L"),candidate_scene_sha256=candidate["scene_sha256"],
                root_m=new["actors"]["a"]["markers"]["root"]["max_induced_displacement_m"]["value"],
                physical_contact_accepted=False, naturalness_accepted=False,mvp_accepted=False)

def main(root):
    ref=read_bound(root,"reference")
    adverse=read_bound(root,"quintic-20")
    candidate=read_bound(root,"double-support")
    result=check(ref,adverse,candidate)
    try:
        check(ref,adverse,adverse)
    except ValueError as exc:
        need(str(exc)=="DOUBLE_SUPPORT_RIGHT","DOUBLE_SUPPORT_WRONG_NEGATIVE")
    else:
        raise ValueError("DOUBLE_SUPPORT_NEGATIVE_FALSE_PASS")
    result["unilateral_negative_rejected"]=True
    print("R009_DOUBLE_SUPPORT",json.dumps(result,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main(Path(sys.argv[1]))
