"""R8: two separately active original synthetic rigs in one native scene."""
import json
import math
from pathlib import Path
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import portable_roundtrip as r6
import staggered_clock as r7

require=r6.require
EPS=r6.EPS
ACTORS={"A":(-3.0,"aligned"),"B":(3.0,"stagger")}
PINS={"aligned":"da57ba01e5d1ebe823a9d0d8b56aebc0f99bb26eed84778759f909ce8a9867d0",
      "stagger":"23ebd638103dfca3b830d6ce421298168d58a32b4ca00cefe444d5e892f6d888"}
TRACKS={"aligned":"native-aligned.glb","stagger":"r7-stagger.glb"}

def load_actor(actor, track, directory):
    path=directory/TRACKS[track]
    require(r6.hash_file(path)==PINS[track],"wrong track bytes")
    previous={o.as_pointer() for o in bpy.context.scene.objects}
    require("FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path)),"import failure")
    added=[o for o in bpy.context.scene.objects if o.as_pointer() not in previous]
    rigs=[o for o in added if o.type=="ARMATURE"]
    meshes=[o for o in added if o.type=="MESH"]
    r6.emit("r8_census",actor=actor,track=track,before_count=len(previous), added=[(o.name,o.type) for o in added], scene=[(o.name,o.type) for o in bpy.context.scene.objects])
    require(len(rigs)==1,"actor rig census")
    rig=rigs[0]
    shapes={b.custom_shape.as_pointer() for b in rig.pose.bones if b.custom_shape}
    helpers=[m for m in meshes if m.as_pointer() in shapes]
    require(all(not any(k.type=="ARMATURE" for k in m.modifiers) for m in helpers),"display shape is skin-bound")
    meshes=[m for m in meshes if m.as_pointer() not in shapes]
    r6.emit("r8_display_shapes",actor=actor,shape_count=len(shapes),helper_names=[m.name for m in helpers],skin_names=[m.name for m in meshes])
    require(len(meshes)==2,"actor skin census or unclassified mesh")
    require(rig.animation_data and rig.animation_data.action and all(
        bone in rig.data.bones for bone in r6.BONES),"actor action or bone missing")
    mapping={}
    for side in r6.SIDES:
        candidates=[m for m in meshes if m.name.startswith("native_fixture_"+side)]
        require(len(candidates)==1,"side binding")
        m=candidates[0]
        mods=[x for x in m.modifiers if x.type=="ARMATURE"]
        require(len(mods)==1 and mods[0].object==rig,"foreign actor skin binding")
        mapping[side]=m
        m.name=actor+"_"+side
    root=bpy.data.objects.new(actor+"_spatial_root",None)
    bpy.context.collection.objects.link(root)
    for o in added:
        if o not in helpers and o.parent not in added: o.parent=root
    rig.name=actor+"_rig"
    root.location.x=ACTORS[actor][0]
    bpy.context.view_layer.update()
    return rig,mapping,root

def points(obj):
    evo=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evo.to_mesh()
    try:
        require(len(mesh.vertices)>=20,"missing skin positions")
        p=[tuple(evo.matrix_world@v.co) for v in mesh.vertices]
        require(all(math.isfinite(x) for v in p for x in v),"nonfinite skin")
        return p
    finally:
        evo.to_mesh_clear()

def witness(ref,actor,track,side,tick):
    t=r7.source_tick("left" if track=="aligned" else side,tick)
    offset=ACTORS[actor][0]
    return [(x+offset,y,z) for x,y,z in ref[str(t)][side]]

def replay(directory,swapped):
    source=directory/"native-24.glb"
    witness_doc=json.loads(source.with_suffix(".json").read_text())
    require(witness_doc["glb"]==r6.hash_file(source),"source mismatch")
    ref=witness_doc["samples"]
    require(set(ref)=={str(i) for i in range(r6.TICKS)},"source coverage")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=24
    actual={a:ACTORS[b if swapped else a][1] for a,b in (("A","B"),("B","A"))}
    loaded={a:load_actor(a,track,directory) for a,track in actual.items()}
    rig_a,_,root_a=loaded["A"]
    rig_b,_,root_b=loaded["B"]
    require(rig_a.as_pointer()!=rig_b.as_pointer()
            and rig_a.animation_data.action.as_pointer()!=rig_b.animation_data.action.as_pointer()
            and root_a.as_pointer()!=root_b.as_pointer(),"aliased active actions or actors")
    require(root_a.location.x==-3.0 and root_b.location.x==3.0,"spatial ID changed")
    result={a+"_"+side:{"intended":[],"actual":[]} for a in ACTORS for side in r6.SIDES}
    for tick in r7.SCENE_TICKS:
        scene.frame_set(1+tick//r6.PER_FRAME,subframe=(tick%r6.PER_FRAME)/r6.PER_FRAME)
        bpy.context.view_layer.update()
        for actor,(_,skins,root) in loaded.items():
            require(root.location.x==ACTORS[actor][0],"root moved")
            for side,obj in skins.items():
                sample=points(obj)
                row=result[actor+"_"+side]
                row["intended"].append(r6.cloud_delta(witness(ref,actor,ACTORS[actor][1],side,tick),sample))
                row["actual"].append(r6.cloud_delta(witness(ref,actor,actual[actor],side,tick),sample))
    cell="swapped" if swapped else "correct"
    for label,row in result.items():
        require(len(row["intended"])==len(row["actual"])==1857,"coverage")
        for i in range(0,1857,160):
            r6.emit("r8_block",cell=cell,skin=label,offset=i,
                    intended=row["intended"][i:i+160],actual=row["actual"][i:i+160])
    summary={k:{"intended_max":max(v["intended"]),"actual_max":max(v["actual"]),
                "intended_over":sum(x>=EPS for x in v["intended"])} for k,v in result.items()}
    r6.emit("r8_result",cell=cell,n=1857,tracks=actual,track_hashes={a:PINS[t] for a,t in actual.items()},
            independent_rigs=True,independent_active_actions=True,summary=summary)
    require(all(v["actual_max"]<EPS for v in summary.values()),"actual track geometry mismatch")
    for label,v in summary.items():
        if swapped and label.endswith("_right"):
            require(v["intended_max"]>.001 and v["intended_over"]>100,"wrong actor track missed")
        else:
            require(v["intended_max"]<EPS,"correct track or unaffected channel failed")
    (directory/("r8-"+cell+".json")).write_text(json.dumps(summary,allow_nan=False))

if __name__=="__main__":
    require(tuple(bpy.app.version)==(5,2,5),"unadmitted Blender version")
    cell,folder=sys.argv[sys.argv.index("--")+1:]
    require(cell in ("correct","swapped"),"unknown cell")
    replay(Path(folder),cell=="swapped")

