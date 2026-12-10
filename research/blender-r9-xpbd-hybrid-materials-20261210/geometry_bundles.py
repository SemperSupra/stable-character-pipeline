#!/usr/bin/env python3
"""Native original Geometry Bundles 5.2.5 end-to-end typed attachment.
This is assembly metadata transport across evaluated geometry, NOT armor
impact, actual hinge/cloth physics or soft-rigid stress coupling.
"""
import bpy
import json
import math

def require(ok,why):
    if not ok: raise RuntimeError(why)
def socket(node,name,direction):
    collection=node.inputs if direction=="INPUT" else node.outputs
    out=collection.get(name)
    if out is None:
        raise RuntimeError("R9_MISSING_"+direction+"_SOCKET "+node.bl_idname+
                           " wanted="+name+" available="+repr([(x.name,x.identifier) for x in collection]))
    return out
def link(tree,a,b):
    item=tree.links.new(a,b)
    require(item is not None and item.is_valid,"R9_INVALID_GEOMETRY_BUNDLE_LINK")
def group():
    tree=bpy.data.node_groups.new("R9OriginalWearableBundles","GeometryNodeTree")
    tree.interface.new_socket(name="Geometry",in_out="INPUT",socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Stiffness",in_out="INPUT",socket_type="NodeSocketFloat").default_value=1
    tree.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    inp=tree.nodes.new("NodeGroupInput");out=tree.nodes.new("NodeGroupOutput")
    comb=tree.nodes.new("NodeCombineBundle")
    comb.bundle_items.new("FLOAT","MembraneStiffness")
    comb.bundle_items.new("BOOLEAN","LoadBearing")
    st=tree.nodes.new("GeometryNodeSetGeometryBundle")
    get=tree.nodes.new("GeometryNodeGetGeometryBundle")
    sep=tree.nodes.new("NodeSeparateBundle")
    sep.bundle_items.new("FLOAT","MembraneStiffness")
    sep.bundle_items.new("BOOLEAN","LoadBearing")
    adjust=tree.nodes.new("ShaderNodeMath");adjust.operation="MULTIPLY"
    adjust.inputs[1].default_value=.025
    z=tree.nodes.new("ShaderNodeCombineXYZ")
    offset=tree.nodes.new("GeometryNodeSetPosition")
    link(tree,socket(inp,"Geometry","OUTPUT"),socket(st,"Geometry","INPUT"))
    link(tree,socket(inp,"Stiffness","OUTPUT"),socket(comb,"MembraneStiffness","INPUT"))
    socket(comb,"LoadBearing","INPUT").default_value=True
    link(tree,socket(comb,"Bundle","OUTPUT"),socket(st,"Bundle","INPUT"))
    link(tree,socket(st,"Geometry","OUTPUT"),socket(get,"Geometry","INPUT"))
    link(tree,socket(get,"Bundle","OUTPUT"),socket(sep,"Bundle","INPUT"))
    link(tree,socket(sep,"MembraneStiffness","OUTPUT"),adjust.inputs[0])
    link(tree,adjust.outputs[0],z.inputs["Z"])
    link(tree,socket(st,"Geometry","OUTPUT"),offset.inputs["Geometry"])
    link(tree,z.outputs["Vector"],offset.inputs["Offset"])
    link(tree,offset.outputs["Geometry"],socket(out,"Geometry","INPUT"))
    return tree,{"node_count":len(tree.nodes),"valid_links":len(tree.links),
                 "physical_fields":["MembraneStiffness","LoadBearing"]}

def sample(name,tree,stiffness,hidden):
    mesh=bpy.data.meshes.new("R9OriginalMesh_"+name)
    verts=[(-.2,-.2,0),(.2,-.2,0),(.2,.2,0),(-.2,.2,0)]
    mesh.from_pydata(verts,[],[(0,1,2,3)])
    mesh.update()
    obj=bpy.data.objects.new("R9OriginalWearable_"+name,mesh)
    bpy.context.collection.objects.link(obj)
    obj["wearable_role"]=name
    obj["mechanical_stiffness_param"]=stiffness
    obj["design_hidden"]=hidden
    obj.hide_render=hidden
    obj.modifiers.new("OriginalSourceCollider","COLLISION")
    mod=obj.modifiers.new("R9OriginalGeometryBundle","NODES")
    mod.node_group=tree
    entry=[i for i in tree.interface.items_tree
            if i.item_type=="SOCKET" and i.in_out=="INPUT" and i.name=="Stiffness"]
    require(len(entry)==1,"source input not typed")
    getattr(mod.properties.inputs,entry[0].identifier).value=stiffness
    obj.update_tag()
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    evaluated=obj.evaluated_get(dg)
    me=evaluated.to_mesh()
    try:
        coords=[tuple(v.co) for v in me.vertices]
    finally:
        evaluated.to_mesh_clear()
    require(len(coords)==4 and all(math.isfinite(x) for p in coords for x in p),
            "evaluated bundle geometry invalid")
    observed=sum(p[2] for p in coords)/4
    require(abs(observed-stiffness*.025)<1e-5,
            "typed bundle value did not reach geometry expression")
    require(any(m.type=="COLLISION" for m in obj.modifiers),
            "visual invisibility destroyed mechanical collider metadata")
    return {"role":name,"input_stiffness":stiffness,"observed_z_m":observed,
            "hidden":hidden,"collider_present":True,"vertices":len(coords)}

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require(bpy.app.version[:2]==(5,2),"not qualified LTS minor")
    tree,meta=group()
    roles=[("soft_underlay",.8,False),("rigid_plate",.16,False),
           ("invisible_restraint",.45,True),("art_direction_guide",.08,True)]
    observations=[sample(*r[:1],tree,r[1],r[2]) for r in roles]
    for r in observations:
        require(abs(r["observed_z_m"]-r["input_stiffness"]*.025)<1e-5,"bundle readback")
    require(observations[2]["hidden"] and observations[2]["collider_present"],
            "hidden source lost structural role")
    print("R9_BUNDLE_RECEIPT_BEGIN")
    print(json.dumps({"scope":"actual Blender5.2 source-original typed bundle set/get/readback, not native armor/cloth physical coupling",
      "blender":bpy.app.version_string,"tree":meta,"observations":observations,
      "source_original":True,"qualified_for_production":False},sort_keys=True,allow_nan=False))
    print("R9_BUNDLE_RECEIPT_END")

if __name__=="__main__":main()
