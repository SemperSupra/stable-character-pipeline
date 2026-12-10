#!/usr/bin/env python3
"""R24 evaluated axial precision from fixed-cadence R22 coupon states."""
from decimal import Decimal as D, localcontext
import json
import math
from pathlib import Path
import statistics
import struct
import sys

PATH = Path(__file__).resolve().parent
HEAD = "77e4e4b0482f67d61e800e01ff89ecccb13b5d3c"
R22_BLOB = "f6ceae68060fe7ef52c16ab687d6ec4a1deabb08"
R22_RAW_SHA = "573a803cd811c85820171371e28e1bbe1beec9085268dbd3ac3496d0dafc9066"
R22_RESULT_SHA = "eb5b4af2c971dd29f3e3204cec522c7757919c18ce91b6494c4620727094c03f"
R20_BLOB = "7c40dc5f088ace1f7616f568ae6225198c0ae95e"
QUALITIES = (10, 20, 40)
STEP = .05
WIDTH = 7
CUT = 49
FIRST = 451


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def write(name, data):
    (PATH / name).write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


def f32(v):
    return struct.unpack(">f", struct.pack(">f", v))[0]


def radius(v):
    bits = struct.unpack(">I", struct.pack(">f", abs(v)))[0]
    upper = struct.unpack(">f", struct.pack(">I", bits+1))[0]
    return (D.from_float(upper)-D.from_float(abs(v)))/2


def norm(v):
    return sum(x*x for x in v).sqrt()


def capture():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PATH))
    import quality_factorial as r20
    r20.checked("quality_factorial.py", R20_BLOB, blob=True)
    r20.checked("third_resolution.py", R22_BLOB, blob=True)
    old = json.loads(r20.checked("r22_raw.json", R22_RAW_SHA))
    old_result = json.loads(r20.checked("r22_result.json", R22_RESULT_SHA))
    import third_resolution as r22
    frozen = json.loads(r20.checked("r20_raw.json", r22.RAW_SHA))
    r20.checked("small_bracket.py", r20.R19_BLOB, blob=True)
    import small_bracket as r19

    patched = r20.patch_quality(r20.checked("native_pair.py", r19.R18_BLOB, blob=True).decode())
    import hashlib
    need(hashlib.sha256(patched.encode()).hexdigest() == old["native_driver_sha256"], "pinned driver")
    import native_pair as r18
    exec(compile(patched, "native_pair.py (R20 quality argument)", "exec"), r18.__dict__)
    need(r18.bpy.app.build_hash.decode() == old["build_hash"]
         and (r18.NX,r18.NZ,r18.K,old["bracket"]) == (7,9,.085,STEP)
         and {k: list(v) for k,v in r18.LOADS.items()} == old["loads"], "same fixture")
    r18.FRAMES, r18.TAIL = 480, 150
    r18.SETTINGS = {"membrane-": (1.-STEP,1.), "membrane+": (1.+STEP,1.)}
    model, faces, pins = r18.source.fixture(7,9,"alternating")
    edges = [(a,b) for a,b in r18.source.c.structural_edges(faces) if b-a==WIDTH and a<CUT]
    active = CUT+WIDTH
    rest_edges = [math.dist(model[a], model[b]) for a,b in edges]
    need(len(edges)==CUT and pins==list(range(56,63)), "native edge configuration")
    points_native = r18.source.c.eval_points
    acquired = []

    for q in QUALITIES:
        cases = old["cases"] if q==40 else frozen["perturbations"][f"q{q}/p05"]
        need(not old_result["cells"][str(q)]["windows"]["horizon"]["discrimination"],
             "R22 full-window RED")
        for parameter in ("membrane-", "membrane+"):
            prior = next(c for c in cases if (c["setting"],c["load"],c["repeat"])
                         == (parameter,"axial",1))
            exported = []

            def observe(obj):
                world = points_native(obj)
                frame = r18.bpy.context.scene.frame_current
                if frame >= FIRST:
                    evaluated = obj.evaluated_get(r18.bpy.context.evaluated_depsgraph_get())
                    need(evaluated.matrix_world.is_identity, "identity world transform")
                    local = [tuple(v.co) for v in evaluated.data.vertices]
                    need(local == world and len(world)==63, "local evaluated coordinates differ")
                    exported.append([frame,world[:active]])
                return world

            r18.source.c.eval_points = observe
            try:
                case = r18.run(parameter,"axial",1,quality=q)
            finally:
                r18.source.c.eval_points = points_native
            need(case == {k:v for k,v in prior.items() if k not in ("clock","bracket")},
                 f"instrumentation changed exact prior receipt: q{q}/{parameter}")
            need([frame for frame,_ in exported] == list(range(FIRST,481)), "coordinate census")
            scene = r18.bpy.context.scene
            settings = r18.bpy.data.objects["NativeR18Coupon"].modifiers["NativeCloth"].settings
            actual = (scene.render.fps,scene.render.fps_base,scene.render.frame_map_old,
                      scene.render.frame_map_new,settings.time_scale,settings.quality)
            need(actual == (24,1.,100,100,1.,q), "fixed native clock")
            acquired.append(dict(quality=q, setting=parameter, frame_clock=actual, case=case, points=exported))

    write("coordinates.json", dict(captures=acquired, edges=edges, rest_edges=rest_edges,
                                  rest_sum=math.fsum(rest_edges), first_frame=FIRST, bracket=STEP,
                                  build_hash=old["build_hash"], checkpoint=HEAD, r22_blob=R22_BLOB,
                                  r22_raw_sha256=R22_RAW_SHA, r22_result_sha256=R22_RESULT_SHA,
                                  published_slopes={str(q):old_result["cells"][str(q)]["windows"]["late"]
                                                    ["raw_jacobian"][0][0] for q in QUALITIES},
                                  max_pin_m=max(c["case"]["max_pin_m"] for c in acquired)))


