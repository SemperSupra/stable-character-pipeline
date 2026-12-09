"""Native hard versus smooth phase-gate experiment; synthetic counterfactual only."""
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


# Experimental envelope: compare a hard gate, an anticipatory ramp,
# and an in-phase ramp; neither ramp is an observed physiological event.
def smooth(t):
    t = max(0., min(1., t))
    return t*t*(3.-2.*t)


def gate_weights(sample, mode, bounds, interpolation=None):
    a,b,c,d = bounds
    require(type(sample) is int and 0 <= sample < 96000, "GATE_CLOCK")
    require(mode in ("hard","pre","in"), "GATE_MODE")
    require((a,b,c,d)==(24000,30000,42000,52000), "GATE_FIXTURE")
    s = max(ANCHORS[0], min(ANCHORS[-1], sample))
    require(interpolation in (None, "linear", "smooth"), "ANCHOR_INTERPOLATION")
    if interpolation is None:
        interpolation = "linear" if mode == "hard" else "smooth"
    if mode == "hard":
        gain = float(a <= sample < c)
    else:
        start,full = (12000,a) if mode=="pre" else (a,b)
        gain = smooth((sample-start)/(full-start))*smooth((d-sample)/(d-c))
    if interpolation == "linear":
        return tuple(gain*x for x in weights(s))
    # Internal interpolation is independent of the phase envelope.
    for left,right in zip(ANCHORS,ANCHORS[1:]):
        if left <= s <= right:
            t = smooth((s-left)/(right-left))
            return tuple(gain*(1-t if k==left else t if k==right else 0.) for k in ANCHORS)
    raise RuntimeError("NO_GATE_BRACKET")


def gate_controls(bounds):
    for mode in ("pre","in"):
        for s in range(96000):
            w = gate_weights(s,mode,bounds)
            require(min(w)>=0 and sum(w)<=1.+1e-12,"GATE_CONVEX")
        for s in (0,52000,95999):
            require(gate_weights(s,mode,bounds)==(0.,0.,0.),"GATE_NEUTRAL")
        for s in (24000,30000,40000,42000,52000):
            l,m,r = (gate_weights(s+j,mode,bounds) for j in (-1,0,1))
            require(max(abs(x-2*y+z) for x,y,z in zip(l,m,r))<1e-6,"GATE_SLOPE_JUMP")
    require(sum(gate_weights(24000,"pre",bounds))==1 and sum(gate_weights(24000,"in",bounds))==0,"DISTINCT_HYPOTHESES")
    # Positive witness of the old hard gate discontinuity.
    require(sum(gate_weights(23999,"hard",bounds))==0 and sum(gate_weights(24000,"hard",bounds))==1,"HARD_GATE_RED_LOST")
    for s,mode in ((-1,"pre"),(96000,"pre"),(True,"pre"),(24000,"invalid")):
        try: gate_weights(s,mode,bounds)
        except (ValueError,RuntimeError,AssertionError): continue
        raise RuntimeError("INVALID_GATE_ACCEPTED")
    print("R03_GATE_MATH_PASS", "dense_samples_per_ramp",96000)


def factorial_controls(bounds):
    # The envelope (sum of weights) must not change with anchor smoothing.
    for mode in ("hard", "pre", "in"):
        for sample in range(96000):
            linear = gate_weights(sample, mode, bounds, "linear")
            curved = gate_weights(sample, mode, bounds, "smooth")
            require(min(linear+curved)>=0 and max(linear+curved)<=1.+1e-12, "FACTOR_WEIGHT_RANGE")
            require(abs(sum(linear)-sum(curved))<1e-12, "FACTOR_ENVELOPE_CONFOUNDED")
            require(gate_weights(sample, mode, bounds)==(linear if mode=="hard" else curved), "LEGACY_REPLAY")
        for sample in ANCHORS:
            require(gate_weights(sample, mode, bounds, "linear")==gate_weights(sample, mode, bounds, "smooth"), "FACTOR_ANCHOR_DRIFT")
        require(gate_weights(32500, mode, bounds, "linear")!=gate_weights(32500, mode, bounds, "smooth"), "FACTOR_COLLAPSED")
    require(sum(gate_weights(23999,"hard",bounds,"smooth"))==0 and sum(gate_weights(24000,"hard",bounds,"smooth"))==1, "HARD_GATE_RED_LOST")
    try:
        gate_weights(30000,"pre",bounds,"invalid")
    except (ValueError,RuntimeError,AssertionError):
        pass
    else:
        raise RuntimeError("INVALID_INTERPOLATION_ACCEPTED")
    print("R03_FACTORIAL_MATH_PASS", 288000)


