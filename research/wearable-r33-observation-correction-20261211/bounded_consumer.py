"""Original native geometry producer + separate stdlib consumer; no native force claim."""
from fractions import Fraction as F
import copy, hashlib, json, math, os, sys
from pathlib import Path

TETS=((0,1,2,3),(0,2,1,4))
FACES=((1,2,3),(0,3,2),(0,1,3),(2,1,4),(0,4,1),(0,2,4))
IDS=(101,102,103,104,105)
BASE=((0.,0.,0.),(.25,0.,0.),(0.,.25,0.),(0.,0.,.125),(0.,0.,-.125))
MODES=("uniform_shear","region_redistribution")
def need(ok,msg):
    if not ok: raise ValueError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(x):return hashlib.sha256(b"scp.native.material.capture.v1\0"+canonical(x)).hexdigest()
def attach(rows):
    prev=""
    out=[]
    for r in rows:
        rec={"prev":prev,"observation":r}
        h=digest(rec);out.append({**rec,"sha256":h});prev=h
    return out
def build(bpy):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.fps=24;s.render.fps_base=1.;s.frame_start=1;s.frame_end=3
    for mode in MODES:
        m=bpy.data.meshes.new(mode);m.from_pydata(BASE,[],FACES);m.update()
        attr=m.attributes.new("source_id","INT","POINT")
        for i,k in enumerate(IDS):attr.data[i].value=k
        o=bpy.data.objects.new(mode,m);bpy.context.collection.objects.link(o)
        o.shape_key_add(name="Basis")
        key=o.shape_key_add(name="AuthoredDelta")
        for i,(x,y,z) in enumerate(BASE):
            if mode=="uniform_shear":key.data[i].co=(x+z/4,y,z)
            else:key.data[i].co=(x,y,z+.0625 if i>=3 else z)
        driver=key.driver_add("value").driver
        driver.type="SCRIPTED";driver.expression="(frame-1)/2"
        need(driver.is_simple_expression,"unsafe expression")
