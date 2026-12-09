"""Separate source-clock replay. Native samples, not a continuous-time collision certificate."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
from verify_continuous_gate import expected_weights
from verify_signed_straw import (
    EPS, need, xyz, reconstruct, measure, triangle_screen, validate_temporal_topology,
)

FACTORS = tuple(itertools.product(("hard","pre","in"),("linear","smooth")))
COARSE = tuple(range(0,96000,500))
FINE = tuple(range(0,95501,250))
MID = set(FINE)-set(COARSE)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def key(row):
    need(type(row["sample"]) is int,"CLOCK_TYPE")
    return row["mode"],row["interpolation"],row["sample"]

def ordered(rows, samples, factors=FACTORS):
    want=[(m,i,s) for m,i in factors for s in samples]
    need([key(r) for r in rows]==want,"CLOCK_ORDER_COVERAGE")
    return dict(zip(want,rows))

def same_geometry(coarse, fine):
    need(all(coarse[k]==fine[k] for k in ("baseline","corrected","edges","triangles")),"COINCIDENT_NATIVE_GEOMETRY_DRIFT")

OBJECTIVES=("triangle_samples","peak_correction_speed_m_s","peak_relative_edge_change")

def pareto(rows):
    # All objectives are minimized; equal vectors never dominate each other.
    need(len({r["id"] for r in rows})==len(rows),"OBJECTIVE_DUPLICATE")
    for r in rows:
        need(all(type(r[k]) in (int,float) and math.isfinite(r[k]) and r[k]>=0 for k in OBJECTIVES),"OBJECTIVE_VALUE")
    def dominates(a,b):
        return all(a[k]<=b[k] for k in OBJECTIVES) and any(a[k]<b[k] for k in OBJECTIVES)
    return [{"id":r["id"],"dominated_by":[a["id"] for a in rows if dominates(a,r)]} for r in rows]

def objective_controls():
    def row(id,a,b,c): return dict(id=id,triangle_samples=a,peak_correction_speed_m_s=b,peak_relative_edge_change=c)
    rows=[row("a",1,2,3),row("tie",1,2,3),row("dominated",2,3,4),row("tradeoff",0,4,3)]
    result={r["id"]:r["dominated_by"] for r in pareto(rows)}
    need(result=={"a":[],"tie":[],"dominated":["a","tie"],"tradeoff":[]},"PARETO_CONTROL")
    for bad in ([row("a",1,2,3),row("a",2,3,4)],[row("nan",1,float("nan"),3)],[row("negative",-1,2,3)]):
        try: pareto(bad)
        except ValueError: continue
        raise RuntimeError("INVALID_OBJECTIVE_ACCEPTED")
    return 4

# Frozen perturbations of the existing witness, NOT additional native poses.
# Cross axis scale with a prop-clock delay on the existing observed grid.
STRESS_VARIANTS=(
    ("width_depth_height",(1.10,.94,1.08),0),
    ("prop_delay",(1.,1.,1.),1000),
    ("combined",(1.10,.94,1.08),1000),
)

def stress_sample(sample,delay):
    need(type(sample) is int and sample in FINE and type(delay) is int and 0<=delay<=FINE[-1] and delay%250==0,"STRESS_CLOCK")
    return max(FINE[0],sample-delay)

def stress_transform(baseline,corrected,scale):
    need(len(scale)==3 and all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in scale),"STRESS_SCALE")
    need(len(baseline)==len(corrected)>0,"STRESS_POINTS")
    if tuple(scale)==(1.,1.,1.):
        return baseline,corrected
    center=[math.fsum(v[k] for v in baseline)/len(baseline) for k in range(3)]
    def transform(points):
        return [[center[k]+scale[k]*(v[k]-center[k]) for k in range(3)] for v in points]
    return transform(baseline),transform(corrected)

def stress_controls():
    base=[[1.,2.,3.],[3.,4.,5.]]
    corrected=[[1.5,2.,3.],[3.,4.,5.]]
    need(stress_transform(base,corrected,(1.,1.,1.))==(base,corrected),"STRESS_IDENTITY")
    b,c=stress_transform(base,corrected,(2.,1.,1.))
    need(b==[[0.,2.,3.],[4.,4.,5.]] and c[0]==[1.,2.,3.],"STRESS_COMMON_CENTER")
    need(stress_sample(0,1000)==0 and stress_sample(1250,1000)==250 and stress_sample(FINE[-1],1000)==94500,"STRESS_ENDPOINT")
    bad=[lambda:stress_sample(250,1),lambda:stress_sample(250,-250),lambda:stress_sample(95750,0),
         lambda:stress_transform(base,corrected,(0.,1.,1.)),lambda:stress_transform(base,corrected,(float("nan"),1.,1.))]
    for test in bad:
        try: test()
        except ValueError: continue
        raise RuntimeError("INVALID_STRESS_CONTROL_ACCEPTED")
    return len(bad)

def stress_screen(f,edges,triangles,hulls,bounds):
    variants=[]
    for name,scale,delay in STRESS_VARIANTS:
        rows=[]
        cache={}
        for m,i in FACTORS:
            total=Counter()
            original=Counter()
            peak_speed=0.
            peak_strain=0.
            previous=None
            for sample in FINE:
                row=f[(m,i,sample)]
                b,c=stress_transform(row["baseline"],row["corrected"],scale)
                prop_sample=stress_sample(sample,delay)
                hull=hulls[prop_sample]; box=bounds[prop_sample]
                if sample not in cache:
                    cache[sample]=triangle_screen(b,triangles,hull,box)
                original.update(cache[sample])
                total.update(triangle_screen(c,triangles,hull,box))
                displacement=[tuple(x-y for x,y in zip(a,z)) for a,z in zip(c,b)]
                if previous is not None:
                    peak_speed=max(peak_speed,max(math.dist(a,z) for a,z in zip(displacement,previous))*192.)
                previous=displacement
                strain=[abs(math.dist(c[a],c[z])/length-1.) for a,z in edges if (length:=math.dist(b[a],b[z]))>1e-8]
                need(bool(strain) and all(math.isfinite(x) for x in strain),"STRESS_EDGE")
                peak_strain=max(peak_strain,max(strain))
            rows.append({"id":m+"/"+i,"triangle_samples":total["triangle_samples"],"affected_poses":total["frames"],
                         "baseline_triangle_samples":original["triangle_samples"],"baseline_affected_poses":original["frames"],
                         "peak_correction_speed_m_s":peak_speed,"peak_relative_edge_change":peak_strain})
        variants.append({"id":name,"axis_scale":scale,"prop_delay_ticks":delay,"clamped_pose_count":sum(s<delay for s in FINE),
                         "objectives":rows,"dominance":pareto(rows)})
    need(len(variants)==3 and all(len(v["objectives"])==6 for v in variants),"STRESS_COVERAGE")
    return {"scope":"frozen numerical perturbations of exported native geometry only; no new native morphology, activity or physical contact",
            "source_clock_hz":48000,"pose_stride_ticks":250,"variants":variants,"negative_controls":stress_controls(),"treatment_selected":False}

def controls():
    f=(("hard","linear"),)
    rows=[dict(mode="hard",interpolation="linear",sample=s) for s in FINE]
    need(len(ordered(rows,FINE,f))==383 and len(MID)==191,"CLOCK_CONTROL")
    bad=[lambda:ordered(rows[:-1],FINE,f),lambda:ordered(rows[:1]+rows,FINE,f),
         lambda:ordered(rows+[dict(rows[-1],sample=95750)],FINE,f),
         lambda:ordered([dict(rows[0],sample=False)]+rows[1:],FINE,f),
         lambda:same_geometry(dict(baseline=[[0,0,0]],corrected=[[0,0,0]],edges=[],triangles=[]),
                              dict(baseline=[[1,0,0]],corrected=[[0,0,0]],edges=[],triangles=[]))]
    for test in bad:
        try: test()
        except ValueError: continue
        raise RuntimeError("INVALID_INTERLEAVED_CONTROL_ACCEPTED")
    objective_controls()
    stress_controls()
    return len(bad)

def verify(root):
    def read(name):
        raw=(root/name).read_bytes()
        return raw,json.loads(raw)
    cp_raw,cp=read("envelope_anchor_factorial.json")
    cw_raw,cw=read("factorial_vertex_witness.json")
    fp_raw,fp=read("envelope_anchor_interleaved.json")
    fw_raw,fw=read("interleaved_vertex_witness.json")
    sp_raw,sp=read("convex_straw_vertex_containment.json")
    sr_raw,sr=read("independent_signed_straw_readback.json")
    need(fp["schema"]=="scp.r03.envelope_anchor_interleaved.v0" and fw["schema"]=="scp.r03.interleaved_vertex_witness.v0","SCHEMA")
    need(fp["input_sha256"]==cp["input_sha256"] and fp["fixture_sha256"]==cp["fixture_sha256"],"SOURCE_BINDING")
    need(cw["packet_sha256"]==digest(cp_raw) and fw["packet_sha256"]==digest(fp_raw) and fw["coordinate_space"]==cw["coordinate_space"]=="world_m","VERTEX_BINDING")
    need(sp["packet_sha256"]==digest(cp_raw) and sp["vertex_witness_sha256"]==digest(cw_raw) and sr["signed_packet_sha256"]==digest(sp_raw),"SIGNED_REFERENCE_BINDING")
    need(type(fp["sample_stride"]) is int and fp["sample_stride"]==fw["sample_stride"]==250 and cp["sample_stride"]==cw["sample_stride"]==500,"STRIDE")
    for packet in (cp,cw,fp,fw,sp,sr):
        need(packet["physical_contact"]=="UNKNOWN" and packet["physical_or_activity_acceptance"] is False,"ACCEPTANCE")
    need(fp["treatment_selected"] is False,"TREATMENT_SELECTED")
    c=ordered(cw["records"],COARSE)
    q=ordered(cp["records"],COARSE)
    f=ordered(fw["records"],FINE)
    g=ordered(fp["records"],FINE)
    props=fw["prop_witness"]
    old_props={h["sample"]:h for h in sp["prop_witness"]}
    need(all(type(h["sample"]) is int for h in props) and tuple(h["sample"] for h in props)==FINE,"PROP_CLOCK")
    need(set(old_props)==set(COARSE),"COARSE_PROP_CLOCK")
    hulls={}
    bounds={}
    caps={}
    for h in props:
        s=h["sample"]
        v=h["world_vertices_m"]; z=h["local_z_m"]; faces=h["triangles"]
        need(faces==props[0]["triangles"] and len(v)==len(z) and all(type(x) in (int,float) and math.isfinite(x) for x in z),"PROP_TOPOLOGY")
        hulls[s]=reconstruct(v,faces)
        bounds[s]=[(min(p[d] for p in v),max(p[d] for p in v)) for d in range(3)]
        caps[s]=[]
        for extreme in (max(z),min(z)):
            ids=[j for j,t in enumerate(z) if abs(t-extreme)<=1e-6]
            caps[s].append([math.fsum(v[j][d] for j in ids)/len(ids) for d in range(3)])
        if s in old_props:
            need(h==old_props[s],"COINCIDENT_PROP_DRIFT")
    ref=f[("hard","linear",0)]
    edges=ref["edges"]; triangles=ref["triangles"]
    need(len(edges)==744 and len(triangles)==720 and validate_temporal_topology(triangles,edges,362,triangles)==1080,"TOPOLOGY")
    baseline={}
    out=[]
    max_speed_residual=0.
    max_strain_residual=0.
    objectives=[]
    for m,i in FACTORS:
        groups={kind:{plane:Counter() for plane in ("baseline","corrected")} for kind in ("coarse","midpoint")}
        hits={}
        last=None
        peak_speed=0.
        peak_strain=0.
        for s in FINE:
            k=(m,i,s); row=f[k]; report=g[k]
            need(row["edges"]==edges and row["triangles"]==triangles and len(row["baseline"])==len(row["corrected"])==362,"LIP_TOPOLOGY")
            need(all(len(a)==3 for a in row["baseline"]+row["corrected"]),"LIP_COORDINATES")
            need(len(report["weights"])==3 and all(math.isfinite(a) and abs(a-b)<=1e-12 for a,b in zip(report["weights"],expected_weights(m,s,i))),"WEIGHT_REPLAY")
            for cap,name in zip(caps[s],("mouth_cap_world_m","far_cap_world_m")):
                need(math.dist(cap,xyz(report[name]))<=EPS,"CAP_BINDING")
            if s in COARSE:
                same_geometry(c[k],row)
                need({a:b for a,b in q[k].items() if a!="correction_velocity_max_m_s"}=={a:b for a,b in report.items() if a!="correction_velocity_max_m_s"},"COINCIDENT_RECORD_DRIFT")
            disp=[tuple(a-b for a,b in zip(x,y)) for x,y in zip(row["corrected"],row["baseline"])]
            if last is None:
                need(report["correction_velocity_max_m_s"] is None,"INITIAL_SPEED")
            else:
                speed=max(math.dist(a,b) for a,b in zip(disp,last))*192.
                err=abs(speed-report["correction_velocity_max_m_s"])
                need(math.isfinite(err) and err<=1e-4,"SPEED_REPLAY")
                max_speed_residual=max(max_speed_residual,err)
                peak_speed=max(peak_speed,speed)
            last=disp
            # Reconstruct edge distortion directly from the native indexed arrays.
            strains=[]
            for a,b in edges:
                length=math.dist(row["baseline"][a],row["baseline"][b])
                if length>1e-8:
                    strains.append(abs(math.dist(row["corrected"][a],row["corrected"][b])/length-1.))
            need(bool(strains),"OBJECTIVE_EDGE_COVERAGE")
            strain=max(strains)
            err=abs(strain-report["max_edge_relative_change"])
            need(math.isfinite(err) and err<=1e-4,"OBJECTIVE_STRAIN_REPLAY")
            max_strain_residual=max(max_strain_residual,err)
            peak_strain=max(peak_strain,strain)
            if s not in baseline:
                baseline[s]=(row["baseline"],triangle_screen(row["baseline"],triangles,hulls[s],bounds[s]))
            original,base=baseline[s]
            need(original==row["baseline"],"BASELINE_DRIFT")
            corrected=triangle_screen(row["corrected"],triangles,hulls[s],bounds[s])
            kind="coarse" if s in COARSE else "midpoint"
            groups[kind]["baseline"].update(base)
            groups[kind]["corrected"].update(corrected)
            hits[s]=bool(corrected["frames"])
        prior=next(x for x in sr["triangle_screen"]["summary"] if (x["mode"],x["interpolation"])==(m,i))
        need(dict(groups["coarse"]["baseline"])==prior["baseline"] and dict(groups["coarse"]["corrected"])==prior["corrected"],"COARSE_TRIANGLE_REPLAY")
        new_only=[s for s in sorted(MID) if hits[s] and not hits[s-250] and not hits[s+250]]
        missed_mid=[s for s in sorted(MID) if not hits[s] and hits[s-250] and hits[s+250]]
        objectives.append({"id":m+"/"+i,"triangle_samples":sum(groups[k]["corrected"]["triangle_samples"] for k in ("coarse","midpoint")),
                           "coarse_triangle_samples":groups["coarse"]["corrected"]["triangle_samples"],
                           "midpoint_triangle_samples":groups["midpoint"]["corrected"]["triangle_samples"],
                           "peak_correction_speed_m_s":peak_speed,"peak_relative_edge_change":peak_strain})
        out.append({"mode":m,"interpolation":i,**groups,"midpoint_hits_between_clear_endpoints":new_only,
                    "midpoint_clear_between_hit_endpoints":missed_mid})
    return {"frozen_proxy_stress_screen":stress_screen(f,edges,triangles,hulls,bounds),"paired_objective_screen":{"scope":"one synthetic fixture, sampled clock only; no held-out morphology or treatment selection","objectives":objectives,"dominance":pareto(objectives),"strain_replay_max_residual":max_strain_residual,"negative_controls":objective_controls(),"treatment_selected":False},"schema":"scp.r03.independent_interleaved.v0","bindings":{"coarse_packet":digest(cp_raw),"coarse_vertices":digest(cw_raw),"coarse_observer":digest(sr_raw),"fine_packet":digest(fp_raw),"fine_vertices":digest(fw_raw)},
            "poses":len(FINE),"coincident_rows":len(c),"interleaved_rows":len(f),"midpoint_poses":len(MID),
            "max_speed_residual_m_s":max_speed_residual,"summary":out,"physical_contact":"UNKNOWN",
            "physical_or_activity_acceptance":False,"continuous_time_collision_freedom":"UNKNOWN"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact",type=Path)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    count=controls()
    if args.self_test:
        print(json.dumps({"negative_controls":count}))
        return
    need(args.artifact is not None,"ARTIFACT_REQUIRED")
    print(json.dumps({**verify(args.artifact),"negative_controls":count},allow_nan=False,sort_keys=True))

if __name__=="__main__":
    main()
