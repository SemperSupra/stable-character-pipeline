#!/usr/bin/env python3
"""Compare plantar projection conventions on the original rigidly rotated footwear."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy

HEAD="eaf520836f7d7c074a854ec18bfb9ec8fa06152d"
SOURCE_BLOB="878f1a35c462a21743413c1a7fcd4c7c11504dbb"
ENDPOINT_MODEL_SHA="78766f8f3417f6c40e6425f62377e2d2cf3cbe1d835c353e4b995052132405a1"
BUILD="5f2fd03c4701"
ROOT="CommonRotationProbe"
XYZ_TOL=2e-7
SUPPORT_TOL=2e-6
SINGULAR_AXIS=1e-6
OPERATING={"level":(0,0),"roll_10":(10,0),"roll_minus10":(-10,0),
           "pitch_15":(0,15),"pitch_minus15":(0,-15),"compound":(11,14)}
STRESS={"roll_88":(88,0),"roll_90":(90,0),"roll_105":(105,0)}
SAVED=("compound","roll_105")


def need(ok,message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()


def content(args):
    p=Path(__file__).with_name("footwear.py")
    raw=p.read_bytes()
    blob=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    need(blob==SOURCE_BLOB,"published original geometry script")
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(p.parent))
    import footwear
    scene_base=json.loads(args.endpoints.read_bytes())
    original_sha=scene_base.pop("blend_sha256")
    semantic=json.dumps(scene_base,sort_keys=True,separators=(",",":"),allow_nan=False)
    need(hashlib.sha256(semantic.encode()).hexdigest()==ENDPOINT_MODEL_SHA,
         "frozen original topology, coordinates, and witness identities")
    need(sha(args.scene)==original_sha and bpy.app.build_hash.decode()==BUILD and tuple(bpy.app.version)==(5,2,5),
         "original scene and verified Blender")
    return footwear,scene_base


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b))


def relative_inverse(matrix,point):
    a,b,c=(tuple(matrix[row][col] for row in range(3)) for col in range(3))
    minors=(cross(b,c),cross(c,a),cross(a,b))
    det=dot(a,minors[0])
    q=sub(point,tuple(matrix[i][3] for i in range(3)))
    return tuple(dot(q,v)/det for v in minors)


def plane(p,tri):
    a,b,c=tri
    e,f=sub(b,a),sub(c,a)
    area=cross(e,f)
    length=math.sqrt(dot(area,area))
    need(length>1e-5,"nondegenerate native support face")
    n=tuple(x/length for x in area)
    d=dot(sub(p,a),n)
    q=tuple(x-d*y for x,y in zip(p,n))
    h=sub(q,a)
    ee,ef,ff=dot(e,e),dot(e,f),dot(f,f)
    he,hf=dot(h,e),dot(h,f)
    det=ee*ff-ef*ef
    v,w=(ff*he-ef*hf)/det,(ee*hf-ef*he)/det
    return n,d,(1-v-w,v,w)


def classifier(gap):
    return "touch" if abs(gap)<=XYZ_TOL else "clear" if gap>0 else "overlap"


def source_test(footwear,point,tri):
    weights=footwear.barycentric(point,tri)
    return weights,point[2]-math.fsum(w*v[2] for w,v in zip(weights,tri))


def read_poses(scene,tick,manifest):
    scene.frame_set(1+tick//2,subframe=.5*(tick%2))
    need(scene.frame_current_final==1+tick/2,"exact original tick")
    graph=bpy.context.evaluated_depsgraph_get()
    parent=scene.objects[ROOT].evaluated_get(graph)
    root_matrix=tuple(tuple(row) for row in parent.matrix_world)
    axes=[tuple(row[:3]) for row in root_matrix[:3]]
    residual=max(abs(dot(a,b)-(1 if i==j else 0)) for i,a in enumerate(axes) for j,b in enumerate(axes))
    det=dot(axes[0],cross(axes[1],axes[2]))
    need(residual<2e-7 and abs(det-1)<2e-7,"evaluated common rotation matrix")
    result={}
    for name,obj in manifest.items():
        native=scene.objects[name]
        need(native.parent==scene.objects[ROOT] and native.matrix_parent_inverse.is_identity,
             "common rigid transform with no parent shear")
        ev=native.evaluated_get(graph)
        mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
        try:
            ids=[p.value for p in mesh.attributes["original_point_id"].data]
            need(ids==obj["ids"] and [list(f.vertices) for f in mesh.polygons]==obj["faces"]
                 and sorted(sorted(e.vertices) for e in mesh.edges)==obj["edges"],
                 "original saved topology and evaluated source IDs")
            result[name]=dict(local=[list(v.co) for v in mesh.vertices],
                              world=[list(ev.matrix_world @ v.co) for v in mesh.vertices],
                              source_ids=ids)
        finally:
            ev.to_mesh_clear()
    return root_matrix,residual,det,result


def measure(footwear,base,label,angles):
    scene=bpy.context.scene
    need((scene.render.fps,scene.render.fps_base,scene.render.frame_map_old,scene.render.frame_map_new)
         ==(24,1.,100,100),"pinned time settings")
    need(set(scene.objects.keys())==set(base["objects"])|{ROOT},"expected rigid rig scene")
    root=scene.objects[ROOT]
    need(all(abs(math.degrees(root.rotation_euler[i])-angle)<1e-5
             for i,angle in enumerate((*angles,0))),"saved degree settings")
    stats=Counter()
    witness_rows=[]
    poses=[]
    inv_peak,gap_peak,axis_peak,bary_peak,rigid_peak,det_peak=0.,0.,0.,0.,0.,0.
    for saved in base["samples"]:
        tick=saved["tick"]
        matrix,err,det,objs=read_poses(scene,tick,base["objects"])
        rigid_peak=max(rigid_peak,err)
        det_peak=max(det_peak,abs(det-1))
        inverse={}
        for name,obj in objs.items():
            need(obj["local"]==saved["local"][name] and obj["source_ids"]==saved["source_ids"][name],
                 "unmodified evaluated local vertices and ordered IDs")
            if label=="level":
                need(obj["world"]==saved["world"][name],"exact unrotated restore")
            inverse[name]=[relative_inverse(matrix,v) for v in obj["world"]]
            error=max(math.dist(a,b) for a,b in zip(inverse[name],saved["world"][name]))
            need(error<XYZ_TOL,"evaluated rigid vertices reconstruct source frame")
            inv_peak=max(inv_peak,error)
        for q in (r for r in base["truth"] if r["tick"]==tick):
            side=q["side"]
            foot,shoe="skin_"+side,"shoe_"+side
            index=q["skin_vertex"]
            face=base["objects"][shoe]["faces"][q["shoe_face"]]
            point=objs[foot]["world"][index]
            tri=[objs[shoe]["world"][i] for i in face]
            source_weights,source_gap=source_test(footwear,inverse[foot][index],
                                                 [inverse[shoe][i] for i in face])
            n,d,orthogonal=plane(point,tri)
            axis_z=n[2]
            expected=q["expected_gap_m"]
            need(min(source_weights)>.05 and min(orthogonal)>.05 and
                 classifier(source_gap)==classifier(d)==q["kind"] and
                 max(abs(source_gap-expected),abs(d-expected),abs(d-source_gap))<XYZ_TOL,
                 "source-frame and oriented-support sign agree")
            err=max(abs(x-y) for x,y in zip(source_weights,orthogonal))
            need(err<SUPPORT_TOL,"invariant projected barycentric coordinates")
            source_weight_error=max(abs(a-b) for a,b in zip(source_weights,q["observed_support_barycentric"]))
            need(source_weight_error<SUPPORT_TOL,"preserved original projected support weights")
            bary_peak=max(bary_peak,err,source_weight_error)
            gap_peak=max(gap_peak,abs(source_gap-expected),abs(d-expected),abs(d-source_gap))
            axis=dict(normal_z=axis_z,status="singular_axis")
            if abs(axis_z)>SINGULAR_AXIS:
                weights,z_gap=source_test(footwear,point,tri)
                need(abs(z_gap-d/axis_z)<XYZ_TOL,"vertical ray/plane equation cross-check")
                supported=min(weights)>0
                kind=classifier(z_gap)
                axis.update(weights=weights,gap_m=z_gap,status="supported" if supported else "outside_face",
                            class_if_supported=kind if supported else None)
                if supported:
                    axis_peak=max(axis_peak,abs(z_gap-d))
                    stats["axis_supported_disagreement" if kind!=q["kind"] else "axis_supported_agreement"]+=1
                else:
                    stats["axis_outside_face"]+=1
            else:
                stats["axis_singular"]+=1
            witness_rows.append(dict(tick=tick,side=side,kind=q["kind"],expected_gap_m=expected,
                                     source_gap_m=source_gap,source_weights=source_weights,
                                     oriented_gap_m=d,oriented_weights=orthogonal,oriented_normal=n,
                                     world_vertical=axis,skin_index=index,shoe_face=q["shoe_face"]))
        poses.append(dict(tick=tick,root_matrix=matrix,objects=objs))
    need(len(witness_rows)==18 and sum(stats.values())==18,"all authored witnesses in every angle")
    if label in OPERATING:
        need(stats["axis_supported_agreement"]==18,"moderate cases supported on both projection charts")
    else:
        positive={"roll_88":"axis_outside_face","roll_90":"axis_singular","roll_105":"axis_supported_disagreement"}
        need(stats[positive[label]]>0,"stress control must expose the expected projection failure")
    return dict(angle_degrees=dict(roll=angles[0],pitch=angles[1]),
                scope="moderate authored pose" if label in OPERATING else "projection stress",
                stats=dict(stats),peaks=dict(inverse_geometry_m=inv_peak,oriented_and_source_gap_m=gap_peak,
                    barycentric=bary_peak,rotation_orthogonality=rigid_peak,rotation_determinant=det_peak,
                    supported_world_axis_bias_m=axis_peak),witnesses=witness_rows),poses


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene",type=Path,required=True)
    parser.add_argument("--endpoints",type=Path,required=True)
    parser.add_argument("--out-dir",type=Path,required=True)
    parser.add_argument("--phase",choices=("capture","reopen"),required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    footwear,base=content(args)
    out=args.out_dir.resolve(strict=True)
    if args.phase=="capture":
        need(bpy.ops.wm.open_mainfile(filepath=str(args.scene),load_ui=False)=={"FINISHED"},"open original scene")
        scene=bpy.context.scene
        root=bpy.data.objects.new(ROOT,None)
        scene.collection.objects.link(root)
        for name in base["objects"]:
            obj=scene.objects[name]
            need(not obj.parent and obj.matrix_parent_inverse.is_identity,"original standalone objects")
            obj.parent=root
        bpy.context.preferences.filepaths.save_version=0
        data,raw,saved={},{},{}
        for label,angles in (OPERATING|STRESS).items():
            root.rotation_euler=tuple(math.radians(v) for v in (*angles,0))
            data[label],raw[label]=measure(footwear,base,label,angles)
            if label in SAVED:
                scene.frame_set(1)
                path=out/f"{label}.blend"
                need(bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,check_existing=False)=={"FINISHED"},
                     "save rotated native control")
                saved[label]=sha(path)
        (out/"evaluated.json").write_bytes(json_bytes(raw))
        result=dict(checkpoint=HEAD,source_blob=SOURCE_BLOB,original_scene_sha=sha(args.scene),
                    original_receipt_sha=sha(args.endpoints),build=BUILD,
                    evaluated_sha=sha(out/"evaluated.json"),saved_rotated_scene_hashes=saved,scenarios=data,
                    clinical_contact_or_continuous_native_status="UNKNOWN")
        (out/"rotation.json").write_bytes(json_bytes(result))
        print(json.dumps({key:value["stats"] for key,value in data.items()},sort_keys=True))
    else:
        prior=json.loads((out/"rotation.json").read_bytes())
        need(sha(out/"evaluated.json")==prior["evaluated_sha"],"original evaluated evidence hash")
        coords=json.loads((out/"evaluated.json").read_bytes())
        evidence={}
        for label in SAVED:
            path=out/f"{label}.blend"
            need(sha(path)==prior["saved_rotated_scene_hashes"][label],"rotated snapshot hash")
            need(bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)=={"FINISHED"},"reopen rotated scene")
            report,poses=measure(footwear,base,label,(OPERATING|STRESS)[label])
            need(json_bytes(report)==json_bytes(prior["scenarios"][label])
                 and json_bytes(poses)==json_bytes(coords[label]),"reopened rotated data equality")
            evidence[label]=dict(evaluated_poses_byte_equal=True,witness_receipt_byte_equal=True,
                                 scene_sha=sha(path))
        (out/"reopen.json").write_bytes(json_bytes(evidence))
        print(json.dumps(evidence,sort_keys=True))


if __name__=="__main__":
    main()
