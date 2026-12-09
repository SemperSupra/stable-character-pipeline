"""Independent replay of native holdout witnesses, sampled geometry only."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from collections import Counter
from verify_signed_straw import need, reconstruct, triangle_screen, validate_temporal_topology
from verify_interleaved import pareto

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_bytes())
def diff(a,b):
    need(len(a)==len(b) and len(a)>0,"POINT_COVERAGE")
    return max(math.dist(x,y) for x,y in zip(a,b))
def clock(rows):
    need([r["sample"] for r in rows]==list(range(0,96000,1000)) and all(type(r["sample"]) is int for r in rows),"HOLDOUT_CLOCK")
def controls():
    rows=[{"sample":s} for s in range(0,96000,1000)]
    clock(rows)
    for invalid in (rows[:-1],rows[:1]+rows,[dict(rows[0],sample=False)]+rows[1:]):
        try: clock(invalid)
        except ValueError: continue
        raise RuntimeError("INVALID_CLOCK_ACCEPTED")
    return 3

def verify(root,fixture):
    packet=read(root/"native_holdout.json")
    original=read(root/"interleaved_vertex_witness.json")
    need(packet["schema"]=="scp.r03.native_holdout.v0" and packet["source_blend_sha256"]==sha(root/"synthetic_face_r03.blend") and packet["fixture_sha256"]==sha(fixture),"HOLDOUT_BINDING")
    need(packet["physical_contact"]=="UNKNOWN" and packet["physical_or_activity_acceptance"] is False and packet["treatment_selected"] is False,"HOLDOUT_ACCEPTANCE")
    factors=[(m,i) for m in ("hard","pre","in") for i in ("linear","smooth")]
    need(packet["factors"]==[list(x) for x in factors],"HOLDOUT_FACTORS")
    variants=packet["variants"]
    need([(v["id"],v["morph"],v["delay"]) for v in variants]==[("reference",False,0),("rest_asymmetry",True,0),("prop_delay",False,1000),("combined",True,1000)],"HOLDOUT_VARIANTS")
    orig={(r["mode"],r["interpolation"],r["sample"]):r for r in original["records"] if r["sample"]%1000==0}
    props={r["sample"]:r for r in original["prop_witness"]}
    ref=variants[0]
    need(ref["rest"]==variants[2]["rest"] and variants[1]["rest"]==variants[3]["rest"] and diff(ref["rest"],variants[1]["rest"])>.01,"HOLDOUT_REST")
    # Independent formula for the frozen asymmetric source rest geometry.
    center=[math.fsum(v[k] for v in ref["rest"])/len(ref["rest"]) for k in range(3)]
    expected=[]
    for v in ref["rest"]:
        x,y,z=[a-b for a,b in zip(v,center)]
        u=x/.27
        expected.append([v[0]+.018*u*u-.011*u,v[1]+.012*u*z/.067,v[2]+.014*(1-u*u)+.009*u])
    need(diff(expected,variants[1]["rest"])<3e-6,"HOLDOUT_REST_ORACLE")
    outputs=[]
    max_ref=max_delay=0.
    for variant in variants:
        clock(variant["poses"])
        edges,tri=variant["edges"],variant["triangles"]
        need(edges==ref["edges"] and tri==ref["triangles"] and validate_temporal_topology(tri,edges,len(ref["rest"]),tri)==1080,"HOLDOUT_TOPOLOGY")
        counts=[Counter() for _ in factors]
        base_counts=Counter()
        previous=[None]*len(factors)
        speeds=[0.]*len(factors)
        strains=[0.]*len(factors)
        for row in variant["poses"]:
            t=row["sample"]
            p=props[max(0,t-variant["delay"])]
            max_delay=max(max_delay,diff(p["world_vertices_m"],row["prop_vertices"]))
            need(p["triangles"]==row["prop_triangles"],"HOLDOUT_PROP_TOPOLOGY")
            hull=reconstruct(row["prop_vertices"],row["prop_triangles"])
            bounds=[(min(v[k] for v in row["prop_vertices"]),max(v[k] for v in row["prop_vertices"])) for k in range(3)]
            b=row["baseline"]
            need(len(b)==len(ref["rest"]) and len(row["corrected"])==len(factors),"HOLDOUT_COVERAGE")
            if not variant["morph"]:
                max_ref=max(max_ref,diff(b,orig[(*factors[0],t)]["baseline"]))
            else:
                need(diff(b,orig[(*factors[0],t)]["baseline"])>.005,"HOLDOUT_NATIVE_EFFECT")
            base_counts.update(triangle_screen(b,tri,hull,bounds))
            for j,(m,i) in enumerate(factors):
                c=row["corrected"][j]
                if not variant["morph"]:
                    max_ref=max(max_ref,diff(c,orig[(m,i,t)]["corrected"]))
                counts[j].update(triangle_screen(c,tri,hull,bounds))
                disp=[[a-z for a,z in zip(x,y)] for x,y in zip(c,b)]
                if previous[j] is not None: speeds[j]=max(speeds[j],diff(disp,previous[j])*48.)
                previous[j]=disp
                ratios=[abs(math.dist(c[a],c[z])/n-1.) for a,z in edges if (n:=math.dist(b[a],b[z]))>1e-8]
                need(bool(ratios) and all(math.isfinite(x) for x in ratios),"HOLDOUT_STRAIN")
                strains[j]=max(strains[j],max(ratios))
        rows=[{"id":m+"/"+i,"triangle_samples":counts[j]["triangle_samples"],"affected_poses":counts[j]["frames"],
               "peak_correction_speed_m_s":speeds[j],"peak_relative_edge_change":strains[j]} for j,(m,i) in enumerate(factors)]
        outputs.append({"id":variant["id"],"baseline_triangle_samples":base_counts["triangle_samples"],"objectives":rows,"dominance":pareto(rows)})
    need(max_ref<3e-6 and max_delay<3e-6,"HOLDOUT_SOURCE_REPLAY")
    return {"schema":"scp.r03.native_holdout_observer.v0","witness_sha256":sha(root/"native_holdout.json"),"poses_per_variant":96,"variants":outputs,
            "source_geometry_replay_m":max_ref,"delayed_prop_replay_m":max_delay,"negative_controls":controls(),"physical_contact":"UNKNOWN","physical_or_activity_acceptance":False,"treatment_selected":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.artifact,a.fixture),sort_keys=True,allow_nan=False))