def run(root, fixture, factorial=False, vertex_witness=None, interleaved=False, prop_witness=None):
    require(not interleaved or (factorial and vertex_witness is not None and prop_witness is not None), "INTERLEAVED_MODE")
    stride = 250 if interleaved else 500
    # Deliberately retain the same first/last sampled source times as the coarse run.
    clocks = range(0, 95501, 250) if interleaved else range(0, 96000, 500)
    prop_seen = set()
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

    from phase_schedule import lip_bounds
    bounds = lip_bounds(json.loads(source))
    gate_controls(bounds)
    if factorial:
        factorial_controls(bounds)
    prior = root/"interpolated_lower_lip_key_screen.json"
    previous = json.loads(prior.read_bytes())
    require(previous["input_sha256"]=={k:sha(v) for k,v in raw.items()}
            and previous["fixture_sha256"]==sha(source)
            and previous["physical_contact"]=="UNKNOWN"
            and previous["treatment_selected"] is False
            and previous["physical_or_activity_acceptance"] is False,"INTERPOLATION_BINDING")
    prior_raw = prior.read_bytes()
    rows=[]
    # 96 Hz (500 source samples): measure the actual evaluated mesh and the
    # correction-induced displacement separately from baseline animation.
    treatments = [(mode, interpolation) for mode in ("hard","pre","in") for interpolation in ("linear","smooth")] if factorial else [(mode,None) for mode in ("hard","pre","in")]
    for mode,interpolation in treatments:
        last=None
        for sample in clocks:
            scene.frame_set(sample//2000+1,subframe=(sample%2000)/2000.)
            pos,rot=prop.location.copy(),jaw.rotation_euler.copy()
            original=diagnostics(straw,lips,rig,jaw)
            try:
                skin=reference()
                before=diagnostics(straw,lips,rig,jaw)
                obj_world=low.matrix_world.copy()
                dep=bpy.context.evaluated_depsgraph_get()
                _,base,base_triangles=evaluated(low,dep)
                _,upper_base,_=evaluated(lips["upper"],dep)
                if interleaved and sample not in prop_seen:
                    local,world,faces=evaluated(straw,dep)
                    prop_witness.append({"sample":sample,"world_vertices_m":[list(v) for v in world],
                                         "local_z_m":[v.z for v in local],"triangles":faces})
                    prop_seen.add(sample)
                w=gate_weights(sample,mode,bounds,interpolation)
                for a,wa in zip(ANCHORS,w): keys[a].value=wa
                bpy.context.view_layer.update()
                dep=bpy.context.evaluated_depsgraph_get()
                _,actual,actual_triangles=evaluated(low,dep)
                require(base_triangles==actual_triangles,"GATE_TOPOLOGY_DRIFT")
                _,upper,_=evaluated(lips["upper"],dep)
                expected=[skin@(obj_world@(v+sum(((targets[a][i]-v)*wa for a,wa in zip(ANCHORS,w)),Vector((0.,0.,0.))))) for i,v in enumerate(rest)]
                require(error(actual,expected)<=TOL and mod.show_viewport,"GATE_NATIVE_ORACLE")
                require(error(upper,upper_base)<=TOL,"GATE_UPPER_DRIFT")
                row=diagnostics(straw,lips,rig,jaw)
                for k in ("mouth_cap_world_m","far_cap_world_m","jaw_pivot_world_m"):
                    require(close_vec(row[k],before[k]),"GATE_PROP_DRIFT")
                if sum(w)==0: require(error(actual,base)<=TOL,"GATE_ZERO_EFFECT")
                displacement=[a-b for a,b in zip(actual,base)]
                # Difference of correction displacements, not total physical velocity.
                speed=None if last is None else error(displacement,last)*(48000./stride)
                last=displacement
                strain=[abs((actual[i]-actual[j]).length/(base[i]-base[j]).length-1.) for i,j in edges if (base[i]-base[j]).length>1e-8]
                require(bool(strain) and all(math.isfinite(x) for x in strain),"GATE_STRAIN")
                if vertex_witness is not None:
                    vertex_witness.append({"mode":mode,"interpolation":interpolation,"sample":sample,
                                           "baseline":[list(v) for v in base],"corrected":[list(v) for v in actual],
                                           "edges":[list(e) for e in edges],
                                           "triangles":[list(t) for t in actual_triangles]})
                rows.append({"mode":mode,**({"interpolation":interpolation} if factorial else {}),"sample":sample,"weights":w,"correction_velocity_max_m_s":speed,
                             "max_edge_relative_change":max(strain),"baseline_lips":before["lips"],**row})
            finally:
                neutral()
                prop.location=pos
                jaw.rotation_euler=rot
                bpy.context.view_layer.update()
                same(diagnostics(straw,lips,rig,jaw),original)
    require(len(rows)==len(clocks)*len(treatments),"GATE_COVERAGE")
    require(not interleaved or len(prop_seen)==len(clocks),"INTERLEAVED_PROP_COVERAGE")
    require(all(path.read_bytes()==raw[k] for k,path in paths.items()) and fixture.read_bytes()==source and prior.read_bytes()==prior_raw,"GATE_INPUT_MUTATED")
    summary=[]
    for mode,interpolation in treatments:
        group=[r for r in rows if r["mode"]==mode and (not factorial or r["interpolation"]==interpolation)]
        phase=[r for r in group if bounds[0]<=r["sample"]<bounds[2]]
        summary.append({"mode":mode,**({"interpolation":interpolation} if factorial else {}),"worst_lower_cap_m":max(r["lips"]["lower"]["region_sampled_min_m"]["mouth_cap"] for r in phase),
                        "lower_cap_candidate_samples":sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["mouth_cap"]>0 for r in phase),
                        "lower_shaft_candidate_samples":sum(r["lips"]["lower"]["region_overlap_candidate_counts"]["shaft"]>0 for r in group),
                        "peak_correction_velocity_m_s":max(r["correction_velocity_max_m_s"] for r in group if r["correction_velocity_max_m_s"] is not None),
                        "peak_relative_edge_change":max(r["max_edge_relative_change"] for r in group)})
    return {"schema":"scp.r03.envelope_anchor_interleaved.v0" if interleaved else "scp.r03.envelope_anchor_factorial.v0" if factorial else "scp.r03.continuous_gate_screen.v0","input_sha256":{**{k:sha(v) for k,v in raw.items()},"interpolated":sha(prior_raw)},
            "fixture_sha256":sha(source),"sample_stride":stride,"records":rows,"summary":summary,
            "physical_contact":"UNKNOWN","treatment_selected":False,"physical_or_activity_acceptance":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","fixture","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--factorial",action="store_true",help="Cross three phase envelopes with two internal interpolation functions")
    parser.add_argument("--interleaved",action="store_true",help="Sample native half-clock geometry on same endpoints, separate witness")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    require(not args.interleaved or (args.factorial and args.out.name=="envelope_anchor_interleaved.json"),"INTERLEAVED_OUTPUT")
    vertices=[] if args.factorial else None
    props=[] if args.interleaved else None
    result=run(args.artifact,args.fixture,args.factorial,vertices,args.interleaved,props)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    if vertices is not None:
        witness={"schema":"scp.r03.interleaved_vertex_witness.v0" if args.interleaved else "scp.r03.factorial_vertex_witness.v0","packet_sha256":sha(args.out.read_bytes()),
                 "coordinate_space":"world_m","sample_stride":result["sample_stride"],"records":vertices,
                 "physical_contact":"UNKNOWN","physical_or_activity_acceptance":False}
        if args.interleaved:
            witness["prop_witness"]=props
        name="interleaved_vertex_witness.json" if args.interleaved else "factorial_vertex_witness.json"
        with (args.out.parent/name).open("x",encoding="utf-8") as f:
            json.dump(witness,f,separators=(",",":"),allow_nan=False)
            f.write("\n")
    print("R03_CONTINUOUS_GATE_SCREEN",len(result["records"]),json.dumps(result["summary"],allow_nan=False))


if __name__=="__main__":
    main()
