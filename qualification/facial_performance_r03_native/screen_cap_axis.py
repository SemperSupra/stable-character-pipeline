"""Native cap-anchored axis screen; original fictional proxy only.

Separate axis orientation from endpoint translation. No scene save, selected
treatment, signed penetration, physiological or physical-contact acceptance.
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
from observe_surface import require

LEVELS = (-math.pi/6, 0., math.pi/6)
DESIGN = tuple(itertools.product(LEVELS, repeat=2))


def anchored(matrix, cap, pitch, yaw):
    return (Matrix.Translation(cap) @ Matrix.Rotation(yaw, 4, "Z")
            @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Translation(-cap) @ matrix)


def close_vec(a, b):
    return (Vector(a)-Vector(b)).length <= 2e-6


def same(a, b):
    for k in ("mouth_cap_world_m", "far_cap_world_m", "jaw_pivot_world_m"):
        require(close_vec(a[k], b[k]), "REFERENCE_COORDINATE_DRIFT")
    for lip in ("upper", "lower"):
        x,y = a["lips"][lip],b["lips"][lip]
        require(close_vec(x["mesh_vertex_centroid_world_m"], y["mesh_vertex_centroid_world_m"]),
                "LIP_COORDINATE_DRIFT")
        require(x["region_overlap_candidate_counts"] == y["region_overlap_candidate_counts"],
                "REFERENCE_CANDIDATE_DRIFT")
        require(all(abs(x["region_sampled_min_m"][k]-v)<=2e-6
                    for k,v in y["region_sampled_min_m"].items()), "REFERENCE_DISTANCE_DRIFT")


def controls():
    cap=Vector((.4,.2,.3))
    far=cap+Vector((0.,0.,.5))
    identity=Matrix.Identity(4)
    require(close_vec(anchored(identity,cap,0.,0.)@far,far),"ZERO_ORACLE")
    pitch=anchored(identity,cap,math.pi/2,0.)
    require(close_vec(pitch@cap,cap),"ANCHOR_ORACLE")
    require(close_vec(pitch@far,cap+Vector((0.,-.5,0.))),"AXIS_ORACLE")
    wrong=Matrix.Rotation(math.pi/2,4,"X")
    require(not close_vec(wrong@cap,cap),"UNANCHORED_NEGATIVE_CONTROL")
    require(len(DESIGN)==len(set(DESIGN))==9,"FACTORIAL_COVERAGE")
    print("R03_CAP_AXIS_CONTROLS_PASS 5")


def run(root, fixture):
    blend=root/"synthetic_face_r03.blend"
    regional=root/"cap_shaft_diagnostic.json"
    raw=blend.read_bytes()
    source=fixture.read_bytes()
    regraw=regional.read_bytes()
    packet=json.loads(regraw)
    # Bind the actual artifact bytes before reusing its reference rows.
    require(packet["blend_sha256"]==hashlib.sha256(raw).hexdigest(),"BLEND_BINDING")
    require(packet["fixture_sha256"]==hashlib.sha256(source).hexdigest(),"FIXTURE_BINDING")
    for key,name in (("witness_sha256","evaluated_surface_observation.json"),
                     ("doe_sha256","bilateral_factor_screen.json")):
        require(packet[key]==hashlib.sha256((root/name).read_bytes()).hexdigest(),"DEPENDENCY_BINDING")
    require(packet["physical_contact"]=="UNKNOWN" and packet["treatment_selected"] is False
            and packet["physical_or_activity_acceptance"] is False,"ACCEPTANCE_BOUNDARY")
    treatment=tuple(packet["diagnostic_treatment_only"])
    require(treatment==(-.04,.025,-.04),"UNEXPECTED_REFERENCE_TREATMENT")
    refs={row["sample"]:row for row in packet["records"] if tuple(row["factors"])==treatment}
    require(set(refs)==set(range(24000,42000,2000)) and len(packet["records"])==18,"REFERENCE_CLOCK")
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
    scene=bpy.context.scene
    rig=bpy.data.objects["R03_FaceRig"]
    jaw=rig.pose.bones["jaw"]
    straw,prop=(bpy.data.objects[n] for n in ("R03_Straw","R03_CupAssembly"))
    lips={n:bpy.data.objects[o] for n,o in (("upper","R03_UpperLip"),("lower","R03_LowerLip"))}
    rows=[]
    for sample,ref in sorted(refs.items()):
        scene.frame_set(sample//2000+1)
        pos,rot,basis=prop.location.copy(),jaw.rotation_euler.copy(),straw.matrix_basis.copy()
        original=diagnostics(straw,lips,rig,jaw)
        try:
            dz,dy,da=treatment
            prop.location=pos+Vector((0,dy,dz))
            jaw.rotation_euler=rot
            jaw.rotation_euler.x=rot.x+da
            reference=diagnostics(straw,lips,rig,jaw)
            same(reference,ref)
            matrix=straw.matrix_world.copy()
            cap=Vector(reference["mouth_cap_world_m"])
            far=Vector(reference["far_cap_world_m"])
            for pitch,yaw in DESIGN:
                transform=anchored(Matrix.Identity(4),cap,pitch,yaw)
                straw.matrix_world=anchored(matrix,cap,pitch,yaw)
                row=diagnostics(straw,lips,rig,jaw)
                require(close_vec(row["mouth_cap_world_m"],cap),"CAP_ANCHOR_DRIFT")
                require(close_vec(row["far_cap_world_m"],transform@far),"FAR_ENDPOINT_ORACLE")
                if pitch==yaw==0:
                    same(row,reference)
                for name in lips:
                    require(close_vec(row["lips"][name]["mesh_vertex_centroid_world_m"],
                                      reference["lips"][name]["mesh_vertex_centroid_world_m"]),
                            "INDEPENDENT_LIP_DRIFT")
                rows.append({"sample":sample,"factors":[pitch,yaw],**row})
        finally:
            prop.location=pos
            jaw.rotation_euler=rot
            straw.matrix_basis=basis
            same(diagnostics(straw,lips,rig,jaw),original)
    require(len(rows)==81,"OBSERVATION_COVERAGE")
    require(blend.read_bytes()==raw and regional.read_bytes()==regraw,"INPUT_MUTATED")
    summary=[]
    for factors in DESIGN:
        group=[r for r in rows if tuple(r["factors"])==factors]
        summary.append({"factors":list(factors),"lips":{
            n:{"worst_sampled_cap_min_m":max(r["lips"][n]["region_sampled_min_m"]["mouth_cap"] for r in group),
               "shaft_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["shaft"]>0 for r in group),
               "cap_candidate_frames":sum(r["lips"][n]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in group)}
            for n in lips}})
    return {"schema":"scp.r03.cap_anchored_axis_screen.v0","blend_sha256":hashlib.sha256(raw).hexdigest(),
            "fixture_sha256":hashlib.sha256(source).hexdigest(),"regional_sha256":hashlib.sha256(regraw).hexdigest(),
            "reference_translation_and_jaw":list(treatment),"factors":["world_x_rad","world_z_rad"],
            "levels":list(LEVELS),"records":rows,"summary":summary,
            "distance_semantics":"UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY",
            "overlap_semantics":"BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH",
            "physical_contact":"UNKNOWN","treatment_selected":False,"physical_or_activity_acceptance":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","fixture","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    controls()
    result=run(args.artifact,args.fixture)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("R03_CAP_AXIS_SCREEN",len(result["summary"]),len(result["records"]),"CONTACT_UNKNOWN")
    print(json.dumps(result["summary"],allow_nan=False))


if __name__=="__main__":
    main()