def scan(points, edges, rest_edges, rest_sum):
    need(all(f32(v)==v for p in points for v in p), "coordinate is not binary32-exact")
    lengths = [math.dist(points[a],points[b]) for a,b in edges]
    legacy = math.fsum(lengths)/rest_sum-1
    compensated = math.fsum(x-y for x,y in zip(lengths,rest_edges))/rest_sum
    vertices = [tuple(map(D.from_float,p)) for p in points]
    radii = [tuple(map(radius,p)) for p in points]
    total, generic, correction = D(0),D(0),D(0)
    for a,b in edges:
        delta = [y-x for x,y in zip(vertices[a],vertices[b])]
        error = [x+y for x,y in zip(radii[a],radii[b])]
        total += norm(delta)
        generic += norm(error)
        # For |edge|=dz+c, bound the derivatives of c over the roundoff box.
        x,y = (abs(value)+bound for value,bound in zip(delta[:2],error[:2]))
        z = delta[2]-error[2]
        need(z>0, "vertical edge interval loses direction")
        correction += (x*error[0]+y*error[1])/z + (x*x+y*y)*error[2]/(2*z*z)
    denom = D.from_float(rest_sum)
    exact = total/denom-1
    bottom = sum(r[2] for r in radii[:WIDTH])
    witness = []
    for sign in (-1,1):
        changed = list(vertices)
        for i in range(WIDTH):
            x,y,z = changed[i]
            w = z+sign*D(".98")*radii[i][2]
            need(f32(float(w))==points[i][2], "sub-ULP witness changed stored bytes")
            changed[i] = (x,y,w)
        witness.append(sum(norm([y-x for x,y in zip(changed[a],changed[b])])
                           for a,b in edges)/denom-1)
    return dict(legacy=legacy, compensated=compensated, exact=exact,
                generic=generic/denom, bottom_only=(bottom+correction)/denom,
                witness_interval=[min(witness),max(witness)])


def measure():
    raw = json.loads((PATH / "coordinates.json").read_bytes())
    edges, rests, denom = raw["edges"],raw["rest_edges"],raw["rest_sum"]
    data, pins = {}, None
    worst_frame = D(0)
    with localcontext() as context:
        context.prec = 70
        for trace in raw["captures"]:
            old_gauge = {f:e for f,e,_,_ in trace["case"]["tail"]}
            values = []
            for frame, points in trace["points"]:
                if pins is None:
                    pins = points[CUT:CUT+WIDTH]
                need(points[CUT:CUT+WIDTH] == pins, "same observed upper endpoints")
                row = scan(points,edges,rests,denom)
                need(row["legacy"] == old_gauge[frame], "exact legacy gauge")
                worst_frame=max(worst_frame, abs(D.from_float(row["legacy"])-row["exact"]))
                values.append(row)
            data[trace["quality"],trace["setting"]] = values

        combinations = {}
        for q in QUALITIES:
            lo,hi = (data[q,p] for p in ("membrane-","membrane+"))
            mean_dec = lambda a,k: sum(b[k] for b in a)/len(a)
            legacy = (statistics.mean(b["legacy"] for b in hi)-statistics.mean(b["legacy"] for b in lo))/(2*STEP)
            compensated = (statistics.mean(b["compensated"] for b in hi)-
                           statistics.mean(b["compensated"] for b in lo))/(2*STEP)
            exact = (mean_dec(hi,"exact")-mean_dec(lo,"exact"))/D(".10")
            need(legacy == raw["published_slopes"][str(q)], "exact R22 finite difference")
            width = lambda k: (mean_dec(hi,k)+mean_dec(lo,k))/D(".10")
            interval = [(sum(row["witness_interval"][i] for row in hi) -
                         sum(row["witness_interval"][1-i] for row in lo))/(D(".10")*len(lo))
                        for i in (0,1)]
            combinations[q] = dict(legacy=legacy, compensated=compensated, exact=float(exact),
                                   readout_error=float(abs(D.from_float(legacy)-exact)),
                                   generic_storage=float(width("generic")),
                                   common_pin_storage=float(width("bottom_only")),
                                   bottom_roundtrip_witness=list(map(float,interval)))

    comparisons = {}
    for q,r in zip(QUALITIES,QUALITIES[1:]):
        old,new = combinations[q],combinations[r]
        magnitude = new["legacy"]-old["legacy"]
        generic = old["generic_storage"]+new["generic_storage"]
        common = old["common_pin_storage"]+new["common_pin_storage"]
        readout = old["readout_error"]+new["readout_error"]
        a,b = old["bottom_roundtrip_witness"],new["bottom_roundtrip_witness"]
        comparisons[f"{q}->{r}"] = dict(observed_change=magnitude, readout_error_envelope=readout,
            generic_storage_envelope=generic, generic_to_change=generic/abs(magnitude),
            common_pin_storage_envelope=common, common_pin_to_change=common/abs(magnitude),
            bottom_roundtrip_witness_interval=[b[0]-a[1],b[1]-a[0]])

    result = dict(slopes=combinations, comparisons=comparisons, frame_count=6*(481-FIRST),
                  max_legacy_frame_readout_error=float(worst_frame), exact_coefficient_denominator=denom,
                  common_pin_condition="matching invariant pre-rounding upper endpoints across cases",
                  storage_model="isolated binary32 round-to-nearest conversion of evaluated coordinates")
    write("result.json",result)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__ == "__main__":
    if "--analyze" not in sys.argv:
        capture()
    measure()
