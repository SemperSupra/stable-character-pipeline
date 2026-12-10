#!/usr/bin/env python3
"""Original two-foot footwear fixture and indexed Blender endpoint receipt."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import bpy

HEAD = "8ce1a98d280a7fda407ea833f575e7e8fbf4fa52"
BUILD = "5f2fd03c4701"
BASE = 1/256
UNIT = 1/1024
KEYS = ("skin_l", "shoe_l", "skin_r", "shoe_r")
ID_START = {name:(i+1)*1000 for i,name in enumerate(KEYS)}
SKIN = ((-.115,.025,-.005,.035),(-.088,.033,-.004,.046),
        (-.045,.037,.000,.052),(.030,.042,.006,.043),
        (.067,.043,.005,.034),(.108,.036,-.002,.026),(.138,.020,-.006,.016))
SHOE = ((-.127,.034,-.006,.032),(-.092,.043,-.004,.045),
        (-.054,.046,-.002,.047),(-.006,.050,-.002,.039),
        (.051,.055,.001,.038),(.107,.050,-.001,.032),(.151,.029,-.006,.022))
GAP_UNITS = {"l":(2,0,-1,1,3), "r":(-1,1,2,0,-2)}
# Common per-side root motion, in 1/1024 m, at frames 1 through 5.
MOTION = {"l":((0,0,0),(1,0,0),(0,0,0),(-2,10,4),(-4,19,8)),
          "r":((0,0,0),(-1,0,0),(0,0,0),(2,18,16),(4,37,32))}
WITNESS = 3*3+1


def need(ok,message):
    if not ok:
        raise RuntimeError(message)


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n", encoding="utf-8")


def cap_grid(rows):
    faces=[]
    for i,j in itertools.product(range(rows-1),range(2)):
        a=3*i+j
        faces.extend(((a,a+1,a+4),(a,a+4,a+3)))
    return faces


def mesh_spec(name):
    is_skin = name.startswith("skin")
    handed = 1 if name.endswith("_l") else -1
    stations = SKIN if is_skin else SHOE
    n = len(stations)
    floor = [(handed*(x+w*u),y,BASE) for y,w,x,h in stations for u in (-1,0,1)]
    cap = cap_grid(n)
    faces = [f[::-1] if is_skin else f for f in cap]
    regions = ["plantar"]*len(cap)
    # Counterclockwise perimeter viewed from above, before right-side mirroring.
    ring = [0,1,2]+[3*i+2 for i in range(1,n)]+[3*(n-1)+1,3*(n-1)]+[
            3*i for i in range(n-2,0,-1)]
    verts = list(floor)
    if is_skin:
        verts.extend((x,y,z+stations[i//3][3]*(1 if i%3==1 else .68))
                     for i,(x,y,z) in enumerate(floor))
        faces.extend(tuple(v+len(floor) for v in f) for f in cap)
        regions.extend(["dorsal"]*len(cap))
        top = [v+len(floor) for v in ring]
    else:
        verts.extend((floor[i][0]+handed*.002*(i%3-1), floor[i][1],
                      BASE+stations[i//3][3]) for i in ring)
        top = list(range(len(floor),len(verts)))
    for i,j in enumerate(ring):
        k=(i+1)%len(ring)
        fins=[(j,ring[k],top[k]),(j,top[k],top[i])]
        faces.extend(fins if is_skin else [f[::-1] for f in fins])
        regions.extend(("side","side"))
    if handed<0:
        faces=[f[::-1] for f in faces]
    edges=sorted({tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1])})
    counts=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
    need(set(counts.values())==({2} if is_skin else {1,2}), "closed skin/open rim topology")
    need(is_skin or sum(i==1 for i in counts.values())==len(ring), "one shoe rim boundary")
    seen={0}
    while True:
        grown=seen | {b for a,b in edges if a in seen} | {a for a,b in edges if b in seen}
        if grown==seen:
            break
        seen=grown
    need(len(seen)==len(verts), "connected object")
    return dict(verts=verts,faces=faces,edges=edges,regions=regions,
                ids=list(range(ID_START[name],ID_START[name]+len(verts))))


def animation_curves(data):
    animation=data.animation_data
    return [curve for layer in animation.action.layers for strip in layer.strips
            for curve in strip.channelbag(animation.action_slot).fcurves]


def make_object(name,spec):
    mesh=bpy.data.meshes.new(name+"_mesh")
    mesh.from_pydata(spec["verts"],[],spec["faces"])
    mesh.update()
    ids=mesh.attributes.new("original_point_id","INT","POINT")
    ids.data.foreach_set("value",spec["ids"])
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.shape_key_add(name="Basis")
    flex=obj.shape_key_add(name="ToeFlex")
    for p in flex.data:
        factor=max(0.,(p.co.y-.080)/.070)
        p.co.z+= (.006 if name.startswith("skin") else .0045)*factor*factor
    side=name[-1]
    anchor=(-1 if side=="l" else 1)*.095
    for i,(x,y,z) in enumerate(MOTION[side]):
        gap=GAP_UNITS[side][i] if name.startswith("skin") else 0
        obj.location=(anchor+x*UNIT,y*UNIT,(z+gap)*UNIT)
        obj.keyframe_insert(data_path="location",frame=i+1)
        flex.value=(0.,0.,0.,.5,1.)[i]
        flex.keyframe_insert(data_path="value",frame=i+1)

    for data in (obj,obj.data.shape_keys):
        for curve in animation_curves(data):
            for key in curve.keyframe_points:
                key.interpolation="LINEAR"


def barycentric(point, vertices):
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    a,b,c=vertices
    total=cross(a,b,c)
    need(abs(total)>1e-10,"plantar support projection degeneracy")
    return [cross(point,b,c)/total,cross(a,point,c)/total,cross(a,b,point)/total]


def reference(spec):
    """Choose supporting triangles from the authored templates and motion inputs."""
    rows=[]
    for tick,side in itertools.product(range(9),("l","r")):
        a,b=spec["skin_"+side],spec["shoe_"+side]
        point=a["verts"][WITNESS]
        supports=[(i,barycentric(point,[b["verts"][j] for j in f]))
                  for i,f in enumerate(b["faces"]) if b["regions"][i]=="plantar"]
        strict=[(i,w) for i,w in supports if min(w)>0]
        need(len(strict)==1 and min(strict[0][1])>.05, "unique interior authored support")
        idx,weights=strict[0]
        first=GAP_UNITS[side][tick//2]
        gap=(first if tick%2==0 else (first+GAP_UNITS[side][tick//2+1])/2)*UNIT
        kind="clear" if gap>0 else "overlap" if gap<0 else "touch"
        rows.append(dict(tick=tick,side=side,kind=kind,skin_vertex=WITNESS,shoe_face=idx,
                         expected_gap_m=gap,authored_support_barycentric=weights))
    return rows


def remap_controls(objects,samples):
    checks={}
    for name,obj in objects.items():
        ids=obj["ids"]
        points=samples[0]["world"][name]
        order=list(reversed(range(len(ids))))
        flipped=[ids[i] for i in order]
        xyz=[points[i] for i in order]
        indices={i:j for j,i in enumerate(flipped)}
        inverse=[indices[i] for i in ids]
        canonical=[list(f) for f in obj["faces"]]
        relocated=[[inverse[v] for v in f] for f in canonical]

        def validate(candidate):
            need(len(candidate)==len(ids) and len(set(candidate))==len(ids)
                 and set(candidate)==set(ids),"original ID census")
        validate(flipped)
        need([xyz[j] for j in inverse]==points, "coordinate remap")
        need([[ids.index(flipped[i]) for i in face] for face in relocated]==canonical
             and relocated!=canonical, "face index remap")
        need([xyz[i] for i in obj["faces"][0]]!=[points[i] for i in obj["faces"][0]],
             "unchecked permutation negative")
        rejected=0
        for wrong in (flipped[:-1], flipped[:-1]+flipped[:1]):
            try:
                validate(wrong)
            except RuntimeError as err:
                need(str(err)=="original ID census","specific negative")
                rejected+=1
        need(rejected==2, "missing/duplicate IDs must reject")
        checks[name]=dict(restored_vertices=len(ids),restored_triangles=len(relocated),
                          missing_id_rejected=True,duplicate_id_rejected=True,
                          unchanged_face_indices_under_permutation_wrong=True)
    return checks


def capture(spec):
    scene=bpy.context.scene
    need(set(scene.objects.keys())==set(KEYS),"four native scene objects")
    native_interpolation={}
    for name in KEYS:
        obj=scene.objects[name]
        data=(animation_curves(obj),animation_curves(obj.data.shape_keys))
        need(tuple(map(len,data))==(3,1), "position and toe-flex curves")
        for curve in itertools.chain.from_iterable(data):
            need([int(key.co.x) for key in curve.keyframe_points]==[1,2,3,4,5]
                 and all(key.interpolation=="LINEAR" for key in curve.keyframe_points),
                 "native linear integer keyframes")
        native_interpolation[name]=dict(location_curves=3,toe_flex_curves=1,
                                        frames=[1,2,3,4,5],interpolation="LINEAR")
    truth=reference(spec)
    objects={name:{k:v for k,v in spec[name].items() if k!="verts"} for name in KEYS}
    samples=[]
    for tick in range(9):
        scene.frame_set(1+tick//2, subframe=.5*(tick%2))
        deps=bpy.context.evaluated_depsgraph_get()
        local,world,ids={},{},{}
        for name in KEYS:
            ev=scene.objects[name].evaluated_get(deps)
            mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
            try:
                faces=[tuple(f.vertices) for f in mesh.polygons]
                edges=sorted(tuple(sorted(e.vertices)) for e in mesh.edges)
                layer=mesh.attributes["original_point_id"]
                ids[name]=[x.value for x in layer.data]
                need(ids[name]==objects[name]["ids"] and faces==objects[name]["faces"]
                     and edges==objects[name]["edges"], f"native topology/IDs {tick}/{name}")
                local[name]=[tuple(v.co) for v in mesh.vertices]
                world[name]=[tuple(ev.matrix_world @ v.co) for v in mesh.vertices]
                need(all(math.isfinite(x) for xyz in world[name] for x in xyz),"finite geometry")
            finally:
                ev.to_mesh_clear()
        samples.append(dict(tick=tick,phase="stance" if tick<=4 else "transition",
                            frame=1+tick/2,source="integer" if tick%2==0 else "offkey",
                            world=world,local=local,source_ids=ids))

    peak_gap_error=0.
    min_support=1.
    for row in truth:
        side=row["side"]
        coords=samples[row["tick"]]["world"]
        point=coords["skin_"+side][row["skin_vertex"]]
        face=objects["shoe_"+side]["faces"][row["shoe_face"]]
        triangle=[coords["shoe_"+side][i] for i in face]
        bary=barycentric(point,triangle)
        gap=point[2]-math.fsum(w*v[2] for w,v in zip(bary,triangle))
        error=abs(gap-row["expected_gap_m"])
        need(min(bary)>.05 and error<2e-8,
             f"known evaluated plantar support/gap: tick={row['tick']} side={side} "
             f"gap={gap} expected={row['expected_gap_m']} error={error} bary={bary}")
        if row["kind"]=="touch":
            need(all(v[2]==point[2] for v in triangle),"exact binary32 touch plane")
        row.update(observed_gap_m=gap,observed_support_barycentric=bary)
        peak_gap_error=max(peak_gap_error,error)
        min_support=min(min_support,min(bary))
    need({r["kind"] for r in truth}=={"clear","touch","overlap"},"control classes")
    offkey_error=max(math.dist(mid,[(x+y)/2 for x,y in zip(lo,hi)]) for tick in (1,3,5,7)
                     for mode in ("local","world") for name in KEYS
                     for lo,mid,hi in zip(*(samples[i][mode][name] for i in (tick-1,tick,tick+1))))
    need(offkey_error<6e-8,"genuine linear offkey readback")
    toe_motion={name:max(math.dist(a,b) for a,b in zip(samples[0]["local"][name],
                                                     samples[8]["local"][name])) for name in KEYS}
    need(min(toe_motion.values())>.003,"actual local deformation")
    return dict(objects=objects,samples=samples,truth=truth,
                provenance=dict(public_checkpoint=HEAD,build=BUILD,blender=bpy.app.version_string,
                    authored_fixture="original mirrored polygon lofts and authored linear key poses",
                    surface_units="m", time_basis="frame 1+tick/2 at 24 fps",
                    sampled_observations_only=True),
                diagnostics=dict(max_support_gap_error_m=peak_gap_error,
                    min_support_barycentric_weight=min_support,max_offkey_midpoint_error_m=offkey_error,
                    initial_to_final_max_local_deformation_m=toe_motion,
                    truth_counts=dict(Counter(r["kind"] for r in truth)),
                    native_interpolation=native_interpolation),
                first_native_red=dict(stage="initial off-key check before explicit Action key interpolation",
                    tick=1,side="l",observed_gap_m=.001251220703125,expected_gap_m=.0009765625,
                    gap_error_m=.000274658203125))


def json_canonical(record):
    return json.loads(json.dumps(record,allow_nan=False))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir",type=Path,required=True)
    parser.add_argument("--phase",choices=("write","reopen"),required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    need(bpy.app.build_hash.decode()==BUILD and tuple(bpy.app.version)==(5,2,5),"pinned Blender build")
    out=args.out_dir.resolve(strict=True)
    scene_path=out/"footwear.blend"
    spec={name:mesh_spec(name) for name in KEYS}
    if args.phase=="write":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps=24
        bpy.context.scene.frame_start=1
        bpy.context.scene.frame_end=5
        bpy.context.preferences.edit.keyframe_new_interpolation_type="LINEAR"
        for name in KEYS:
            make_object(name,spec[name])
        record=capture(spec)
        # Keep the authored file opening at the first pose.
        bpy.context.scene.frame_set(1)
        bpy.context.preferences.filepaths.save_version=0
        need(bpy.ops.wm.save_as_mainfile(filepath=str(scene_path),check_existing=False)=={"FINISHED"},"scene save")
        record["blend_sha256"]=hashlib.sha256(scene_path.read_bytes()).hexdigest()
        write_json(out/"before.json",record)
    else:
        before=json.loads((out/"before.json").read_bytes())
        scene_sha=hashlib.sha256(scene_path.read_bytes()).hexdigest()
        need(scene_sha==before["blend_sha256"],"saved scene hash")
        need(bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)=={"FINISHED"},"scene reopen")
        record=capture(spec)
        record["blend_sha256"]=scene_sha
        need(json_canonical(record)==before,"reopened readback equality")
        write_json(out/"reopened.json",record)
        write_json(out/"remap.json", remap_controls(record["objects"],record["samples"]))
    print(json.dumps(record["diagnostics"],sort_keys=True))


if __name__=="__main__":
    main()
