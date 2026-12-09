"""Research-only sampled point containment against an evaluated convex closed prop.
Negative plane margin denotes strict interior; positive is NOT Euclidean clearance.
No triangle intersection, continuous collision, tissue contact or seal acceptance.
"""
import argparse
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

EPS = 2e-6

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def cross(a,b):
    x,y,z=a
    u,v,w=b
    return (y*w-z*v,z*u-x*w,x*v-y*u)

def planes(vertices, triangles):
    """Admit one convex, consistently outward oriented, closed triangular shell."""
    n=len(vertices)
    need(n>=4 and triangles and all(len(v)==3 and all(math.isfinite(x) for x in v) for v in vertices),"BAD_VERTICES")
    center=tuple(sum(v[i] for v in vertices)/n for i in range(3))
    directed=collections.Counter()
    adjacency=collections.defaultdict(set)
    used=set()
    out=[]
    for t in triangles:
        need(len(t)==3 and len(set(t))==3 and all(type(i) is int and 0<=i<n for i in t),"BAD_FACE")
        a,b,c=(vertices[i] for i in t)
        normal=cross(sub(b,a),sub(c,a))
        length=math.hypot(*normal)
        need(length>1e-12,"DEGENERATE_FACE")
        normal=tuple(x/length for x in normal)
        need(dot(normal,sub(center,a)) < -EPS,"NOT_OUTWARD_OR_ZERO_VOLUME")
        need(max(dot(normal,sub(v,a)) for v in vertices)<=EPS,"NONCONVEX")
        for i,j in zip(t,t[1:]+t[:1]):
            directed[i,j]+=1
            adjacency[i].add(j)
            adjacency[j].add(i)
        used.update(t)
        out.append((normal,a))
    need(used==set(range(n)) and all(v==1 and directed.get((j,i))==1 for (i,j),v in directed.items()),"NOT_CLOSED_OR_NONMANIFOLD")
    seen={0}
    todo=[0]
    while todo:
        for j in adjacency[todo.pop()]-seen:
            seen.add(j)
            todo.append(j)
    need(len(seen)==n,"DISCONNECTED")
    return out

def margin(point, supporting):
    need(len(point)==3 and all(math.isfinite(x) for x in point),"BAD_POINT")
    return max(dot(normal,sub(point,a)) for normal,a in supporting)

