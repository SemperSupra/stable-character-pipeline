"""Independent replay of sampled sleeve motion. A negative scientific result is retained."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import clearance
import design
from robust import experiment
import pattern

sys.path.append(str(Path(__file__).resolve().parent.parent/"wearable-r37-replay"))
from attachment import require, unique
from validation import identical, vector, close

TOL = 1e-6
AXIAL = [(i,i+24) for i in range(240)]
HOOP = [(i, i-23 if i%24==23 else i+1) for i in range(264)]


def triangle_check(faces, triangles):
    require(len(triangles)==480, "triangle count")
    for j,(a,b,c,d) in enumerate(faces):
        p,q = triangles[2*j:2*j+2]
        require(len(p)==len(q)==3 and all(type(i) is int for i in p+q), "indices")
        require((p,q) in (([a,b,c],[a,c,d]), ([a,b,d],[b,c,d])), "triangle winding/order")


def setup(data, case, version):
    require(data["schema"]=="sleeve/1" and identical(data["case"],case)
            and identical(data["blender"],version), "version or case")
    require(data["fps"]==24 and close(data["units_m"],1.) and vector(data["gravity"],3)
            and math.dist(data["gravity"],(0,0,-9.81))<TOL, "clock, axes or scale")
    v,faces,pins = experiment.shell(case)
    body = design.support(experiment.surface(case,1))[1]
    require(identical(data["faces"],faces) and identical(data["support_faces"],body)
            and identical(data["pins"],pins), "unbound ordered geometry")
    p = data["settings"]
    require(p["quality"]==12 and p["vertex_group_mass"]=="Upper rim" and close(p["mass"],.01)
            and all(close(p[k+"_stiffness"],target) for k,target in (
                ("bending",.3), ("shear",5), ("tension",15), ("compression",15))), "solver settings")
    require(data["collider"] is True and data["collision"] is (case["variant"]!="off")
            and close(data["distance_m"],.0015) and close(data["thickness_m"],.0015)
            and data["collision_quality"]==5, "contact settings")
    require(len(data["frames"])==72, "frame census")
    return v,faces,pins


def check_skin(case, frame, skin):
    profile = experiment.surface(case, frame)
    require(len(skin)==len(profile)*48 and all(vector(p,3) for p in skin), "support census")
    # Independent material-coordinate check catches a phase/rotation swap even
    # when radius and the visible silhouette do not change.
    theta = 0 if case["variant"]=="still" else .08*math.sin(math.pi*(frame-1)/18)
    error = 0.
    for i, (x,y,z) in enumerate(skin):
        height, radius = profile[i//48]
        angle = math.atan2(y,x)
        delta = math.remainder(angle-theta-(i%48)*math.pi/24, math.tau)
        error = max(error, math.hypot(math.hypot(x,y)-radius, radius*delta, z-height))
    require(error<TOL, f"support drift at {frame}")
    return profile, theta, error


def summarize(case, data, version):
    v, faces, pins = setup(data,case,version)
    rows = []
    rest = {k:[(i,j,math.dist(v[i],v[j])) for i,j in pairs]
            for k,pairs in (("axial",AXIAL),("hoop",HOOP))}
    for f, r in enumerate(data["frames"],1):
        require(type(r["frame"]) is int and r["frame"]==f, "clock")
        profile, theta, error = check_skin(case,f,r["skin"])
        points = r["xyz"]
        require(len(points)==len(v) and all(vector(x,3) for x in points), "cloth census")
        if f==1:
            require(max(map(math.dist,points,v))<TOL, "changed rest geometry")
        world = experiment.error(points,v,pins,0.)
        local = experiment.error(points,v,pins,theta)
        drift = local if case.get("rim") in ("follow","corrected") else world
        # The two moving boundary trials are measurements. Preserve failures
        # against the same 10 µm criterion and report them per case.
        if case.get("rim") not in ("follow","corrected"):
            require(drift<1e-5, "detached rim")
        triangle_check(faces,r["triangles"])
        measure = clearance.measure(points,r["triangles"],profile)
        # Compare indexed material points, even when the sleeve has no contact.
        # This is relative motion, not a coefficient of friction or sliding contact.
        vertical = max(abs(points[i][2]-v[i][2]) for i in range(240))
        mismatch = max(abs(math.remainder(math.atan2(y,x)-theta-(i%24)*math.pi/12,math.tau))
                       for i,(x,y,z) in enumerate(points[:240]))
        strain = {}
        for direction, edges in rest.items():
            eps = [math.dist(points[i],points[j])/length-1 for i,j,length in edges]
            strain[direction] = [min(eps),max(eps)]
        rows.append(dict(frame=f, pin_m=drift, migration_m=vertical, rotation_rad=mismatch,
                         strain=strain, skin_error_m=error, **measure))
        if "rim" in case:
            rows[-1].update(world_rim_m=world, rotating_rim_m=local)
    worst = min(rows,key=lambda x:x["gap_m"])
    return dict(case=case, minimum_gap_m=worst["gap_m"], worst_frame=worst["frame"],
                worst_face=worst["triangle"], first_negative=next(
                    (r["frame"] for r in rows if r["gap_m"] < -TOL),None),
                negative_frames=sum(r["gap_m"] < -TOL for r in rows),
                vertex_misses=sum(r["gap_m"] < -TOL and r["vertex_gap_m"]>TOL for r in rows),
                ambiguous_frames=sum(abs(r["gap_m"])<=TOL for r in rows),
                peak_pin_m=max(r["pin_m"] for r in rows),
                peak_migration_m=max(r["migration_m"] for r in rows),
                peak_relative_rotation_rad=max(r["rotation_rad"] for r in rows),
                peak_absolute_strain={k:max(abs(e) for r in rows for e in r["strain"][k])
                                      for k in rest},
                pulses=[min(r["gap_m"] for r in part) for part in (rows[:36],rows[36:])],
                samples=rows)


def replay(shape, directory, version, extended=False, matched=False):
    cases = experiment.plan(extended,matched)(shape)
    extended = extended or matched
    require(sorted(x.name for x in directory.iterdir())==sorted(c["id"]+".json" for c in cases),
            "missing or extra case")
    digests, results, histories = {}, {}, {}
    for c in cases:
        key = c["id"]
        payload = (directory/(key+".json")).read_bytes()
        digests[key] = hashlib.sha256(payload).hexdigest()
        data = json.loads(payload,object_pairs_hook=unique)
        results[key] = summarize(c,data,version)
        if extended:
            results[key]["rotating_pin_pass"] = max(
                r["rotating_rim_m"] for r in results[key]["samples"]) < 1e-5
        suffix = "-"+c["rim"] if extended else ""
        histories[c["method"]+"-"+c["variant"]+suffix] = [r["xyz"] for r in data["frames"]]
    def delta(a,b):
        return max(math.dist(x,y) for f,g in zip(histories[a],histories[b]) for x,y in zip(f,g))
    if matched:
        compare = {v+"_profile_adaptive_m":delta(f"profile-{v}-corrected",
                    f"adaptive-{v}-corrected") for v in experiment.MOTIONS}
    elif extended:
        compare = experiment.comparisons(delta)
    else:
        compare = dict(collision_delta_m=delta("profile-on","profile-off"))
    if not extended and shape=="regular":
        compare.update(repeat_delta_m=delta("adaptive-on","adaptive-repeat"),
                       twist_delta_m=delta("adaptive-on","adaptive-still"))
    return dict(schema="sleeve-observations/1", blender=version, shape=shape, sha256=digests,
                comparisons=compare, results=results, allowable_strain=None,
                scope="synthetic, sampled radial gap and material-coordinate motion only")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("shape",choices=design.SHAPES)
    cli.add_argument("directory",type=Path)
    cli.add_argument("--compatibility",action="store_true")
    cli.add_argument("--fit",action="store_true",help="verify the 15-case extension instead")
    cli.add_argument("--match",action="store_true",help="verify the matched comparison")
    args = cli.parse_args()
    version = [4,3,2] if args.compatibility else [5,2,5]
    print(json.dumps(replay(args.shape,args.directory,version,args.fit,args.match),sort_keys=True,allow_nan=False))
