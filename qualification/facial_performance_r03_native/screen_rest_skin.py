"""Native rest-position versus rigid jaw skin isolation on original fictional R03.
No treatment, new rig, pivot calibration, contact or physiological acceptance.
"""
import argparse
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from diagnose_cap_shaft import diagnostics
from observe_surface import evaluated, require
from screen_cap_axis import same, close_vec

LEVELS = (-.04, 0., .04)
DESIGN = tuple(itertools.product(LEVELS, (False, True)))
TOL = 3e-6


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_weights(obj, rig):
    require(len(obj.modifiers) == 1 and not obj.data.shape_keys, "UNEXPECTED_LOWER_STACK")
    mod = obj.modifiers[0]
    require(mod.type == "ARMATURE" and mod.object == rig and mod.show_viewport
            and mod.use_vertex_groups and not mod.vertex_group
            and not mod.use_bone_envelopes, "UNEXPECTED_SKIN")
    require(len(obj.vertex_groups) == 1 and obj.vertex_groups[0].name == "jaw",
            "UNEXPECTED_GROUP")
    require(all(len(v.groups) == 1 and v.groups[0].group == 0
                and abs(v.groups[0].weight-1.) < 1e-7
                for v in obj.data.vertices), "NOT_RIGID_JAW_WEIGHT")
    return mod


def error(actual, expected):
    require(len(actual) == len(expected) and bool(actual), "VERTEX_COVERAGE")
    errs = [(a-b).length for a,b in zip(actual,expected)]
    require(all(math.isfinite(e) for e in errs), "NONFINITE_ERROR")
    return max(errs)


def controls():
    p = Vector((0,2,0))
    pivot = Vector((0,1,0))
    transform = Matrix.Translation(pivot) @ Matrix.Rotation(math.pi/2,4,"X") @ Matrix.Translation(-pivot)
    require(error([transform@p],[Vector((0,1,1))]) < TOL, "ROTATION_ORACLE")
    require(error([transform@p],[p]) > .5, "SKIN_BYPASS_NEGATIVE")
    require(error([transform@p],[Matrix.Rotation(math.pi/2,4,"X")@p]) > .5,
            "WRONG_PIVOT_NEGATIVE")
    try:
        error([p],[])
    except ValueError as exc:
        require(str(exc) == "VERTEX_COVERAGE", "WRONG_CONTROL_ERROR")
    else:
        raise ValueError("MISSING_VERTEX_ACCEPTED")
    print("R03_REST_SKIN_CONTROLS_PASS 4")


