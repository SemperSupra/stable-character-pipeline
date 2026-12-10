#!/usr/bin/env python3
"""Replay complete pinned R11 suites in persistent and fresh Blender processes."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench_threads as prior

HEAD="340e2f7bebd5a7d8b1a840a84bcec53ff3e25775"
DRIVER_BLOB="20c2d1c8b3821f9413114970f8888218b186bf09"
REFERENCES={16:"r1-n16-t2",24:"r1-n24-t2"}
REFERENCE_HASHES={
    16:("7ed59b0d26fff514fc4973c8278cfe852378fd2bed303a5caaa77c690c1a7b56",
        "023cbad294578ddfc3c9d6606e0065e962a99fb5b10642523704c3315b5f852e"),
    24:("43646031cf667c9e614be60da66a69c9db191e3167bcce8a0573d827912681f3",
        "70404e27f47b5c29c57be2ca4d4be7355c080d46089ad6aa75efa23a40c701f8"),
}
JOBS=(("cold16_a",(16,)),("persistent_16first",(16,24,16)),("cold24_a",(24,)),
      ("cold24_b",(24,)),("persistent_24first",(24,16,24)),("cold16_b",(16,)))
POISON="R11ReuseDirtySentinel"
FAIL_FRAME=18


class InjectedAbort(RuntimeError):
    """Intentional interruption of a disposable chronological cache."""


def healthy(bpy):
    prior.need(not bpy.data.objects and bpy.context.scene.frame_current==1 and
               POISON not in bpy.context.scene, "explicit blank scene preflight")


def reset(bpy):
    prior.need(bpy.ops.wm.read_factory_settings(use_empty=True)=={"FINISHED"},"explicit factory reset")
    healthy(bpy)


def fail_and_reset(bpy,n):
    """Use one real R11 treatment and abort before evaluating its 18th frame."""
    original=importlib.util.spec_from_file_location("r11_fault_fixture",prior.ANCHOR)
    source=importlib.util.module_from_spec(original)
    original.loader.exec_module(source)
    solver,_=source.load_parent()
    sampled=solver.sampled
    counts={"ordinary":0,"persistent":0}
    track=[]
    handlers=bpy.app.handlers.frame_change_post

    def ordinary(scene,*unused):
        counts["ordinary"]+=1

    @bpy.app.handlers.persistent
    def persistent(scene,*unused):
        counts["persistent"]+=1
        scene[POISON]=True

    def intercept(obj):
        scene=bpy.context.scene
        frame=scene.frame_current
        if frame==10 and obj.name=="OriginalClothSleeve":
            mesh=bpy.data.meshes.new(POISON)
            scene.collection.objects.link(bpy.data.objects.new(POISON,mesh))
            scene.render.fps=31
            handlers.extend((ordinary,persistent))
        if frame==FAIL_FRAME:
            raise InjectedAbort("fixture aborted before frame 18 observation")
        out=sampled(obj)
        track.append((frame,obj.name))
        return out

    try:
        solver.sampled=intercept
        try:
            source.test_case(solver,n,False,True)
        except InjectedAbort as err:
            prior.need(str(err)=="fixture aborted before frame 18 observation","exact failed-case sentinel")
        else:
            raise RuntimeError("intentional failure did not fire")
        scene=bpy.context.scene
        expected=[(frame,side) for frame in range(1,FAIL_FRAME)
                  for side in ("OriginalClothSleeve","OriginalAnimatedBodyCylinder")]
        prior.need(track==expected and scene.frame_current==FAIL_FRAME and
                   scene.get(POISON) and bpy.data.objects.get(POISON) and scene.render.fps==31,
                   "dirty failure fixture and chronological partial coverage")
        prior.need(counts=={"ordinary":8,"persistent":8},"callbacks witnessed on frames 11 through 18")
        interrupted=dict(frame=scene.frame_current,complete_observed_frames=len(track)//2,
                         dirty_render_fps=scene.render.fps,dirty_objects=sorted(bpy.data.objects.keys()),
                         callback_invocations=dict(counts))
        reset(bpy)
        handlers=bpy.app.handlers.frame_change_post
        remains=dict(ordinary=ordinary in handlers,persistent=persistent in handlers)
        prior.need(remains=={"ordinary":False,"persistent":True},"ordinary/persistent reset contrast")
        bpy.context.scene.frame_set(2)
        prior.need(bpy.context.scene.get(POISON) and counts["persistent"]==9 and counts["ordinary"]==8,
                   "persistent callback contaminates reset scene before explicit cleanup")
        try:
            healthy(bpy)
        except RuntimeError as err:
            prior.need(str(err)=="explicit blank scene preflight","expected reject")
        else:
            raise RuntimeError("unclean process admitted")
        report=dict(status="INJECTED_ABORT",partial_output_accepted=False,
                    interrupted=interrupted,callbacks_after_factory_reset=remains,
                    persistent_callback_recontaminated_scene=True,dirty_preflight_rejected=True)
    finally:
        solver.sampled=sampled
        handlers=bpy.app.handlers.frame_change_post
        for callback in (ordinary,persistent):
            if callback in handlers:
                handlers.remove(callback)
        reset(bpy)
        prior.need(all(cb not in bpy.app.handlers.frame_change_post for cb in (ordinary,persistent)),
                   "explicit callback cleanup")
    return dict(report,explicit_cleanup_blank=True)


def inside(cpus, sequence, out):
    import bpy
    prior.need(bpy.app.build_hash.decode()=="5f2fd03c4701","frozen Blender build")
    result=[]
    for slot,n in enumerate(sequence,1):
        work=out/f"slot{slot}-n{n}"
        work.mkdir()
        fault=None
        if slot==3:
            start=time.perf_counter_ns()
            fault=fail_and_reset(bpy,n)
            fault["wall_s"]=(time.perf_counter_ns()-start)/1e9
            prior.write_json(out/"failed_case.json",fault)
        start=time.perf_counter_ns()
        start_cpu=time.process_time_ns()
        reset(bpy)
        prior.capture(n,cpus,work)
        result.append(dict(slot=slot,n=n,folder=work.name,
            reset_and_capture_wall_s=(time.perf_counter_ns()-start)/1e9,
            reset_and_capture_cpu_s=(time.process_time_ns()-start_cpu)/1e9,
            warm_after_injected_fault=fault is not None,process_id=os.getpid()))
    prior.write_json(out/"process.json",dict(captures=result,process_id=os.getpid()))


def validate_reference(reference):
    data=json.loads((reference/"benchmark.json").read_bytes())
    prior.need((data["cloth_source"],data["r11_blob"],data["r3_blob"],data["blender_sha256"])==
               (prior.CLOTH_COMMIT,prior.ANCHOR_BLOB,prior.PARENT_BLOB,prior.BLENDER_SHA),
               "reference native source and runtime identity")
    for n,name in REFERENCES.items():
        path=reference/name
        prior.need((prior.sha(path/"coords.f32"),prior.sha(path/"r11.log"))==REFERENCE_HASHES[n],
                   f"frozen raw reference n{n}")


def combine(out,reference,records):
    timing_groups={}
    for job in records:
        process=json.loads((out/job["label"]/"process.json").read_bytes())
        captures=process["captures"]
        prior.need([c["n"] for c in captures]==list(job["order"]) and
                   all(process["process_id"]==c["process_id"] for c in captures),"persistent PID and order")
        job["process_id"]=process["process_id"]
        job["captures"]=captures
        for capture in captures:
            n,slot=capture["n"],capture["slot"]
            checked=out/job["label"]/capture["folder"]
            expected=reference/REFERENCES[n]
            for filename in ("coords.f32","r11.log"):
                prior.need((checked/filename).read_bytes()==(expected/filename).read_bytes(),
                           f"fresh reference equality: {job['label']}/{capture['folder']}/{filename}")
            capture["independent_metrics"]=prior.verify(checked,n)
            receipt=json.loads((checked/"capture.json").read_bytes())
            capture["geometry_sha256"]=receipt["geometry_sha256"]
            capture["r11_receipt_sha256"]=receipt["receipt_sha256"]
            if len(captures)==1:
                group="fresh_child"
                capture["outer_wall_s"]=job["wall_user_sys_s"]["real"]
            else:
                group=("persistent_first","persistent_warm","persistent_recovered")[slot-1]
            timing_groups.setdefault(f"n{n}/{group}",[]).append(capture["reset_and_capture_wall_s"])
        if len(captures)==3:
            job["fault"]=json.loads((out/job["label"]/"failed_case.json").read_bytes())
    prior.need(len({r["process_id"] for r in records})==len(JOBS),"distinct child processes")
    return dict(checkpoint=HEAD,driver_blob=DRIVER_BLOB,reference_benchmark_sha256=prior.sha(reference/"benchmark.json"),
                frozen_numeric_reference_sha256=REFERENCE_HASHES,
                records=records,wall_inside_seconds=timing_groups,
                fresh_children_outer_real_seconds={f"n{n}":[j["wall_user_sys_s"]["real"] for j in records
                    if j["order"]==(n,)] for n in REFERENCES},
                exact_parity=True)


def main():
    prior.need(prior.blob(prior.PATH/"bench_threads.py")==DRIVER_BLOB,"released allocator source")
    prior.validate_sources()
    if "--" in sys.argv:
        mask,sequence,out=sys.argv[sys.argv.index("--")+1:]
        inside(list(map(int,mask.split(","))),tuple(map(int,sequence.split(","))),Path(out))
        return
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender",type=Path,required=True)
    parser.add_argument("--prior",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--cpus",required=True)
    args=parser.parse_args()
    prior.need(prior.sha(args.blender)==prior.BLENDER_SHA,"exact Blender executable")
    cpus=list(map(int,args.cpus.split(",")))
    prior.need(len(set(cpus))==2 and set(cpus)<=os.sched_getaffinity(0),"two permitted CPUs")
    siblings={(Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
               .read_text().strip()) for cpu in cpus}
    prior.need(len(siblings)==2,"distinct reported cores")
    args.out=args.out.resolve()
    validate_reference(args.prior)
    args.out.mkdir()
    records=[]
    for label,order in JOBS:
        work=args.out/label
        work.mkdir()
        cmd=["taskset","-c",args.cpus,"/usr/bin/time","-o",str(work/"time.txt"),"-p",
             str(args.blender.resolve()),"--background","--disable-autoexec","--threads","2",
             "--python-exit-code","12","--python",str(Path(__file__).resolve()),
             "--",args.cpus,",".join(map(str,order)),str(work)]
        start=time.monotonic_ns()
        with (work/"console.log").open("w") as log:
            done=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=False)
        prior.need(done.returncode==0,f"first subprocess failure: {work}/console.log exit={done.returncode}")
        times={k:float(v) for k,v in (line.split() for line in (work/"time.txt").read_text().splitlines())}
        records.append(dict(label=label,order=order,wall_user_sys_s=times,
                            monotonic_start_ns=start,monotonic_end_ns=time.monotonic_ns()))
        print(f"{label}: real={times['real']:.2f} user={times['user']:.2f} sys={times['sys']:.2f}",flush=True)
    result=combine(args.out,args.prior,records)
    prior.write_json(args.out/"benchmark.json",result)
    print(json.dumps({k:statistics.median(v) for k,v in result["wall_inside_seconds"].items()},
                     sort_keys=True,indent=2))


if __name__=="__main__":
    main()
