#!/usr/bin/env python3
"""Exact authored piecewise affine model and sampled Blender footwear evidence."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
from collections import Counter
import json
from pathlib import Path
import sys

import bpy

HEAD="9debdc4b52f02d2755ac1f912bb1ebe34d17f9ec"
BLOB="878f1a35c462a21743413c1a7fcd4c7c11504dbb"
ENDPOINT_SEMANTIC_SHA="78766f8f3417f6c40e6425f62377e2d2cf3cbe1d835c353e4b995052132405a1"
BUILD="5f2fd03c4701"
W_PATH='key_blocks["ToeFlex"].value'
IDENTITY=((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))


def need(ok,message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8")


def load_reference(scene_path,endpoints):
    source_file=Path(__file__).with_name("footwear.py")
    content=source_file.read_bytes()
    blob=hashlib.sha1(f"blob {len(content)}\0".encode()+content).hexdigest()
    need(blob==BLOB,"released original footwear source")
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(source_file.parent))
    import footwear
    reference=json.loads(endpoints.read_bytes())
    actual=reference.pop("blend_sha256")
    semantic=json.dumps(reference,sort_keys=True,separators=(",",":"),allow_nan=False)
    need(hashlib.sha256(semantic.encode()).hexdigest()==ENDPOINT_SEMANTIC_SHA,
         "frozen numerical endpoints and topology")
    need(sha(scene_path)==actual and bpy.app.build_hash.decode()==BUILD and tuple(bpy.app.version)==(5,2,5),
         "scene and Blender identity")
    need(bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)=={"FINISHED"},"scene reopen")
    return footwear,reference


def rational(coords):
    return [tuple(map(F,v)) for v in coords]


def lk(a,b,u):
    return a+(b-a)*u


def blend(a,b,u):
    return [tuple(lk(x,y,u) for x,y in zip(p,q)) for p,q in zip(a,b)]


def lim(a,b):
    return max(abs(x-y) for p,q in zip(a,b) for x,y in zip(p,q))


def l1(a,b):
    return max(sum(abs(x-y) for x,y in zip(p,q)) for p,q in zip(a,b))


def curves(footwear,data):
    anim=data.animation_data
    need(anim and anim.action and not anim.drivers and not anim.nla_tracks and
         len(anim.action.layers)==1 and len(anim.action.layers[0].strips)==1,
         "one Action channel without alternate motion")
    return footwear.animation_curves(data)


def admissible_keys(curve):
    need(not curve.mute and not curve.modifiers and not curve.sampled_points,"plain Action channel")
    keys=[(F(key.co.x),F(key.co.y)) for key in curve.keyframe_points]
    need([t for t,_ in keys]==[1,2,3,4,5],"authored clock knots")
    need(all(k.interpolation=="LINEAR" for k in curve.keyframe_points),"nonlinear Action interpolation")
    return [v for _,v in keys]


def model(footwear,obj):
    data=obj.data.shape_keys
    need(not obj.parent and not obj.modifiers and not obj.constraints and
         tuple(obj.scale)==tuple(obj.delta_scale)==(1.,1.,1.) and
         obj.rotation_mode=="XYZ" and tuple(obj.rotation_euler)==tuple(obj.delta_rotation_euler)==
         tuple(obj.delta_location)==(0.,0.,0.),"constant identity linear object transform")
    need(data.use_relative and [k.name for k in data.key_blocks]==["Basis","ToeFlex"]
         and not obj.show_only_shape_key,"one relative shape key")
    basis,shape=data.key_blocks
    need(shape.relative_key==basis and not shape.mute and not shape.vertex_group,
         "plain relative vertex mix")
    location=curves(footwear,obj)
    weights=curves(footwear,data)
    need(len(location)==3 and sorted((c.data_path,c.array_index) for c in location)==
         [("location",0),("location",1),("location",2)] and
         len(weights)==1 and weights[0].data_path==W_PATH and weights[0].array_index==0,
         "only XYZ translation and ToeFlex weight")
    translations=[admissible_keys(c) for c in sorted(location,key=lambda c:c.array_index)]
    weight=admissible_keys(weights[0])
    need(all(0<=w<=1 for w in weight),"shape mix inside slider range")
    base=rational([v.co for v in basis.data])
    need(base==rational([v.co for v in obj.data.vertices]),"Basis matches original vertices")
    posed=rational([v.co for v in shape.data])
    return dict(base=base,posed=posed,translations=translations,weights=weight)


def ideal(data,t):
    need(1<=t<=5,"inside authored timing range")
    i=min(3,int(t)-1)
    u=t-(i+1)
    v=lk(data["weights"][i],data["weights"][i+1],u)
    offset=[lk(a[i],a[i+1],u) for a in data["translations"]]
    local=blend(data["base"],data["posed"],v)
    world=[tuple(a+b for a,b in zip(w,offset)) for w in local]
    return local,world


def capture(scene,time_value,manifest):
    scene.frame_set(int(time_value),subframe=float(time_value-int(time_value)))
    observed=F(scene.frame_current_final)
    need(observed==time_value,"evaluated scene clock mismatch")
    graph=bpy.context.evaluated_depsgraph_get()
    local,world,ids={},{},{}
    for name,obj in manifest.items():
        ev=scene.objects[name].evaluated_get(graph)
        need(tuple(tuple(row[:3]) for row in ev.matrix_world)[:3]==IDENTITY,
             "evaluated linear transform")
        mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
        try:
            ids[name]=[a.value for a in mesh.attributes["original_point_id"].data]
            need(ids[name]==obj["ids"] and [list(f.vertices) for f in mesh.polygons]==obj["faces"]
                 and sorted(sorted(e.vertices) for e in mesh.edges)==obj["edges"],
                 "indexed evaluated source IDs and topology")
            local[name]=[list(v.co) for v in mesh.vertices]
            world[name]=[list(ev.matrix_world @ v.co) for v in mesh.vertices]
        finally:
            ev.to_mesh_clear()
    return dict(frame=float(time_value),clock_fraction=str(observed),local=local,world=world,source_ids=ids)


def guard(bound,limit):
    need(limit>=bound,"endpoint guard too small for authored interpolation")


def rejection(callback,expected):
    try:
        callback()
    except RuntimeError as err:
        need(str(err)==expected,"unexpected negative control")
        return str(err)
    raise RuntimeError("negative control was admitted")


def analyze(footwear,reference):
    scene=bpy.context.scene
    need((scene.render.fps,scene.render.fps_base,scene.render.frame_map_old,scene.render.frame_map_new)
         ==(24,1.,100,100),"pinned scene clock")
    keys=reference["objects"]
    need(set(scene.objects.keys())==set(keys)==set(footwear.KEYS),"four original objects")
    models={name:model(footwear,scene.objects[name]) for name in keys}
    old=reference["samples"]
    analytic=[{name:ideal(data,1+F(k,2))[1] for name,data in models.items()} for k in range(9)]
    endpoints=[{name:rational(s["world"][name]) for name in keys} for s in old]
    errors=[{name:lim(analytic[k][name],endpoints[k][name]) for name in keys} for k in range(9)]
    bounds=[{name:max(a[name],b[name]) for name in keys} for a,b in zip(errors,errors[1:])]
    errors_l1=[{name:l1(analytic[k][name],endpoints[k][name]) for name in keys} for k in range(9)]
    bounds_l1=[{name:max(a[name],b[name]) for name in keys} for a,b in zip(errors_l1,errors_l1[1:])]
    euclidean_guard=max(itertools.chain.from_iterable(b.values() for b in bounds_l1))
    total_guard=max(itertools.chain.from_iterable(b.values() for b in bounds))
    guard(total_guard,total_guard)
    need(total_guard>0,"nonvacuous endpoint rounding error")

    samples=[]
    groups=Counter()
    peaks={"ideal_to_evaluated_chord":F(0),"native_world_to_ideal":F(0),
           "native_local_to_ideal":F(0),"native_world_to_evaluated_chord":F(0)}
    native_outside=0
    for i in range(33):
        t=1+F(i,8)
        row=capture(scene,t,keys)
        groups["integer" if i%8==0 else "half" if i%4==0 else "quarter_only" if i%2==0 else "eighth_only"]+=1
        if i%4==0:
            s=old[i//4]
            need(all(row[mode]==s[mode] for mode in ("local","world","source_ids")),
                 "original endpoint exact replay")
        segment=min(i//4,7)
        u=F(i-4*segment,4)
        for name,data in models.items():
            local,world=ideal(data,t)
            aw=blend(analytic[segment][name],analytic[segment+1][name],u)
            chord=blend(endpoints[segment][name],endpoints[segment+1][name],u)
            need(aw==world,"exact authored chord")
            auth=lim(aw,chord)
            native_world=rational(row["world"][name])
            native_chord=lim(native_world,chord)
            need(auth<=bounds[segment][name] and l1(aw,chord)<=bounds_l1[segment][name],
                 "analytic componentwise and Euclidean envelope witness")
            native_outside+=native_chord>bounds[segment][name]
            for label,error in (
                    ("ideal_to_evaluated_chord",auth),("native_world_to_ideal",lim(native_world,world)),
                    ("native_local_to_ideal",lim(rational(row["local"][name]),local)),
                    ("native_world_to_evaluated_chord",native_chord)):
                peaks[label]=max(peaks[label],error)
        samples.append(row)

    nominal,t_wrong=F(25,8),F(27,8)
    wrong=capture(scene,t_wrong,keys)
    wrong_gap=max(lim(rational(wrong["world"][name]),ideal(data,nominal)[1])
                  for name,data in models.items())
    negative_clock=rejection(lambda: need(F(wrong["clock_fraction"])==nominal,
                                         "requested and through-Blender clocks disagree"),
                             "requested and through-Blender clocks disagree")
    need(wrong_gap>total_guard,"clock negative discriminates")
    shoe=scene.objects["shoe_r"]
    curve=next(c for c in footwear.animation_curves(shoe) if c.array_index==1)
    saved=[k.interpolation for k in curve.keyframe_points]
    try:
        for k in curve.keyframe_points:
            k.interpolation="BEZIER"
        negative_lin=rejection(lambda:model(footwear,shoe),"nonlinear Action interpolation")
        # Never use the mutated scene for the positive samples.
        modified=capture(scene,F(13,4),keys)
        bezier_gap=lim(rational(modified["world"]["shoe_r"]),ideal(models["shoe_r"],F(13,4))[1])
        need(bezier_gap>total_guard,"nonlinear control is geometrically distinct")
    finally:
        for k,mode in zip(curve.keyframe_points,saved):
            k.interpolation=mode
    negative_guard=rejection(lambda:guard(total_guard,total_guard/2),
                             "endpoint guard too small for authored interpolation")
    argmax=next((k,name) for k,row in enumerate(errors) for name,v in row.items() if v==total_guard)

    return dict(domain="1 through 5 frames; exact authored model from stored key and shape coordinates",
                metrics=dict(groups=dict(groups),time_count=len(samples),vertex_per_time=sum(len(o["ids"]) for o in keys.values()),
                    authored_guard_linf_m=float(total_guard),authored_guard_linf_exact=str(total_guard),
                    authored_euclidean_guard_via_l1_m=float(euclidean_guard),
                    authored_euclidean_guard_via_l1_exact=str(euclidean_guard),
                    max_measured_linf_m={k:float(v) for k,v in peaks.items()},
                    native_object_times_outside_authored_object_bound=native_outside),
                bounds_linf_m=[dict(from_frame=1+i/2,to_frame=1+(i+1)/2,
                                   by_object={k:str(v) for k,v in a.items()}) for i,a in enumerate(bounds)],
                bounds_euclidean_via_l1_m=[dict(from_frame=1+i/2,to_frame=1+(i+1)/2,
                                   by_object={k:str(v) for k,v in a.items()}) for i,a in enumerate(bounds_l1)],
                controls=dict(wrong_clock=dict(expected_frame=str(nominal),actual_frame=str(t_wrong),
                                               observed_separation_linf_m=float(wrong_gap),rejected=negative_clock),
                    bezier_override=dict(object="shoe_r",frame=3.25,observed_separation_linf_m=float(bezier_gap),
                                         rejected=negative_lin),
                    insufficient_guard=dict(guard_m=float(total_guard/2),endpoint_tick=argmax[0],
                                            object=argmax[1],witness_linf_m=float(total_guard),
                                            rejected=negative_guard)),
                sampled_native_continuous_status="UNKNOWN"), samples, models


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene",type=Path,required=True)
    parser.add_argument("--endpoints",type=Path,required=True)
    parser.add_argument("--out-dir",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    footwear,reference=load_reference(args.scene,args.endpoints)
    receipt,samples,models=analyze(footwear,reference)
    out=args.out_dir.resolve(strict=True)
    write(out/"samples.json",samples)
    write(out/"authored_model.json",{name:{key:[str(v) for v in state[key]] if key=="weights" else
          [[str(v) for v in row] for row in state[key]] for key in state} for name,state in models.items()})
    receipt.update(checkpoint=HEAD,footwear_blob=BLOB,scene_sha256=sha(args.scene),
                   endpoint_receipt_sha256=sha(args.endpoints),sample_receipt_sha256=sha(out/"samples.json"),
                   model_receipt_sha256=sha(out/"authored_model.json"))
    write(out/"motion.json",receipt)
    print(json.dumps({key:receipt[key] for key in ("metrics","controls","sampled_native_continuous_status")},
                     indent=2,sort_keys=True))


if __name__=="__main__":
    main()
