"""Cold cap/shaft coordinate diagnostic for the original fictional R03 proxy.

Sampled unsigned distances and BVH candidate pairs are not a seal, signed
penetration, exact continuous clearance, or physiological acceptance.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from observe_surface import evaluated, nearest, require, tree
from verify_surface import assess, read
from screen_bilateral import measure, same
from verify_bilateral import assess as assess_doe


def classify(local, faces):
    hi, lo = max(v.z for v in local), min(v.z for v in local)
    require(hi-lo > 2e-6, "DEGENERATE_AXIS")
    result = {"mouth_cap": [], "far_cap": [], "shaft": []}
    for i, face in enumerate(faces):
        zs = [local[j].z for j in face]
        name = ("mouth_cap" if all(abs(z-hi) <= 1e-6 for z in zs) else
                "far_cap" if all(abs(z-lo) <= 1e-6 for z in zs) else "shaft")
        result[name].append(i)
    require(all(result.values()), "MISSING_SURFACE_REGION")
    return result


def centroid(vs):
    return sum(vs, Vector((0, 0, 0)))/len(vs)


def controls():
    vs = [Vector(v) for v in [(0,0,1),(1,0,1),(0,1,1),
                               (0,0,0),(1,0,0),(0,1,0)]]
    faces = [(0,1,2),(3,4,5),(0,1,3)]
    groups = classify(vs, faces)
    require(groups == {"mouth_cap":[0],"far_cap":[1],"shaft":[2]}, "REGION_ORACLE")
    target = tree([Vector(v) for v in [(0,0,.4),(1,0,.4),(0,1,.4)]], [(0,1,2)])
    require(abs(nearest(target, Vector((.2,.2,1)))-.6)<1e-6
            and abs(nearest(target,Vector((.2,.2,.4))))<1e-6, "SAMPLE_ORACLE")
    for vertices, triangles, code in ((vs, faces[:2], "MISSING_SURFACE_REGION"),
            ([Vector((v.x,v.y,0)) for v in vs], faces, "DEGENERATE_AXIS")):
        try:
            classify(vertices, triangles)
        except ValueError as exc:
            require(str(exc)==code, "WRONG_CONTROL_ERROR")
        else:
            raise ValueError("BAD_REGION_ACCEPTED")
    print("R03_CAP_SHAFT_CONTROLS_PASS 4")


def diagnostics(straw, lips, rig, jaw):
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    local, world, faces = evaluated(straw, dep)
    groups = classify(local, faces)
    hi, lo = max(v.z for v in local), min(v.z for v in local)
    ends = [centroid([w for v,w in zip(local,world) if abs(v.z-z)<=1e-6])
            for z in (lo,hi)]
    axis = (ends[1]-ends[0]).normalized()
    st = tree(world, faces)
    # Use triangle centroids to sample the shaft interior, not just rim vertices.
    samples = {region: [centroid([world[j] for j in faces[i]]) for i in ids]
               for region,ids in groups.items()}
    for region,z in (("mouth_cap",hi),("far_cap",lo)):
        samples[region].extend(w for v,w in zip(local,world) if abs(v.z-z)<=1e-6)
        samples[region].append(ends[1] if region=="mouth_cap" else ends[0])
    out = {"mouth_cap_world_m": list(ends[1]), "far_cap_world_m": list(ends[0]),
           "jaw_pivot_world_m": list(rig.matrix_world @ jaw.head), "lips":{}}
    for name,obj in lips.items():
        _,verts,triangles = evaluated(obj,dep)
        surf = tree(verts,triangles)
        c = centroid(verts)
        relative = c-ends[1]
        pairs = st.overlap(surf)
        out["lips"][name] = {
            "mesh_vertex_centroid_world_m":list(c),
            "centroid_axial_from_mouth_cap_m":float(relative.dot(axis)),
            "centroid_radial_from_axis_m":float((relative-axis*relative.dot(axis)).length),
            "region_sampled_min_m":{r:min(nearest(surf,p) for p in points)
                                    for r,points in samples.items()},
            "reverse_lip_vertex_sampled_min_m":min(nearest(st,v) for v in verts),
            "region_overlap_candidate_counts":{r:sum(i in ids for i,j in pairs)
                                               for r,ids in groups.items()},
        }
        require(sum(out["lips"][name]["region_overlap_candidate_counts"].values())
                ==len(pairs), "CANDIDATE_PARTITION")
    return out


def run(blend, fixture, witness, doe):
    raw, source, wr, dr = (x.read_bytes() for x in (blend,fixture,witness,doe))
    packet = read(wr)
    phase = assess(packet,source,raw)
    design = assess_doe(json.loads(dr),packet,raw,wr)
    require(len(design["nondominated"])==1,"AMBIGUOUS_DIAGNOSTIC_TREATMENT")
    treatment = tuple(design["nondominated"][0]["factors"])
    require(treatment != (0.,0.,0.),"NO_NONZERO_DIAGNOSTIC_TREATMENT")
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects["R03_FaceRig"]
    jaw = rig.pose.bones["jaw"]
    straw,prop = (bpy.data.objects[n] for n in ("R03_Straw","R03_CupAssembly"))
    lips = {n:bpy.data.objects[o] for n,o in
            (("upper","R03_UpperLip"),("lower","R03_LowerLip"))}
    rows = []
    for sample in range(phase["lip_phase_start_sample"],phase["lip_phase_end_exclusive_sample"],2000):
        scene.frame_set(sample//2000+1)
        pos,rot = prop.location.copy(),jaw.rotation_euler.copy()
        _,baseline = measure(straw,lips)
        try:
            for dz,dy,da in ((0.,0.,0.),treatment):
                prop.location = pos+Vector((0,dy,dz))
                jaw.rotation_euler = rot
                jaw.rotation_euler.x = rot.x+da
                row = diagnostics(straw,lips,rig,jaw)
                _,metrics = measure(straw,lips)
                for name in lips:
                    m = row["lips"][name]
                    require(m["region_sampled_min_m"]["mouth_cap"]<=metrics[name]["min_m"]+1e-6,
                            "CAP_SAMPLE_SUPERSET")
                    require(sum(m["region_overlap_candidate_counts"].values())==
                            metrics[name]["overlap_candidates"],"CANDIDATE_REPLAY")
                rows.append({"sample":sample,"factors":[dz,dy,da],**row})
        finally:
            prop.location = pos
            jaw.rotation_euler = rot
            _,restored = measure(straw,lips)
            require(same(restored,baseline),"RESTORATION_DRIFT")
    require(len(rows)==18,"FRAME_COVERAGE")
    require(blend.read_bytes()==raw,"INPUT_MUTATED")
    return {"schema":"scp.r03.cap_shaft_diagnostic.v0",
            "blend_sha256":hashlib.sha256(raw).hexdigest(),
            "fixture_sha256":hashlib.sha256(source).hexdigest(),
            "witness_sha256":hashlib.sha256(wr).hexdigest(),
            "doe_sha256":hashlib.sha256(dr).hexdigest(),
            "diagnostic_treatment_only":list(treatment),"records":rows,
            "distance_semantics":"UNSIGNED_SAMPLED_POINT_TO_TRIANGLE_ONLY",
            "overlap_semantics":"BVH_TRIANGLE_PAIR_CANDIDATES_NOT_SIGNED_DEPTH",
            "physical_contact":"UNKNOWN","treatment_selected":False,
            "physical_or_activity_acceptance":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("blend","fixture","witness","doe","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    controls()
    result = run(args.blend,args.fixture,args.witness,args.doe)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("R03_CAP_SHAFT_DIAGNOSTIC",len(result["records"]),"CONTACT_UNKNOWN")


if __name__=="__main__":
    main()
