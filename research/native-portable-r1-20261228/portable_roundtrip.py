"""Public original, exact Blender 5.2.5 native GLB/skin animation seam."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native-articulation-r1-20261227"))
import native_roundtrip as fixture

EPS = 5e-6
CLOCK = 7680
BUDGETS = (8,14,32)  # microradians, distinct from fixed rate identifiers
PER_FRAME = CLOCK//24
TICKS = 20*PER_FRAME+1
SIDES = fixture.SIDES
BONES = [fixture.bone_name(side, seg) for side in SIDES for seg in ("upper","lower")]
require = fixture.require


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(phase, **data):
    print("SCP_PORTABLE_EVIDENCE="+json.dumps(dict(phase=phase,runtime=bpy.app.version_string,**data),sort_keys=True))


def cloud_delta(expected, observed):
    require(expected and observed, "empty point cloud")
    # Export display vertices may split at normals/UVs. Every observed and every
    # expected point must match; no dependence on importer vertex ordering.
    return max(max(min(math.dist(a,b) for b in observed) for a in expected),
               max(min(math.dist(a,b) for a in expected) for b in observed))


def source_export(path, rate):
    fixture.build()
    rig=fixture.get_rig()
    for side in SIDES:
        fixture.get_mesh(side).parent=rig  # identity transforms
    scene=bpy.context.scene
    require(rate%24==0 and CLOCK%(2*rate)==0,"rate must preserve source duration and midpoints")
    scale=rate//24
    scene.render.fps=rate
    scene.frame_start=1
    scene.frame_end=1+20*scale
    for offset,bent in ((0,False),(10,True),(20,False)):
        frame=1+offset*scale
        scene.frame_set(frame)
        fixture.pose(bent)
        for bone in rig.pose.bones:
            bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=bone.name)
        fixture.measure(bent)
    scene.frame_set(1)
    samples={}
    # Only the unmodified 24 fps scene supplies the comparison trajectory.
    if rate==24:
        for tick in range(TICKS):
            scene.frame_set(1+tick//PER_FRAME,subframe=(tick%PER_FRAME)/PER_FRAME)
            bpy.context.view_layer.update()
            samples[str(tick)]={side:point_cloud(side) for side in SIDES}
    scene.frame_set(1)
    result=bpy.ops.export_scene.gltf(
        filepath=str(path),export_format="GLB",export_animations=True,
        export_frame_range=True,export_force_sampling=True,export_skins=True,
        export_yup=True)
    require("FINISHED" in result and path.is_file(),"GLB export failed")
    path.with_suffix(".json").write_text(json.dumps(dict(glb=hash_file(path),rate=rate,samples=samples),allow_nan=False))
    emit("export",rate=rate,bytes=path.stat().st_size,sha256=hash_file(path))


def parse_glb(path):
    raw=path.read_bytes()
    require(len(raw)>=20,"truncated GLB")
    magic,version,length=struct.unpack_from("<4sII",raw)
    require((magic,version,length)==(b"glTF",2,len(raw)),"invalid GLB header")
    chunks={}
    off=12
    while off<len(raw):
        require(off+8<=len(raw),"truncated chunk header")
        size,kind=struct.unpack_from("<I4s",raw,off)
        off+=8
        require(size%4==0 and off+size<=len(raw),"invalid chunk size")
        require(kind not in chunks,"duplicate chunk")
        chunks[kind]=raw[off:off+size]
        off+=size
    require(set(chunks)=={b"JSON",b"BIN\x00"},"expected JSON and BIN")
    return json.loads(chunks[b"JSON"]),chunks[b"BIN\x00"]


def accessor(doc, buf, idx):
    spec=doc["accessors"][idx]
    require("sparse" not in spec,"unexpected sparse accessor")
    view=doc["bufferViews"][spec["bufferView"]]
    require(view["buffer"]==0,"unexpected external buffer")
    fmt={5121:"B",5123:"H",5125:"I",5126:"f"}[spec["componentType"]]
    n={"SCALAR":1,"VEC3":3,"VEC4":4,"MAT4":16}[spec["type"]]
    count=spec["count"]
    base=view.get("byteOffset",0)+spec.get("byteOffset",0)
    unpack=struct.Struct("<"+str(n)+fmt)
    stride=view.get("byteStride",unpack.size)
    end=base+(count-1)*stride+unpack.size
    require(count>0 and stride>=unpack.size and end<=view.get("byteOffset",0)+view["byteLength"]<=len(buf),"accessor bounds")
    data=[unpack.unpack_from(buf,base+i*stride) for i in range(count)]
    if spec.get("normalized"):
        denom={"B":255,"H":65535}.get(fmt)
        require(denom is not None,"unsupported normalized accessor")
        return [tuple(x/denom for x in row) for row in data]
    return data


def glb_audit(path):
    doc,buf=parse_glb(path)
    require(doc["asset"]["version"]=="2.0","asset version")
    require(len(doc["buffers"])==1 and "uri" not in doc["buffers"][0],"non-contained GLB")
    nodes=doc["nodes"]
    named={node.get("name"):i for i,node in enumerate(nodes)}
    require(all(bone in named for bone in BONES),"missing named joints")
    for side in SIDES:
        require(named[fixture.bone_name(side,"lower")] in nodes[named[fixture.bone_name(side,"upper")]].get("children",[]),"joint hierarchy drift")
    rows={}
    for side in SIDES:
        node=nodes[named["native_fixture_"+side]]
        skin=doc["skins"][node["skin"]]
        joints=skin["joints"]
        names=[nodes[i].get("name") for i in joints]
        require({fixture.bone_name(side,"upper"),fixture.bone_name(side,"lower")}.issubset(names),"skin joint set")
        require(len(accessor(doc,buf,skin["inverseBindMatrices"]))==len(joints),"bind matrix count")
        count=triangles=blended=0
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            require(primitive.get("mode",4)==4,"not triangles")
            at=primitive["attributes"]
            pos=accessor(doc,buf,at["POSITION"])
            joint=accessor(doc,buf,at["JOINTS_0"])
            weight=accessor(doc,buf,at["WEIGHTS_0"])
            indices=accessor(doc,buf,primitive["indices"])
            require(len(pos)==len(joint)==len(weight) and len(indices)%3==0,"vertex/index count")
            require(all(0<=idx[0]<len(pos) for idx in indices),"index range")
            for js,ws in zip(joint,weight):
                require(all(math.isfinite(w) and w>=0 for w in ws) and abs(sum(ws)-1)<1e-5,"weight normalization")
                active=[(names[j],w) for j,w in zip(js,ws) if w>1e-6]
                require(all(name in [fixture.bone_name(side,"upper"),fixture.bone_name(side,"lower")] for name,w in active),"cross-side skin label")
                if len(active)==2:
                    require(all(abs(w-0.5)<1e-5 for _,w in active),"mixed weight drift")
                    blended+=1
                else:
                    require(len(active)==1 and abs(active[0][1]-1)<1e-5,"single weight drift")
            count+=len(pos)
            triangles+=len(indices)//3
        require(count>=20 and triangles==36 and blended>=4,"fixture geometry/skin coverage")
        rows[side]={"vertices":count,"triangles":triangles,"blended_vertices":blended}
    targets=set()
    for animation in doc["animations"]:
        for channel in animation["channels"]:
            if channel["target"]["path"]=="rotation":
                target=channel["target"]["node"]
                targets.add(nodes[target].get("name"))
                sample=animation["samplers"][channel["sampler"]]
                times=accessor(doc,buf,sample["input"])
                require(len(times)>=3 and abs(times[-1][0]-times[0][0]-20/24)<2e-5,"animation duration")
    require(set(BONES).issubset(targets),"rotation coverage")
    return rows


def point_cloud(side):
    obj=bpy.data.objects["native_fixture_"+side]
    require(obj.type=="MESH" and any(m.type=="ARMATURE" and m.object for m in obj.modifiers),"import skin missing")
    eva=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=eva.to_mesh()
    try:
        require(len(mesh.vertices)>=20,"import point count")
        return [tuple(eva.matrix_world@v.co) for v in mesh.vertices]
    finally:
        eva.to_mesh_clear()


def angular_gap(q0, q1, actual, t):
    # Short-arc normalized interpolation approximates the local channel curve.
    # This is only a key selector. Native reimport measures geometry separately.
    sign = -1 if sum(a*b for a,b in zip(q0,q1)) < 0 else 1
    def unit(v):
        norm=math.hypot(*v)
        require(0.99 < norm < 1.01, "rotation norm")
        return tuple(x/norm for x in v)
    approx=unit(tuple((1-t)*a+t*sign*b for a,b in zip(q0,q1)))
    target=unit(actual)
    return 2*min(math.dist(approx,target),math.dist(approx,tuple(-v for v in target)))


def keep_indices(curves, tolerance):
    count=len(curves[0])
    require(count==401 and all(len(c)==count for c in curves),"fixed control length")
    # Extend candidate intervals only while
    # every interior rotation in every channel remains within the chord budget.
    keep=[0]
    for stop in (count//2,count-1):
        while keep[-1]<stop:
            i=keep[-1]
            last=i+1
            for j in range(i+2,min(stop,i+16)+1):
                if any(angular_gap(c[i],c[j],c[k],(k-i)/(j-i))>tolerance
                       for k in range(i+1,j) for c in curves):
                    break
                last=j
            keep.append(last)
    return keep


def write_glb(output,doc,binary):
    meta=json.dumps(doc,separators=(",",":"),allow_nan=False).encode()
    meta+=b" "*(-len(meta)%4)
    output.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(meta)+len(binary))+
                       struct.pack("<I4s",len(meta),b"JSON")+meta+
                       struct.pack("<I4s",len(binary),b"BIN\x00")+binary)


def align_epoch(root):
    """Shift all sampler clocks together. Leave geometry and channel values alone."""
    original=root/"native-8.glb"
    witness=json.loads(original.with_suffix(".json").read_text())
    require(witness["glb"]==hash_file(original)=="4f731f5cf593b5846e74a76f4194d5d6eb44ac92560adc87f74825d8156ea639",
            "different adaptive control")
    doc,buf=parse_glb(original)
    before=[accessor(doc,buf,i) for i in range(len(doc["accessors"]))]
    clocks={sm["input"] for anim in doc["animations"] for sm in anim["samplers"]}
    outputs={sm["output"] for anim in doc["animations"] for sm in anim["samplers"]}
    require(clocks and clocks.isdisjoint(outputs),"invalid sampler mapping")
    epoch=min(before[i][0][0] for i in clocks)
    require(abs(epoch-1/480)<1e-7,"unexpected source epoch")
    shift=1/24-epoch
    binary=bytearray(buf)
    expected=list(before)
    for i in clocks:
        spec=doc["accessors"][i]
        view=doc["bufferViews"][spec["bufferView"]]
        require(spec["componentType"]==5126 and spec["type"]=="SCALAR"
                and not spec.get("normalized"),"unexpected clock")
        base=view.get("byteOffset",0)+spec.get("byteOffset",0)
        values=[]
        for j,(time,) in enumerate(before[i]):
            off=base+j*view.get("byteStride",4)
            struct.pack_into("<f",binary,off,time+shift)
            new=struct.unpack_from("<f",binary,off)[0]
            require(abs(new-time-shift)<1e-7 and (not values or new>values[-1][0]),"clock drift")
            values.append((new,))
        expected[i]=values
        spec.update(min=[values[0][0]],max=[values[-1][0]])
    output=root/"native-aligned.glb"
    write_glb(output,doc,binary)
    after,data=parse_glb(output)
    require([accessor(after,data,i) for i in range(len(expected))]==expected,
            "non-time accessor changed")
    witness.update(rate="aligned",glb=hash_file(output),control=hash_file(original))
    output.with_suffix(".json").write_text(json.dumps(witness))
    emit("alignment",shift_s=shift,clocks=len(clocks),accessors=len(expected),
         bytes=output.stat().st_size,sha256=hash_file(output))


def adaptive(root, budget):
    source=root/"native-480.glb"
    require(hash_file(source)=="7fef78550e8702e400e0cb68d517815184263308818768a2da31712a074c98da",
            "different 480 Hz control")
    doc,buf=parse_glb(source)
    original=[accessor(doc,buf,i) for i in range(len(doc["accessors"]))]
    rotations=set()
    clocks=set()
    other=set()
    for anim in doc["animations"]:
        for ch in anim["channels"]:
            sm=anim["samplers"][ch["sampler"]]
            if ch["target"]["path"]!="rotation":
                other.update((sm["input"],sm["output"]))
                continue
            require(sm.get("interpolation","LINEAR")=="LINEAR","nonlinear rotation")
            rotations.add(sm["output"])
            clocks.add(sm["input"])
    selected=rotations|clocks
    require(rotations and not selected&other and not clocks&rotations,"coupled channels")
    for idx in clocks:
        times=original[idx]
        require(len(times)==401 and all(abs(t[0]-times[0][0]-i/480)<2e-6
                for i,t in enumerate(times)),"fixed source clock")
    keep=keep_indices([original[i] for i in sorted(rotations)],budget*1e-6)
    require(3<=len(keep)<401,"no key savings")
    replacements={}
    expected=list(original)
    for idx in selected:
        spec=doc["accessors"][idx]
        vi=spec["bufferView"]
        view=doc["bufferViews"][vi]
        width=4 if idx in clocks else 16
        require(spec["componentType"]==5126 and spec.get("byteOffset",0)==0
                and view.get("byteStride",width)==width and view["byteLength"]==401*width,
                "unexpected layout")
        values=[original[idx][i] for i in keep]
        expected[idx]=values
        payload=b"".join(struct.pack("<"+str(width//4)+"f",*row) for row in values)
        require(vi not in replacements or replacements[vi]==payload,"aliased view")
        replacements[vi]=payload
        spec["count"]=len(keep)
        for key,fn in (("min",min),("max",max)):
            if key in spec:
                spec[key]=[fn(col) for col in zip(*values)]
    binary=bytearray()
    for vi,view in enumerate(doc["bufferViews"]):
        start=view.get("byteOffset",0)
        data=replacements.get(vi,buf[start:start+view["byteLength"]])
        view.update(byteOffset=len(binary),byteLength=len(data))
        binary.extend(data)
        binary.extend(bytes(-len(binary)%4))
    doc["buffers"][0]["byteLength"]=len(binary)
    output=root/("native-"+str(budget)+".glb")
    write_glb(output,doc,binary)
    after,data=parse_glb(output)
    require([accessor(after,data,i) for i in range(len(expected))]==expected,
            "repacked accessor drift")
    glb_audit(output)
    output.with_suffix(".json").write_text(json.dumps(dict(
        glb=hash_file(output),rate=budget,kept=keep,parent=hash_file(source))))
    emit("reduction",budget_urad=budget,keys=len(keep),bytes=output.stat().st_size,
         sha256=hash_file(output),kept=keep,accessors=len(expected))


def import_replay(path, rate, baseline):
    audit=glb_audit(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=24
    result=bpy.ops.import_scene.gltf(filepath=str(path))
    require("FINISHED" in result,"GLB import failed")
    rigs=[obj for obj in bpy.context.scene.objects if obj.type=="ARMATURE"]
    require(len(rigs)==1 and all(bone in rigs[0].data.bones for bone in BONES),"import rig/joint identity")
    rig=rigs[0]
    require(rig.animation_data and rig.animation_data.action,"import active animation missing")
    start,end=rig.animation_data.action.frame_range
    require(abs(end-start-20)<1e-3,"import animation duration")
    observed={}
    for name,frame,bent in (("rest",start,False),("articulated",(start+end)/2,True),("restored",end,False)):
        scene.frame_set(math.floor(frame),subframe=frame-math.floor(frame))
        bpy.context.view_layer.update()
        errors={side:cloud_delta(fixture.expected(side,bent),point_cloud(side)) for side in SIDES}
        require(all(err<EPS for err in errors.values()),name+" import oracle mismatch "+str(errors))
        observed[name]=errors
    witness=json.loads(path.with_suffix(".json").read_text())
    require(witness["glb"]==hash_file(path) and witness["rate"]==rate,"candidate binding")
    reference=json.loads(baseline.with_suffix(".json").read_text())
    require(reference["glb"]==hash_file(baseline) and reference["rate"]==24,"source binding")
    samples=reference["samples"]
    require(set(samples)=={str(i) for i in range(TICKS)},"source clock")
    for row in samples.values():
        require(set(row)==set(SIDES) and all(len(points)>=20 and all(
            len(p)==3 and all(math.isfinite(x) for x in p) for p in points)
            for points in row.values()),"invalid source geometry")
    if rate=="aligned":
        require(witness["control"]==hash_file(path.with_name("native-8.glb")),"adaptive binding")
        require(abs(start-1)<1e-5 and abs(end-21)<1e-5,"wrong scene epoch")
    if rate in BUDGETS or rate=="aligned":
        require(witness["parent"]==hash_file(path.with_name("native-480.glb")),"control binding")
        ticks=[i*(CLOCK//480) for i in witness["kept"]]
    else:
        ticks=list(range(0,TICKS,CLOCK//rate))
    require(ticks[0]==0 and ticks[-1]==TICKS-1 and ticks==sorted(set(ticks)),"invalid key clock")
    tick_set=set(ticks)
    midpoints=[(a+b)//2 for a,b in zip(ticks,ticks[1:])]
    baked=[]
    holdouts=[]
    trajectory=[]
    for tick in range(TICKS):
        frame=start+tick/PER_FRAME
        scene.frame_set(math.floor(frame),subframe=frame-math.floor(frame))
        bpy.context.view_layer.update()
        source=samples[str(tick)]
        errors=[]
        for side in SIDES:
            points=point_cloud(side)
            require(all(math.isfinite(x) for p in points for x in p),"nonfinite point")
            errors.append(cloud_delta(source[side],points))
            if tick==5*PER_FRAME:
                shifted=cloud_delta(samples[str(6*PER_FRAME)][side],points)
                require(shifted>0.001,"one-frame negative failed")
        error=max(errors)
        trajectory.append(error)
        if tick in tick_set:
            baked.append(error)
        else:
            holdouts.append(error)
    emit("trajectory",rate=rate,frames=len(trajectory[::PER_FRAME]),integer_max_m=max(trajectory[::PER_FRAME]),
         baked_count=len(baked),baked_max_m=max(baked),holdout_count=len(holdouts),
         holdout_max_m=max(holdouts),holdout_over=sum(e>=EPS for e in holdouts),
         worst_tick=trajectory.index(max(trajectory)),eps_m=EPS,
         one_frame_negative=True,clock=CLOCK,midpoint_max_m=max(trajectory[t] for t in midpoints),
         unseen_max_m=max(trajectory[1::2]),adaptive=rate in BUDGETS or rate=="aligned")
    for offset in range(0,TICKS,160):
        emit("block",rate=rate,offset=offset,errors_m=trajectory[offset:offset+160])
    require(max(baked)<EPS,"baked trajectory mismatch")
    return_value=dict(rate=rate,max_m=max(trajectory),glb=hash_file(path),bytes=path.stat().st_size)
    if rate in (8,"aligned"):
        # Independent shared timeline: never subtract or add the imported start.
        absolute=[]
        for tick in range(TICKS):
            scene.frame_set(1+tick//PER_FRAME,subframe=(tick%PER_FRAME)/PER_FRAME)
            bpy.context.view_layer.update()
            errors=[]
            for side in SIDES:
                points=point_cloud(side)
                require(all(math.isfinite(x) for p in points for x in p),"nonfinite absolute geometry")
                errors.append(cloud_delta(samples[str(tick)][side],points))
            absolute.append(max(errors))
        for offset in range(0,TICKS,160):
            emit("absolute_block",rate=rate,offset=offset,errors_m=absolute[offset:offset+160])
        emit("absolute",rate=rate,start=start,end=end,max_m=max(absolute),
             over=sum(v>=EPS for v in absolute),worst_tick=absolute.index(max(absolute)))
        if rate==8:
            require(abs(start-1)>0.9 and max(absolute)>0.001,"unshifted negative missed")
        else:
            require(max(absolute)<EPS,"absolute motion mismatch")
        return_value.update(absolute_max_m=max(absolute))
    mid=(start+end)/2
    scene.frame_set(math.floor(mid),subframe=mid-math.floor(mid))
    bpy.context.view_layer.update()
    wrong_time={side:cloud_delta(fixture.expected(side,False),point_cloud(side)) for side in SIDES}
    require(all(err>0.02 for err in wrong_time.values()),"negative wrong frame not detected")
    # Actual imported mesh negative, applied in rest state. Not saved.
    scene.frame_set(math.floor(start),subframe=start-math.floor(start))
    obj=bpy.data.objects["native_fixture_left"]
    for v in obj.data.vertices:
        v.co.z+=0.002
    obj.data.update()
    bpy.context.view_layer.update()
    displacement=cloud_delta(fixture.expected("left",False),point_cloud("left"))
    require(displacement>0.00199,"negative imported displacement not detected")
    emit("fresh_import",glb=audit,frame_range=[start,end],oracle_max_m=observed,
         negative_wrong_time_m=wrong_time,negative_import_displacement_m=displacement,sha256=hash_file(path))
    path.with_suffix(".result").write_text(json.dumps(return_value,allow_nan=False))


if __name__=="__main__":
    require(tuple(bpy.app.version)==(5,2,5),"unadmitted Blender version")
    phase,directory,fps=sys.argv[sys.argv.index("--")+1:]
    rate="aligned" if fps=="aligned" else int(fps)
    require(phase in ("export","import") and rate in (24,480,8,"aligned"),"experiment cell")
    root=Path(directory).resolve()
    path=root/("native-"+fps+".glb")
    if phase=="export":
        if rate=="aligned":
            align_epoch(root)
        elif rate in BUDGETS:
            adaptive(root,rate)
        else:
            source_export(path,rate)
    else:
        import_replay(path,rate,root/"native-24.glb")
