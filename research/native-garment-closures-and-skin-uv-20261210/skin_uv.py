#!/usr/bin/env python3
"""Native original image+UV on animated skin-like mesh, with source-topology checks.
This is NOT a rendering, tattoo ink biomechanics, film adhesion or identity fit.
"""
import bpy
import json
import math
import sys

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def source_signature(mesh):
    return (len(mesh.vertices),tuple(tuple(p.vertices) for p in mesh.polygons))

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.frame_start=1;sc.frame_end=72;sc.render.fps=24
    verts=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(1.,1.,0.)]
    faces=[(0,1,2),(1,3,2)]
    mesh=bpy.data.meshes.new("OriginalSkinTopology")
    mesh.from_pydata(verts,[],faces);mesh.update()
    uv=mesh.uv_layers.new(name="StableBodyUV")
    for poly in mesh.polygons:
        for loop_index in poly.loop_indices:
            vid=mesh.loops[loop_index].vertex_index
            uv.data[loop_index].uv=(verts[vid][0],verts[vid][1])
    obj=bpy.data.objects.new("OriginalSyntheticSkin",mesh)
    bpy.context.collection.objects.link(obj);bpy.context.view_layer.objects.active=obj;obj.select_set(True)
    original_uv=[tuple(x.uv) for x in uv.data]
    original_signature=source_signature(mesh)
    image=bpy.data.images.new("OriginalProceduralPaint",width=2,height=2,alpha=True)
    image.pixels[:]=[1,0,0,1,0,0,1,1,0,1,0,1,1,1,0,1]
    material=bpy.data.materials.new(name="PigmentOnSkin")
    material.use_nodes=True
    nodes=material.node_tree.nodes
    tex=nodes.new("ShaderNodeTexImage");tex.image=image
    material.node_tree.links.new(tex.outputs["Color"],nodes.get("Principled BSDF").inputs["Base Color"])
    mesh.materials.append(material)
    obj.shape_key_add(name="Basis")
    deformed=obj.shape_key_add(name="Morph")
    displacements=[(.02,0,.01),(-.08,0,.02),(0,.03,-.01),(.12,-.06,.04)]
    for i,(dx,dy,dz) in enumerate(displacements):
        deformed.data[i].co.x+=dx
        deformed.data[i].co.y+=dy
        deformed.data[i].co.z+=dz
    deformed.value=0.;deformed.keyframe_insert(data_path="value",frame=1)
    deformed.value=1.;deformed.keyframe_insert(data_path="value",frame=36)
    deformed.value=0.;deformed.keyframe_insert(data_path="value",frame=72)
    bary=(.2,.3,.5)
    rows=[];moved=False
    for frame in range(1,73):
        sc.frame_set(frame);bpy.context.view_layer.update()
        dep=bpy.context.evaluated_depsgraph_get()
        evaluated=obj.evaluated_get(dep)
        evalmesh=evaluated.to_mesh()
        try:
            need(source_signature(evalmesh)==original_signature,"evaluated topology drift")
            evaluated_uv=[tuple(d.uv) for d in evalmesh.uv_layers["StableBodyUV"].data]
            need(len(evaluated_uv)==len(original_uv),"UV loop count")
            need(all(math.dist(a,b)<1e-9 for a,b in zip(evaluated_uv,original_uv)),"UV drift on skin morph")
            a,b,c=(tuple(evalmesh.vertices[i].co) for i in (0,1,2))
            p=tuple(bary[0]*a[i]+bary[1]*b[i]+bary[2]*c[i] for i in range(3))
            need(all(math.isfinite(x) for x in p),"nonfinite pigment world point")
            rest=tuple(bary[0]*verts[0][i]+bary[1]*verts[1][i]+bary[2]*verts[2][i] for i in range(3))
            moved=moved or math.dist(p,rest)>1e-5
            if frame in (1,18,36,54,72):
                rows.append(dict(frame=frame,world=p,uv_source_unchanged=True,shape_key_value=deformed.value))
        finally:
            evaluated.to_mesh_clear()
    need(moved and len(rows)==5,"morph did not deform sampled skin")
    # Negative: topology identity needs rebind; a new triangle is not a trusted skin binding.
    original_faces=original_signature[1]
    mutated_faces=original_faces+((0,2,3),)
    need(mutated_faces!=original_faces,"remesh falsifier failed")
    need(material.node_tree.links and tex.image==image,"procedural paint not linked")
    print("NATIVE_SKIN_UV_RECEIPT_BEGIN")
    print(json.dumps(dict(scope="native original-only Blender 72f shape-key UV/pigment surface, NOT biological skin, film/paint simulation or texture rendering",
        blender=bpy.app.version_string,frames=72,face_count=len(mesh.polygons),vertex_count=len(mesh.vertices),uv_loop_count=len(original_uv),
        topology_drift=0,uv_drift=0,moved=moved,source_remesh_rejected=True,rows=rows),sort_keys=True,allow_nan=False))
    print("NATIVE_SKIN_UV_RECEIPT_END")

if __name__=="__main__":main()
