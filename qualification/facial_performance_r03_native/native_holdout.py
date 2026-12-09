"""Native rest-mesh and prop-clock holdout; original fictional proxy, not anatomy."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from observe_surface import evaluated, require
from screen_rest_skin import validate_weights, error
from screen_continuous_gate import gate_weights, ANCHORS

CLOCKS=tuple(range(0,96000,1000))
FACTORS=tuple((m,i) for m in ("hard","pre","in") for i in ("linear","smooth"))
# Authored before observing held-out outcomes. Non-affine, asymmetric rest mesh.
VARIANTS=(("reference",False,0),("rest_asymmetry",True,0),("prop_delay",False,1000),("combined",True,1000))
BOUNDS=(24000,30000,42000,52000)

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def frame(scene,t): scene.frame_set(t//2000+1,subframe=(t%2000)/2000.)
def arr(points): return [list(p) for p in points]

def run(blend,fixture):
    before_sha=sha(blend)
    variants=[]
    reference_deltas=None
    for name,morph,delay in VARIANTS:
        bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
        scene=bpy.context.scene
        rig=bpy.data.objects["R03_FaceRig"]
        jaw=rig.pose.bones["jaw"]
        low=bpy.data.objects["R03_LowerLip"]
        straw=bpy.data.objects["R03_Straw"]
        prop=bpy.data.objects["R03_CupAssembly"]
        mod=validate_weights(low,rig)
        rest=[v.co.copy() for v in low.data.vertices]
        # Fit no held-out parameters: original anchors supply frozen displacements.
        if reference_deltas is None:
            reference_deltas={}
            for anchor in ANCHORS:
                frame(scene,anchor)
                jaw.rotation_euler.x-=.04
                bpy.context.view_layer.update()
                skin=rig.matrix_world @ jaw.matrix @ jaw.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
                inv=low.matrix_world.inverted() @ skin.inverted() @ low.matrix_world
                reference_deltas[anchor]=[inv@v-v for v in rest]
        # Apply an independently authored, asymmetric non-affine shape at
        # the editable rest mesh, before native rig evaluation; no array postprocessing.
        if morph:
            center=sum(rest,Vector((0.,0.,0.)))/len(rest)
            for vertex,old in zip(low.data.vertices,rest):
                x,y,z=old-center
                u=x/.27
                vertex.co=old+Vector((.018*u*u-.011*u,.012*u*z/.067,.014*(1-u*u)+.009*u))
            low.data.update()
        held=[v.co.copy() for v in low.data.vertices]
        require((error(held,rest)>.01)==morph,"HOLDOUT_MORPHOLOGY")
        basis=low.shape_key_add(name="Basis",from_mix=False)
        keys={}
        for anchor in ANCHORS:
            key=low.shape_key_add(name="FrozenSourceDelta"+str(anchor),from_mix=False)
            for v,base,delta in zip(key.data,held,reference_deltas[anchor]): v.co=base+delta
            keys[anchor]=key
        require(error([v.co.copy() for v in basis.data],held)<3e-6,"HOLDOUT_BASIS")
        edges=[list(e.vertices) for e in low.data.edges]
        poses=[]
        topology=None
        for t in CLOCKS:
            for k in keys.values(): k.value=0.
            frame(scene,max(0,t-delay))
            delayed=prop.location.copy()
            frame(scene,t)
            prop.location=delayed+Vector((0,.025,-.04))
            jaw.rotation_euler.x-=.04
            bpy.context.view_layer.update()
            dep=bpy.context.evaluated_depsgraph_get()
            _,base,tri=evaluated(low,dep)
            _,hull,faces=evaluated(straw,dep)
            skin=rig.matrix_world @ jaw.matrix @ jaw.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
            world=low.matrix_world.copy()
            require(mod.show_viewport and error(base,[skin@(world@v) for v in held])<3e-6,"HOLDOUT_SKIN")
            if topology is None: topology=tri
            require(tri==topology,"HOLDOUT_TOPOLOGY")
            corrected=[]
            for mode,interpolation in FACTORS:
                w=gate_weights(t,mode,BOUNDS,interpolation)
                for anchor,k in keys.items(): k.value=w[ANCHORS.index(anchor)]
                bpy.context.view_layer.update()
                _,actual,tri2=evaluated(low,bpy.context.evaluated_depsgraph_get())
                expected=[skin@(world@(v+sum((reference_deltas[a][j]*wa for a,wa in zip(ANCHORS,w)),Vector((0.,0.,0.))))) for j,v in enumerate(held)]
                require(tri2==tri and error(actual,expected)<3e-6,"HOLDOUT_NATIVE_REPLAY")
                corrected.append(arr(actual))
            poses.append({"sample":t,"baseline":arr(base),"prop_vertices":arr(hull),"prop_triangles":faces,"corrected":corrected})
        variants.append({"id":name,"morph":morph,"delay":delay,"rest":arr(held),"edges":edges,"triangles":topology,"poses":poses})
    require(sha(blend)==before_sha,"SOURCE_BLEND_CHANGED")
    return {"schema":"scp.r03.native_holdout.v0","source_blend_sha256":before_sha,"fixture_sha256":sha(fixture),
            "source_anchor_deltas":{str(k):arr(v) for k,v in reference_deltas.items()},"factors":FACTORS,"variants":variants,
            "physical_contact":"UNKNOWN","physical_or_activity_acceptance":False,"treatment_selected":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("artifact","fixture","out"): p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    result=run(a.artifact/"synthetic_face_r03.blend",a.fixture)
    with a.out.open("x") as f: json.dump(result,f,separators=(",",":"),allow_nan=False)
    print("R03_NATIVE_HOLDOUT",len(result["variants"]),len(CLOCKS),len(FACTORS),sha(a.out))