def controls():
    v=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(0.,0.,1.)]
    f=[(0,2,1),(0,1,3),(0,3,2),(1,2,3)]
    p=planes(v,f)
    for point,expected in [((.1,.1,.1),-.1),((0.,.1,.1),0.),((-.2,.1,.1),.2)]:
        need(abs(margin(point,p)-expected)<1e-12,"ANALYTIC_MARGIN")
    shift=(3.,-4.,5.)
    moved=[tuple(x+y for x,y in zip(a,shift)) for a in v]
    need(abs(margin((3.1,-3.9,5.1),planes(moved,f))+.1)<1e-12,"TRANSLATION")
    for bad_v,bad_f in [(v,f[:-1]),(v,[tuple(reversed(t)) for t in f]),(v,f+[f[0]]),(v,[(0,0,1)]+f[1:]),(v+[(9.,9.,9.)],f)]:
        try:
            planes(bad_v,bad_f)
        except ValueError:
            continue
        raise RuntimeError("INVALID_SHELL_ACCEPTED")
    try:
        margin((float("nan"),0.,0.),p)
    except ValueError:
        pass
    else:
        raise RuntimeError("INVALID_POINT_ACCEPTED")
    return 10

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def run(root, fixture):
    import bpy
    from mathutils import Vector
    from observe_surface import evaluated
    from verify_continuous_gate import admit_vertices
    packet_raw=(root/"envelope_anchor_factorial.json").read_bytes()
    witness_raw=(root/"factorial_vertex_witness.json").read_bytes()
    packet=json.loads(packet_raw)
    witness=json.loads(witness_raw)
    admit_vertices(witness,packet_raw)
    blend=root/"synthetic_face_r03.blend"
    blend_hash=sha(blend.read_bytes())
    need(packet["input_sha256"]["blend"]==blend_hash and packet["fixture_sha256"]==sha(fixture.read_bytes()),"SOURCE_BINDING")
    rest_raw=(root/"lower_lip_rest_skin_screen.json").read_bytes()
    need(packet["input_sha256"]["rest_skin"]==sha(rest_raw),"TREATMENT_BINDING")
    dz,dy,da=json.loads(rest_raw)["reference_translation_and_jaw"]
    need((dz,dy,da)==(-.04,.025,-.04),"REFERENCE_TREATMENT")
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
    scene=bpy.context.scene
    straw=bpy.data.objects["R03_Straw"]
    prop=bpy.data.objects["R03_CupAssembly"]
    hulls={}
    prop_witness=[]
    rows=[]
    for ref, row in zip(packet["records"],witness["records"]):
        sample=row["sample"]
        if sample not in hulls:
            scene.frame_set(sample//2000+1,subframe=(sample%2000)/2000.)
            pos=prop.location.copy()
            try:
                prop.location=pos+Vector((0,dy,dz))
                bpy.context.view_layer.update()
                local,world,faces=evaluated(straw,bpy.context.evaluated_depsgraph_get())
                hi=max(v.z for v in local)
                lo=min(v.z for v in local)
                for z,key in [(hi,"mouth_cap_world_m"),(lo,"far_cap_world_m")]:
                    end=[w for v,w in zip(local,world) if abs(v.z-z)<=1e-6]
                    need(bool(end),"MISSING_CAP")
                    center=sum(end,Vector((0.,0.,0.)))/len(end)
                    need(math.dist(center,ref[key])<=EPS,"NATIVE_PROP_REPLAY_DRIFT")
                hulls[sample]=planes([tuple(v) for v in world],faces)
                prop_witness.append({"sample":sample,"world_vertices_m":[tuple(v) for v in world],
                                     "local_z_m":[v.z for v in local],"triangles":faces})
            finally:
                prop.location=pos
                bpy.context.view_layer.update()
        support=hulls[sample]
        result={}
        for key in ("baseline","corrected"):
            values=[margin(v,support) for v in row[key]]
            result[key]={"strict_inside_vertices":sum(v < -EPS for v in values),
                         "boundary_band_vertices":sum(abs(v)<=EPS for v in values),
                         "outside_vertices":sum(v>EPS for v in values),
                         "min_signed_plane_margin_m":min(values)}
        rows.append({"mode":row["mode"],"interpolation":row["interpolation"],"sample":sample,**result})
    need(len(hulls)==192 and len(rows)==1152,"COVERAGE")
    need(sha(blend.read_bytes())==blend_hash,"INPUT_MUTATED")
    summary=[]
    for mode in ("hard","pre","in"):
        for interpolation in ("linear","smooth"):
            group=[r for r in rows if r["mode"]==mode and r["interpolation"]==interpolation]
            summary.append({"mode":mode,"interpolation":interpolation,
                            "baseline_inside_samples":sum(r["baseline"]["strict_inside_vertices"]>0 for r in group),
                            "corrected_inside_samples":sum(r["corrected"]["strict_inside_vertices"]>0 for r in group),
                            "corrected_min_margin_m":min(r["corrected"]["min_signed_plane_margin_m"] for r in group)})
    return {"schema":"scp.r03.convex_straw_vertex_containment.v0","packet_sha256":sha(packet_raw),
            "vertex_witness_sha256":sha(witness_raw),"blend_sha256":blend_hash,
            "records":rows,"summary":summary,"boundary_band_m":EPS,
            "prop_witness":prop_witness,
            "semantics":"MAX_OUTWARD_SUPPORTING_PLANE_MARGIN_NOT_OUTSIDE_DISTANCE",
            "physical_contact":"UNKNOWN","physical_or_activity_acceptance":False,"treatment_selected":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--artifact",type=Path)
    parser.add_argument("--fixture",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    count=controls()
    print("R03_CONVEX_STRAW_CONTROLS_PASS",count)
    if args.self_test:
        return
    need(all((args.artifact,args.fixture,args.out)),"MISSING_INPUT")
    result=run(args.artifact,args.fixture)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,allow_nan=False)
        f.write("\n")
    print("R03_CONVEX_STRAW_SCREEN",len(result["records"]),json.dumps(result["summary"]))

if __name__=="__main__":
    main()
