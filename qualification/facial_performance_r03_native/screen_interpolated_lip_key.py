"""Native three-anchor corrective shape-key screen; synthetic counterfactual, not a seal or rig adoption."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from diagnose_cap_shaft import diagnostics
from observe_surface import evaluated, require
from screen_cap_axis import same, close_vec
from screen_rest_skin import validate_weights, error, controls

LEVELS = (0., .5, 1.)
ANCHORS = (24000, 30000, 40000)
TOL = 3e-6


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def weights(sample):
    """Piecewise linear interpolation on the exact source clock; never extrapolate."""
    require(type(sample) is int and ANCHORS[0] <= sample <= ANCHORS[-1], "OUTSIDE_ANCHOR_DOMAIN")
    for left,right in zip(ANCHORS,ANCHORS[1:]):
        if left <= sample <= right:
            t = (sample-left)/(right-left)
            return tuple((1-t if a==left else t if a==right else 0.) for a in ANCHORS)
    raise RuntimeError("NO_BRACKET")


def interpolation_controls():
    for i,a in enumerate(ANCHORS):
        require(weights(a)==tuple(float(j==i) for j in range(len(ANCHORS))), "ANCHOR_WEIGHT")
    require(weights(27000)==(.5,.5,0.) and weights(35000)==(0.,.5,.5), "MIDPOINT")
    for s in (23999,40001,30000.,True):
        try:
            weights(s)
        except (ValueError,RuntimeError,AssertionError):
            continue
        raise RuntimeError("INVALID_SAMPLE_ACCEPTED")
    for s in range(24000,40001):
        w=weights(s)
        require(abs(sum(w)-1)<1e-12 and min(w)>=0. and max(w)<=1., "CONVEX_WEIGHTS")
    print("R03_INTERPOLATION_CONTROLS_PASS", 9, "DENSE", 16001)


def run(root, fixture):
    paths = {k: root/v for k,v in (
        ("blend","synthetic_face_r03.blend"),("axis","cap_axis_screen.json"),
        ("regional","cap_shaft_diagnostic.json"),("witness","evaluated_surface_observation.json"),
        ("doe","bilateral_factor_screen.json"),("rest_skin","lower_lip_rest_skin_screen.json"),
        ("static","static_lower_lip_key_screen.json"))}
    raw = {k:v.read_bytes() for k,v in paths.items()}
    source = fixture.read_bytes()
    packet = json.loads(raw["rest_skin"])
    require(packet["schema"] == "scp.r03.lower_lip_rest_skin_screen.v0"
            and packet["input_sha256"] == {k:sha(v) for k,v in raw.items() if k not in ("rest_skin","static")}
            and packet["fixture_sha256"] == sha(source), "REST_SKIN_BINDING")
    require(packet["physical_contact"] == "UNKNOWN" and packet["treatment_selected"] is False
            and packet["physical_or_activity_acceptance"] is False, "ACCEPTANCE_BOUNDARY")
    static = json.loads(raw["static"])
    require(static["schema"]=="scp.r03.static_lower_lip_key_screen.v0"
            and static["input_sha256"]=={k:sha(v) for k,v in raw.items() if k!="static"}
            and static["fixture_sha256"]==sha(source)
            and static["physical_contact"]=="UNKNOWN" and static["treatment_selected"] is False
            and static["physical_or_activity_acceptance"] is False, "STATIC_BINDING")
    treatment = tuple(packet["reference_translation_and_jaw"])
    require(treatment == (-.04,.025,-.04), "REFERENCE_TREATMENT")
    refs = {(r["sample"],r["jaw_skin_enabled"]):r for r in packet["records"]
            if r["rest_local_z_offset_m"] == 0.}
    samples = tuple(range(24000,42000,2000))
    require(len(packet["records"])==54 and set(refs)=={(s,e) for s in samples for e in (False,True)}, "REFERENCE_COVERAGE")
    bpy.ops.wm.open_mainfile(filepath=str(paths["blend"]),load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects["R03_FaceRig"]
    jaw = rig.pose.bones["jaw"]
    straw,prop = (bpy.data.objects[n] for n in ("R03_Straw","R03_CupAssembly"))
    lips = {n:bpy.data.objects[o] for n,o in (("upper","R03_UpperLip"),("lower","R03_LowerLip"))}
    low = lips["lower"]
    mod = validate_weights(low,rig)
    rest = [v.co.copy() for v in low.data.vertices]

    def reference():
        dz,dy,da = treatment
        prop.location += Vector((0,dy,dz))
        jaw.rotation_euler.x += da
        bpy.context.view_layer.update()
        return rig.matrix_world @ jaw.matrix @ jaw.bone.matrix_local.inverted() @ rig.matrix_world.inverted()

    # Freeze three local-space targets at training anchors only.
    # Held-out frames may evaluate these keys, but never derive new target coordinates.
    targets={}
    for anchor in ANCHORS:
        scene.frame_set(anchor//2000+1)
        pos,rot=prop.location.copy(),jaw.rotation_euler.copy()
        try:
            transform=reference()
            obj_world=low.matrix_world.copy()
            inv=obj_world.inverted() @ transform.inverted() @ obj_world
            targets[anchor]=[inv@v for v in rest]
        finally:
            prop.location=pos
            jaw.rotation_euler=rot
            bpy.context.view_layer.update()
    require(error(targets[ANCHORS[0]],rest)>.001, "DEGENERATE_CORRECTIVE_KEY")
    basis=low.shape_key_add(name="Basis",from_mix=False)
    keys={}
    for anchor in ANCHORS:
        key=low.shape_key_add(name=f"JawCounterdeformationResearch{anchor}",from_mix=False)
        for vertex,co in zip(key.data,targets[anchor]):
            vertex.co=co
        keys[anchor]=key
    require(error([v.co.copy() for v in basis.data],rest)<=TOL,"BASIS_MUTATED")
    edges=[tuple(e.vertices) for e in low.data.edges]
    require(bool(edges),"NO_MESH_EDGES")

    def neutral():
        for key in keys.values():
            key.value=0.

    rows = []
    for sample in samples:
        scene.frame_set(sample//2000+1)
        pos,rot = prop.location.copy(),jaw.rotation_euler.copy()
        original = diagnostics(straw,lips,rig,jaw)
        try:
            skin = reference()
            before = diagnostics(straw,lips,rig,jaw)
            same(before,refs[(sample,True)])
            dep = bpy.context.evaluated_depsgraph_get()
            _,upper_reference,_ = evaluated(lips["upper"],dep)
            obj_world = low.matrix_world.copy()
            w=weights(sample)
            target=[sum((targets[a][i]*wa for a,wa in zip(ANCHORS,w)),Vector((0.,0.,0.))) for i in range(len(rest))]
            for alpha in LEVELS:
                for a,wa in zip(ANCHORS,w):
                    keys[a].value=alpha*wa
                bpy.context.view_layer.update()
                row = diagnostics(straw,lips,rig,jaw)
                dep = bpy.context.evaluated_depsgraph_get()
                _,actual,_ = evaluated(low,dep)
                _,upper,_ = evaluated(lips["upper"],dep)
                # Independent affine oracle, calculated in world space.
                posed = [skin@(obj_world@v) for v in rest]
                corrected = [skin@(obj_world@v) for v in target]
                expected = [(1-alpha)*a+alpha*b for a,b in zip(posed,corrected)]
                err = error(actual,expected)
                require(err<=TOL and mod.show_viewport,"STATIC_KEY_ORACLE")
                require(error(upper,upper_reference)<=TOL,"UPPER_SURFACE_DRIFT")
                for a,key in keys.items():
                    require(error([v.co.copy() for v in key.data],targets[a])<=TOL,"KEY_DRIFT")
                for k in ("mouth_cap_world_m","far_cap_world_m","jaw_pivot_world_m"):
                    require(close_vec(row[k],before[k]),"FIXED_REFERENCE_DRIFT")
                if alpha==0.:
                    same(row,refs[(sample,True)])
                if alpha==1. and sample in ANCHORS:
                    require(error(actual,[obj_world@v for v in rest])<=TOL,"ANCHOR_BYPASS_ORACLE")
                    same(row,refs[(sample,False)])
                # Negative: nonzero intervention at anchor must differ from zero key.
                if sample==ANCHORS[0] and alpha==1.:
                    require(error(actual,posed)>.001,"NOOP_KEY_ACCEPTED")
                edge_delta=[]
                for i,j in edges:
                    base=(posed[i]-posed[j]).length
                    if base>1e-8:
                        edge_delta.append(abs((actual[i]-actual[j]).length/base-1.))
                require(bool(edge_delta) and all(math.isfinite(x) for x in edge_delta),"EDGE_METRIC_INVALID")
                bypass=[obj_world@v for v in rest]
                rows.append({"sample":sample,"key_value":alpha,"held_out":sample not in ANCHORS,
                             "anchor_weights":w,"max_edge_relative_change":max(edge_delta),
                             "max_bypass_vertex_residual_m":error(actual,bypass),
                             "max_affine_vertex_error_m":err,**row})
        finally:
            neutral()
            prop.location=pos
            jaw.rotation_euler=rot
            bpy.context.view_layer.update()
            same(diagnostics(straw,lips,rig,jaw),original)
    require(len(rows)==27,"DESIGN_COVERAGE")
    # Off-phase neutral replay: key must have zero effect on every other source frame.
    for sample in sorted(set(range(0,96000,2000))-set(samples)):
        scene.frame_set(sample//2000+1)
        neutral()
        bpy.context.view_layer.update()
        _,actual,_ = evaluated(low,bpy.context.evaluated_depsgraph_get())
        skin = rig.matrix_world @ jaw.matrix @ jaw.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
        require(error(actual,[skin@(low.matrix_world@v) for v in rest])<=TOL,"NEUTRAL_REPLAY")
    require(all(path.read_bytes()==raw[k] for k,path in paths.items()) and fixture.read_bytes()==source,"INPUT_MUTATED")
    summary=[]
    for alpha in LEVELS:
        group=[r for r in rows if r["key_value"]==alpha]
        summary.append({"key_value":alpha,"lips":{n:{
            "worst_sampled_cap_min_m":max(r["lips"][n]["region_sampled_min_m"]["mouth_cap"] for r in group),
            "cap_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in group),
            "shaft_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["shaft"]>0 for r in group)}
            for n in lips}})
    return {"schema":"scp.r03.interpolated_lower_lip_key_screen.v0","input_sha256":{k:sha(v) for k,v in raw.items()},
            "fixture_sha256":sha(source),"anchor_samples":ANCHORS,"held_out_samples":6,
            "off_phase_neutral_frames":39,"records":rows,"summary":summary,
            "distance_semantics":"UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY",
            "overlap_semantics":"BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH",
            "physical_contact":"UNKNOWN","treatment_selected":False,"physical_or_activity_acceptance":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","fixture","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    controls()
    interpolation_controls()
    result=run(args.artifact,args.fixture)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("R03_INTERPOLATED_KEY_SCREEN",len(result["records"]),"OFF_PHASE",result["off_phase_neutral_frames"],"CONTACT_UNKNOWN")
    print(json.dumps(result["summary"],allow_nan=False))


if __name__=="__main__":
    main()