def run(root, fixture):
    paths = {k: root/v for k,v in (
        ("blend","synthetic_face_r03.blend"),("axis","cap_axis_screen.json"),
        ("regional","cap_shaft_diagnostic.json"),("witness","evaluated_surface_observation.json"),
        ("doe","bilateral_factor_screen.json"))}
    raw = {k:v.read_bytes() for k,v in paths.items()}
    source = fixture.read_bytes()
    axis = json.loads(raw["axis"])
    regional = json.loads(raw["regional"])
    require(axis["schema"] == "scp.r03.cap_anchored_axis_screen.v0"
            and axis["blend_sha256"] == digest(raw["blend"])
            and axis["fixture_sha256"] == digest(source)
            and axis["regional_sha256"] == digest(raw["regional"]), "AXIS_BINDING")
    require(regional["witness_sha256"] == digest(raw["witness"])
            and regional["doe_sha256"] == digest(raw["doe"])
            and regional["blend_sha256"] == digest(raw["blend"])
            and regional["fixture_sha256"] == digest(source), "REGIONAL_BINDING")
    for p in (axis,regional):
        require(p["physical_contact"] == "UNKNOWN" and p["treatment_selected"] is False
                and p["physical_or_activity_acceptance"] is False, "ACCEPTANCE_BOUNDARY")
    treatment = tuple(axis["reference_translation_and_jaw"])
    require(treatment == (-.04,.025,-.04), "REFERENCE_TREATMENT")
    refs = {r["sample"]:r for r in axis["records"] if r["factors"] == [0.,0.]}
    require(len(axis["records"]) == 81 and set(refs) == set(range(24000,42000,2000)),
            "REFERENCE_CLOCK")
    bpy.ops.wm.open_mainfile(filepath=str(paths["blend"]),load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects["R03_FaceRig"]
    jaw = rig.pose.bones["jaw"]
    straw,prop = (bpy.data.objects[n] for n in ("R03_Straw","R03_CupAssembly"))
    lips = {n:bpy.data.objects[o] for n,o in (("upper","R03_UpperLip"),("lower","R03_LowerLip"))}
    low = lips["lower"]
    mod = validate_weights(low,rig)
    rest = [v.co.copy() for v in low.data.vertices]
    rows = []
    for sample,ref in sorted(refs.items()):
        scene.frame_set(sample//2000+1)
        pos,rot = prop.location.copy(),jaw.rotation_euler.copy()
        original = diagnostics(straw,lips,rig,jaw)
        try:
            dz,dy,da = treatment
            prop.location = pos+Vector((0,dy,dz))
            jaw.rotation_euler = rot
            jaw.rotation_euler.x = rot.x+da
            reference = diagnostics(straw,lips,rig,jaw)
            same(reference,ref)
            _,upper_reference,_ = evaluated(lips["upper"],bpy.context.evaluated_depsgraph_get())
            # Single unit-weight bone, no other modifiers: analytic rigid map.
            skin = rig.matrix_world @ jaw.matrix @ jaw.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
            obj_world = low.matrix_world.copy()
            for offset,enabled in DESIGN:
                shifted = [v+Vector((0,0,offset)) for v in rest]
                for vertex,co in zip(low.data.vertices,shifted):
                    vertex.co = co
                low.data.update()
                mod.show_viewport = enabled
                row = diagnostics(straw,lips,rig,jaw)
                dep = bpy.context.evaluated_depsgraph_get()
                _,actual,_ = evaluated(low,dep)
                _,upper,_ = evaluated(lips["upper"],dep)
                expected = [obj_world@v for v in shifted]
                if enabled:
                    expected = [skin@v for v in expected]
                err = error(actual,expected)
                require(err <= TOL,"RIGID_SKIN_VERTEX_ORACLE")
                require(error(upper,upper_reference)<=TOL,"UPPER_SURFACE_DRIFT")
                for k in ("mouth_cap_world_m","far_cap_world_m","jaw_pivot_world_m"):
                    require(close_vec(row[k],reference[k]),"FIXED_REFERENCE_DRIFT")
                if offset == 0. and enabled:
                    same(row,reference)
                rows.append({"sample":sample,"rest_local_z_offset_m":offset,
                             "jaw_skin_enabled":enabled,"vertex_count":len(actual),
                             "max_rigid_vertex_error_m":err,**row})
        finally:
            for vertex,co in zip(low.data.vertices,rest):
                vertex.co = co
            low.data.update()
            mod.show_viewport = True
            prop.location = pos
            jaw.rotation_euler = rot
            same(diagnostics(straw,lips,rig,jaw),original)
    require(len(rows) == 54, "DESIGN_COVERAGE")
    require(all(path.read_bytes() == raw[k] for k,path in paths.items())
            and fixture.read_bytes() == source, "INPUT_MUTATED")
    summary = []
    for offset,enabled in DESIGN:
        group = [r for r in rows if r["rest_local_z_offset_m"] == offset and r["jaw_skin_enabled"] == enabled]
        require(len(group) == 9,"CELL_COVERAGE")
        summary.append({"rest_local_z_offset_m":offset,"jaw_skin_enabled":enabled,
            "max_rigid_vertex_error_m":max(r["max_rigid_vertex_error_m"] for r in group),
            "lips":{n:{
                "worst_sampled_cap_min_m":max(r["lips"][n]["region_sampled_min_m"]["mouth_cap"] for r in group),
                "cap_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in group),
                "shaft_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["shaft"]>0 for r in group)}
                for n in lips}})
    return {"schema":"scp.r03.lower_lip_rest_skin_screen.v0",
            "input_sha256":{k:digest(v) for k,v in raw.items()},"fixture_sha256":digest(source),
            "reference_translation_and_jaw":list(treatment),"records":rows,"summary":summary,
            "distance_semantics":"UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY",
            "overlap_semantics":"BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH",
            "physical_contact":"UNKNOWN","treatment_selected":False,
            "physical_or_activity_acceptance":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","fixture","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    controls()
    result = run(args.artifact,args.fixture)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("R03_REST_SKIN_SCREEN",len(result["summary"]),len(result["records"]),"CONTACT_UNKNOWN")
    print(json.dumps(result["summary"],allow_nan=False))


if __name__ == "__main__":
    main()
