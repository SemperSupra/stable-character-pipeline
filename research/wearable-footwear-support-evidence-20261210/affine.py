#!/usr/bin/env python3
"""Compare source support and world-plane distance on the original affine footwear."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import rotation as rt

HEAD="781765a2f5f379e6a6b7dfecf3e48893d8284153"
ROTATION_BLOB="c01b901ed1e55523e2a8be0b70a0c79361a50f4b"
ANCHOR="FootwearAffineIdentity"
CARRIER="FootwearAffineCarrier"
FLOOR_NORMAL=(0.,0.,1.)
MAPS={
    "identity":((1.,0.,0.),(0.,1.,0.),(0.,0.,1.)),
    "scale":((1.25,0.,0.),(0.,.875,0.),(0.,0.,1.5)),
    "shear":((1.,0.,0.),(0.,1.,0.),(.5,0.,1.)),
    "reflection":((-1.,0.,0.),(0.,1.,0.),(0.,0.,1.)),
    "singular":((1.,0.,0.),(0.,1.,0.),(0.,0.,0.)),
}
SAVED=("scale","shear","reflection")


def expected(label):
    return tuple(tuple(r)+(0.,) for r in MAPS[label])+((0.,0.,0.,1.),)


def require_rotation_source():
    path=Path(rt.__file__)
    raw=path.read_bytes()
    blob=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    rt.need(blob==ROTATION_BLOB,"released rotation support routines")


def install(scene,base):
    rt.need(set(scene.objects.keys())==set(base["objects"]),"original fixture objects")
    anchor=bpy.data.objects.new(ANCHOR,None)
    carrier=bpy.data.objects.new(CARRIER,None)
    for obj in (anchor,carrier):
        scene.collection.objects.link(obj)
    carrier.parent=anchor
    for name in base["objects"]:
        obj=scene.objects[name]
        rt.need(obj.parent is None and obj.matrix_parent_inverse.is_identity,
                "original standalone object")
        obj.parent=carrier
    return carrier


def matrix_at(scene,tick,label):
    scene.frame_set(1+tick//2,subframe=.5*(tick%2))
    rt.need(scene.frame_current_final==1+tick/2,"same original indexed clock")
    graph=bpy.context.evaluated_depsgraph_get()
    matrix=tuple(tuple(r) for r in scene.objects[CARRIER].evaluated_get(graph).matrix_world)
    rt.need(matrix==expected(label),"exact evaluated affine map")
    return graph,matrix


def cofactors(matrix):
    a,b,c=(tuple(matrix[row][col] for row in range(3)) for col in range(3))
    cof=(rt.cross(b,c),rt.cross(c,a),rt.cross(a,b))
    det=rt.dot(a,cof[0])
    size=math.sqrt(sum(rt.dot(v,v) for v in (a,b,c)))
    rt.need(size>0 and abs(det)>1e-10*size**3,"singular or ill-conditioned affine map")
    return det,cof


def native_readback(graph,scene,base,original,matrix):
    result={}
    peak=0.
    for name,obj in base["objects"].items():
        native=scene.objects[name]
        rt.need(native.parent==scene.objects[CARRIER] and native.matrix_parent_inverse.is_identity,
                "one shared native affine carrier")
        ev=native.evaluated_get(graph)
        rt.need(tuple(tuple(row[:3]) for row in ev.matrix_world)[:3]==
                tuple(row[:3] for row in matrix[:3]), "shared object linear map")
        mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
        try:
            ids=[p.value for p in mesh.attributes["original_point_id"].data]
            local=[list(v.co) for v in mesh.vertices]
            world=[list(ev.matrix_world @ v.co) for v in mesh.vertices]
            rt.need(ids==obj["ids"]==original["source_ids"][name] and local==original["local"][name]
                    and [list(f.vertices) for f in mesh.polygons]==obj["faces"]
                    and sorted(sorted(e.vertices) for e in mesh.edges)==obj["edges"],
                    "saved IDs, topology and local data")
        finally:
            ev.to_mesh_clear()
        source=[rt.relative_inverse(matrix,p) for p in world]
        peak=max(peak,max(math.dist(p,q) for p,q in zip(source,original["world"][name])))
        result[name]=dict(source_ids=ids,world=world,source=source)
    rt.need(peak<rt.XYZ_TOL,"evaluated inverse geometry parity")
    return result,peak


def measure(footwear,base,label):
    scene=bpy.context.scene
    rt.need(set(scene.objects.keys())==set(base["objects"])|{ANCHOR,CARRIER},"shared fixture rig")
    rt.need((scene.render.fps,scene.render.fps_base,scene.render.frame_map_old,scene.render.frame_map_new)
            ==(24,1.,100,100),"original scene clock")
    poses,rows=[],[]
    peaks=dict(inverse_geometry_m=0.,source_gap_m=0.,distance_formula_m=0.,normal_alignment_error=0.,
               source_support_weight=0.,source_vs_world_orthogonal_weight=0.)
    winding_disagreements=0
    for sample in base["samples"]:
        tick=sample["tick"]
        graph,matrix=matrix_at(scene,tick,label)
        det,cof=cofactors(matrix)
        inv_cov=tuple(sum(FLOOR_NORMAL[j]*cof[j][i] for j in range(3))/det for i in range(3))
        stretch=1/math.sqrt(rt.dot(inv_cov,inv_cov))
        anatomical=tuple(v*stretch for v in inv_cov)
        winding_parity=1 if det>0 else -1
        data,error=native_readback(graph,scene,base,sample,matrix)
        peaks["inverse_geometry_m"]=max(peaks["inverse_geometry_m"],error)
        poses.append(dict(tick=tick,matrix=matrix,objects=data))
        for w in (r for r in base["truth"] if r["tick"]==tick):
            skin,shoe=("skin_"+w["side"],"shoe_"+w["side"])
            indices=base["objects"][shoe]["faces"][w["shoe_face"]]
            source_weights,gap=rt.source_test(footwear,data[skin]["source"][w["skin_vertex"]],
                                              [data[shoe]["source"][i] for i in indices])
            xyz=data[skin]["world"][w["skin_vertex"]]
            tri=[data[shoe]["world"][i] for i in indices]
            winding,wound_gap,world_weights=rt.plane(xyz,tri)
            aligned=rt.dot(winding,anatomical)
            transformed_signed=rt.dot(rt.sub(xyz,tri[0]),anatomical)
            formula=gap*stretch
            truth=w["expected_gap_m"]
            src_weight_error=max(abs(a-b) for a,b in zip(source_weights,w["observed_support_barycentric"]))
            altered_weight=max(abs(a-b) for a,b in zip(source_weights,world_weights))
            rt.need(min(source_weights)>.05 and min(world_weights)>.05 and
                    rt.classifier(gap)==rt.classifier(transformed_signed)==w["kind"],
                    "source and geometrically oriented supported class")
            rt.need(src_weight_error<rt.SUPPORT_TOL and abs(gap-truth)<rt.XYZ_TOL and
                    abs(aligned-winding_parity)<1e-8 and
                    max(abs(transformed_signed-formula),
                        abs(transformed_signed-wound_gap*winding_parity))<rt.XYZ_TOL,
                    "anatomical normal, support, and world distance formula")
            winding_disagreements+=rt.classifier(wound_gap)!=w["kind"]
            errors=dict(source_gap_m=abs(gap-truth),distance_formula_m=abs(transformed_signed-formula),
                        normal_alignment_error=abs(aligned-winding_parity),
                        source_support_weight=src_weight_error,source_vs_world_orthogonal_weight=altered_weight)
            for k,v in errors.items():
                peaks[k]=max(peaks[k],v)
            rows.append(dict(tick=tick,side=w["side"],source_class=w["kind"],source_gap_m=gap,
                             anatomical_normal=anatomical,winding_normal=winding,
                             world_plane_gap_m=wound_gap*winding_parity,world_plane_unsigned_distance_m=abs(wound_gap),
                             anatomical_normal_gap_m=transformed_signed,predicted_world_gap_m=formula,
                             source_projected_weights=source_weights,world_orthogonal_weights=world_weights,
                             naive_winding_class=rt.classifier(wound_gap)))
    rt.need(len(rows)==18,"complete same-witness coverage")
    rt.need(winding_disagreements==(14 if label=="reflection" else 0),
            "winding reverses under reflection without reversing anatomical sign")
    rt.need(label!="shear" or peaks["source_vs_world_orthogonal_weight"]>.01,
            "shear distinguishes transported source support from world perpendicular projection")
    return dict(det=det,world_gap_per_source_gap=stretch,winding_disagreements=winding_disagreements,
                peaks=peaks,witnesses=rows),poses


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene",type=Path,required=True)
    parser.add_argument("--endpoints",type=Path,required=True)
    parser.add_argument("--out-dir",type=Path,required=True)
    parser.add_argument("--phase",choices=("capture","reopen"),required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    require_rotation_source()
    footwear,base=rt.content(args)
    out=args.out_dir.resolve(strict=True)
    if args.phase=="capture":
        rt.need(bpy.ops.wm.open_mainfile(filepath=str(args.scene),load_ui=False)=={"FINISHED"},"open original")
        carrier=install(bpy.context.scene,base)
        bpy.context.preferences.filepaths.save_version=0
        data,raw,saved={},{},{}
        for label in MAPS:
            carrier.matrix_parent_inverse=Matrix(expected(label))
            if label=="singular":
                _,matrix=matrix_at(bpy.context.scene,0,label)
                try:
                    cofactors(matrix)
                except RuntimeError as err:
                    rt.need(str(err)=="singular or ill-conditioned affine map","specific singular rejection")
                    negative=dict(matrix=matrix,rejected=str(err),emitted_clearance_rows=0)
                else:
                    raise RuntimeError("singular map admitted")
                continue
            data[label],raw[label]=measure(footwear,base,label)
            if label in SAVED:
                bpy.context.scene.frame_set(1)
                path=out/f"{label}.blend"
                rt.need(bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,check_existing=False)=={"FINISHED"},
                        "save affine scene")
                saved[label]=rt.sha(path)
        (out/"evaluated.json").write_bytes(rt.json_bytes(raw))
        result=dict(checkpoint=HEAD,rotation_blob=ROTATION_BLOB,original_scene_sha=rt.sha(args.scene),
                    original_receipt_sha=rt.sha(args.endpoints),build=rt.BUILD,
                    evaluated_sha=rt.sha(out/"evaluated.json"),saved_hashes=saved,scenarios=data,
                    singular_control=negative,continuous_native_status="UNKNOWN")
        (out/"affine.json").write_bytes(rt.json_bytes(result))
        print(json.dumps({key:{k:v for k,v in value.items() if k!="witnesses"} for key,value in data.items()},
                         sort_keys=True))
    else:
        prior=json.loads((out/"affine.json").read_bytes())
        rt.need(rt.sha(out/"evaluated.json")==prior["evaluated_sha"],"capture evidence hash")
        coords=json.loads((out/"evaluated.json").read_bytes())
        evidence={}
        for label in SAVED:
            path=out/f"{label}.blend"
            rt.need(rt.sha(path)==prior["saved_hashes"][label],"affine saved scene hash")
            rt.need(bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)=={"FINISHED"},"reopen affine scene")
            report,poses=measure(footwear,base,label)
            rt.need(rt.json_bytes(report)==rt.json_bytes(prior["scenarios"][label]) and
                    rt.json_bytes(poses)==rt.json_bytes(coords[label]),"reopened affine data equality")
            evidence[label]=dict(evaluated_poses_byte_equal=True,witness_receipt_byte_equal=True,
                                 scene_sha=rt.sha(path))
        (out/"reopen.json").write_bytes(rt.json_bytes(evidence))
        print(json.dumps(evidence,sort_keys=True))


if __name__=="__main__":
    main()