def capture(bpy,revision):
    s=bpy.context.scene;need(s.render.fps==24 and s.render.fps_base==1.,"clock")
    rows=[]
    for mode in MODES:
        for tick in range(17):
            s.frame_set(1+tick//8,subframe=(tick%8)/8)
            bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get();ev=bpy.data.objects[mode].evaluated_get(dg)
            mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
            try:
                attr=mesh.attributes.get("source_id")
                need(attr is not None and attr.domain=="POINT","missing source ids")
                row=dict(revision=revision,fixture=mode,tick=tick,fps=24,seconds=str(F(tick,192)),source_ids=[d.value for d in attr.data],faces=[list(p.vertices) for p in mesh.polygons],vertices=[[str(F(float(v))) for v in x.co] for x in mesh.vertices],scope="evaluated_local_geometry")
                rows.append(row)
            finally:ev.to_mesh_clear()
    return attach(rows)
def expected(mode,tick):
    # Independent reference, direct dyadic endpoint formula.
    t=F(tick,16)
    v=[(F(0),F(0),F(0)),(F(1,4),F(0),F(0)),(F(0),F(1,4),F(0)),(F(0),F(0),F(1,8)),(F(0),F(0),F(-1,8))]
    if mode=="uniform_shear":
        return [(x+z*t/4,y,z) for x,y,z in v]
    if mode=="region_redistribution":
        return v[:3]+[(F(0),F(0),(1+t/2)/8),(F(0),F(0),(-1+t/2)/8)]
    raise ValueError("fixture")
def signed6(v,ids):
    a,b,c,d=(v[i] for i in ids)
    x,y,z=[tuple(q-r for q,r in zip(p,a)) for p in (b,c,d)]
    return x[0]*(y[1]*z[2]-y[2]*z[1])+x[1]*(y[2]*z[0]-y[0]*z[2])+x[2]*(y[0]*z[1]-y[1]*z[0])
def ulp(q):
    # All permitted moving coordinates are nonzero normal dyadic binary32 values.
    need(q!=0,"zero ULP not allowed")
    return F(2)**(math.frexp(abs(float(q)))[1]-24)
def consume(records,revision):
    need(len(revision)==40 and all(c in "0123456789abcdef" for c in revision),"revision format")
    need(type(records) is list and len(records)==34,"record census")
    keys={"revision","fixture","tick","fps","seconds","source_ids","faces","vertices","scope"}
    prior="";global_false=0;legacy_exact=0;nonexact_coordinates=0;max_error=F(0);max_ulp_ratio=F(0)
    for rec,(mode,tick) in zip(records,((m,t) for m in MODES for t in range(17))):
        need(set(rec)=={"prev","observation","sha256"} and rec["prev"]==prior,"chain")
        row=rec["observation"];need(set(row)==keys,"observation schema")
        h=digest({"prev":prior,"observation":row});need(h==rec["sha256"],"digest")
        prior=h
        need(row["revision"]==revision and row["fixture"]==mode and type(row["tick"]) is int and row["tick"]==tick,"identity")
        need(type(row["fps"]) is int and row["fps"]==24 and row["seconds"]==str(F(tick,192)),"physical clock")
        need(row["scope"]=="evaluated_local_geometry" and row["source_ids"]==list(IDS) and row["faces"]==[list(f) for f in FACES],"indexed scope")
        need(len(row["vertices"])==5 and all(len(p)==3 and all(type(q) is str for q in p) for p in row["vertices"]),"coordinates")
        v=[tuple(F(q) for q in p) for p in row["vertices"]]
        target=expected(mode,tick)
        legacy_exact+=v==target
        # Narrow observation contract for this authored fixture only:
        # only shear-tip x coordinates with a nonzero exact reference may vary,
        # by at most one binary32 ULP at the expected value. All others exact.
        # This is an observed-fixture qualification, not a proof of Blender's
        # general interpolation accuracy. Preserve exact model and determinant.
        for i,(p,q) in enumerate(zip(v,target)):
            for axis,(actual,want) in enumerate(zip(p,q)):
                error=abs(actual-want)
                guard=ulp(want) if mode=="uniform_shear" and i in (3,4) and axis==0 and want!=0 else F(0)
                need(error<=guard,"independent bounded authored witness")
                nonexact_coordinates+=error!=0
                max_error=max(max_error,error)
                if guard:max_ulp_ratio=max(max_ulp_ratio,error/guard)
        J=[signed6(v,t)*128 for t in TETS]
        wanted=[F(1),F(1)] if mode=="uniform_shear" else [1+F(tick,32),1-F(tick,32)]
        need(J==wanted and sum(J)==2 and min(J)>0,"local determinant")
        global_false+=J!=[F(1),F(1)]
    return dict(records=len(records),vertices=5*len(records),local_tets=2*len(records),global_only_false_accept=global_false,legacy_exact_records=legacy_exact,nonexact_coordinates=nonexact_coordinates,max_coordinate_error_m=str(max_error),max_ulp_ratio=str(max_ulp_ratio),final_record_sha256=prior)
def test_consumer(path,revision):
    raw=path.read_bytes();records=json.loads(raw)
    need(canonical(records)==raw,"canonical bytes")
    result=consume(records,revision)
    rows=[r["observation"] for r in records]
    mutations=[
        lambda r:r.pop(),
        lambda r:r.__setitem__(1,copy.deepcopy(r[0])),
        lambda r:r[4].__setitem__("revision","0"*40),
        lambda r:r[4].__setitem__("fps",48),
        lambda r:r[4].__setitem__("seconds","0"),
        lambda r:r[4]["source_ids"].__setitem__(1,101),
        lambda r:r[4]["faces"].reverse(),
        lambda r:r[4]["vertices"][3].__setitem__(2,"1/4"),
        lambda r:r[4].__setitem__("scope","measured_contact_force"),
        lambda r:r[4].__setitem__("force_n",0),
        lambda r:r[4]["vertices"][3].__setitem__(0,str(F(1,128)+2*ulp(F(1,128)))),
        lambda r:r[0]["vertices"][3].__setitem__(0,"1/1073741824"),
    ]
    for mutate in mutations:
        changed=copy.deepcopy(rows);mutate(changed)
        try:consume(attach(changed),revision)
        except ValueError:pass
        else:raise RuntimeError("rehashed semantic negative accepted")
    broken=copy.deepcopy(records);broken[4]["prev"]="0"*64
    try:consume(broken,revision)
    except ValueError:pass
    else:raise RuntimeError("wrong predecessor accepted")
    print("R33_CONSUMER "+json.dumps(dict(lane="native_capture",negative_controls=len(mutations)+1,receipt_sha256=hashlib.sha256(raw).hexdigest(),**result),sort_keys=True),flush=True)

if __name__=="__main__":
    if "--" in sys.argv:
        import bpy
        mode,out,revision=sys.argv[sys.argv.index("--")+1:]
        path=Path(out)
        if mode=="capture":build(bpy)
        elif mode!="reopen":raise ValueError("mode")
        rows=capture(bpy,revision)
        (path/(mode+".json")).write_bytes(canonical(rows))
        if mode=="capture":bpy.ops.wm.save_as_mainfile(filepath=str(path/"capture.blend"))
        print("R33_PRODUCER "+json.dumps(dict(mode=mode,records=len(rows),sha256=hashlib.sha256(canonical(rows)).hexdigest())),flush=True)
    else:
        test_consumer(Path(sys.argv[1]),sys.argv[2])
