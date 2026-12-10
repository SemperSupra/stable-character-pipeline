#!/usr/bin/env python3
"""CPU allocation probe for the exact public R11/R3 native cloth simulations."""
import argparse
from array import array
from collections import defaultdict
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import itertools
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

PATH = Path(__file__).resolve().parent
HEAD = "589f218b02237dc6e77e10f78e87e2d035007876"
CLOTH_COMMIT = "d95ab9ad90094db7926d3e321fda2298aee5b7eb"
ANCHOR = PATH/"research/garment-r11-native-body-anchor-20261210/native_body_anchor.py"
PARENT = PATH/"research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py"
ANCHOR_BLOB = "270492a3e65e09878630c0e019624e3874294b16"
PARENT_BLOB = "fdd960723710a76a6e7451e7a2a6d5c788ce6d3d"
BLENDER_SHA = "aad8ce949a2e411cbf84eb993a68e2191b39a28a0f63c6dc9e1ca4f4a3a9fbd7"
CASES = [(False,True),(True,True),(True,False)]
ORDER = [(16,1),(24,4),(16,2),(24,2),(16,4),(24,1)]


def need(ok,message):
    if not ok:
        raise RuntimeError(message)


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()


def validate_sources():
    need(blob(ANCHOR)==ANCHOR_BLOB and blob(PARENT)==PARENT_BLOB,"exact frozen R11/R3 source")


def capture(n, cpus, out):
    import bpy
    validate_sources()
    need(bpy.app.build_hash.decode()=="5f2fd03c4701" and tuple(bpy.app.version)==(5,2,5),
         "exact native Blender build")
    need(list(sorted(os.sched_getaffinity(0)))==sorted(cpus),"bounded process affinity")
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location("pinned_r11_driver",ANCHOR)
    source=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    raw=bytearray()
    observations=[]
    case_args=[]
    capture_ns=0
    original_load=source.load_parent
    original_case=source.test_case

    def instrumented_load():
        r3,digest=original_load()
        old=r3.sampled

        def sampled(obj):
            nonlocal capture_ns
            coords=old(obj)
            start=time.perf_counter_ns()
            side={"OriginalClothSleeve":"cloth","OriginalAnimatedBodyCylinder":"body"}[obj.name]
            count=(4 if side=="cloth" else 2)*n
            need(len(coords)==count,"evaluated vertex census")
            coordinates=array("f",itertools.chain.from_iterable(coords))
            need(coordinates.itemsize==4,"binary32 coordinate format")
            if sys.byteorder!="little":
                coordinates.byteswap()
            raw.extend(coordinates.tobytes())
            observations.append((bpy.context.scene.frame_current,side,count))
            capture_ns+=time.perf_counter_ns()-start
            return coords

        r3.sampled=sampled
        return r3,digest

    def instrumented_case(r3,native_resolution,hidden,collision):
        case_args.append((hidden,collision))
        result=original_case(r3,native_resolution,hidden,collision)
        scene=bpy.context.scene
        cloth=scene.objects["OriginalClothSleeve"].modifiers["ClothSolver"]
        need((scene.frame_start,scene.frame_end,scene.render.fps,scene.render.fps_base,
              cloth.point_cache.frame_start,cloth.point_cache.frame_end,
              cloth.settings.quality,cloth.collision_settings.use_collision)
             ==(1,72,24,1.,1,72,7,collision),"native solver settings readback")
        return result

    source.load_parent=instrumented_load
    source.test_case=instrumented_case
    stdout=io.StringIO()
    original_args=sys.argv
    try:
        sys.argv=[str(ANCHOR),"--",str(n)]
        with redirect_stdout(stdout):
            source.main()
    finally:
        sys.argv=original_args
    records=[(frame,side,int(n*factor)) for frame in range(1,73)
             for side,factor in (("cloth",4),("body",2))]
    need(case_args==CASES and observations==records*len(CASES),"complete chronological cases")
    text=stdout.getvalue().splitlines()
    need(len(text)==3 and text[0]=="R11_NATIVE_ANATOMY_GARMENT_RECEIPT_BEGIN"
         and text[2]=="R11_NATIVE_ANATOMY_GARMENT_RECEIPT_END","original R11 receipt")
    (out/"coords.f32").write_bytes(raw)
    (out/"r11.log").write_text(stdout.getvalue(),encoding="utf-8")
    write_json(out/"capture.json",dict(geometry_sha256=sha(out/"coords.f32"),
        receipt_sha256=sha(out/"r11.log"),scalar_coordinates=len(raw)//4,
        chronological_frames=72*len(CASES),affinity=cpus,packing_cpu_measurement_wall_s=capture_ns/1e9))


def verify(run,n):
    coords=array("f")
    coords.frombytes((run/"coords.f32").read_bytes())
    if sys.byteorder!="little":
        coords.byteswap()
    need(len(coords)==3*72*6*n*3,"raw coordinate census")
    log=json.loads((run/"r11.log").read_text(encoding="utf-8").splitlines()[1])
    need(log["mesh_resolution"]==n and len(log["cases"])==3,"original R11 scalar census")
    result=[]
    cursor=0
    for case,(hide,contact) in zip(log["cases"],CASES):
        need((case["hidden"],case["collision"],case["pose_frames"])==(hide,contact,72),"case census")
        free36=None
        maximum_edge_strain=0.
        rest=[(.14*math.cos(2*math.pi*i/n),.14*math.sin(2*math.pi*i/n),z)
              for z in (-.30,-.10,.10,.30) for i in range(n)]
        for i in range(3*n,4*n):
            x,y,z=rest[i]
            rest[i]=x*(.175/.14),y*(.175/.14),z
        edges={tuple(sorted((j*n+i,j*n+(i+1)%n))) for j in range(4) for i in range(n)}
        edges.update((i,i+n) for i in range(3*n))
        for frame in range(1,73):
            ordered=list(zip(coords[cursor:cursor+18*n:3],coords[cursor+1:cursor+18*n:3],
                             coords[cursor+2:cursor+18*n:3]))
            cursor+=18*n
            cloth,body=ordered[:4*n],ordered[4*n:]
            radius=sum(math.hypot(v[0],v[1]) for v in body)/len(body)
            maximum_edge_strain=max(maximum_edge_strain,max(
                abs(math.dist(cloth[a],cloth[b])/math.dist(rest[a],rest[b])-1) for a,b in edges))
            if frame==36:
                free36=min(math.hypot(v[0],v[1])-radius for v in cloth[:3*n])
        need(free36==case["physical_cloth_free_clearance_frame36_m"] and
             maximum_edge_strain==case["physical_cloth_peak_abs_structural_strain"],
             "independent raw geometry scalar recomputation")
        result.append(dict(free_clearance_frame36_m=free36,max_edge_strain=maximum_edge_strain,
                           max_pin_drift_m=case["physical_cloth_pin_drift_m"],
                           max_anchor_error_m=case["anchor_max_error_m"]))
    need(cursor==len(coords),"all raw frames consumed")
    return result


def benchmark(args):
    validate_sources()
    need(sha(args.blender)==BLENDER_SHA,"exact Blender executable")
    cpus=list(map(int,args.cpus.split(",")))
    need(len(set(cpus))==4 and set(cpus)<=os.sched_getaffinity(0),"four permitted CPU IDs")
    siblings=[(Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
               .read_text().strip()) for cpu in cpus]
    need(len(set(siblings))==4,"distinct reported physical-core affinities")
    args.out.mkdir()
    runs=[]
    for block,order in enumerate((ORDER,ORDER[::-1]),1):
        for n,t in order:
            work=args.out/f"r{block}-n{n}-t{t}"
            work.mkdir()
            mask=",".join(map(str,cpus[:t]))
            cmd=["taskset","-c",mask,"/usr/bin/time","-o",str(work/"time.txt"),"-p",
                 str(args.blender),"--background","--disable-autoexec","--threads",str(t),
                 "--python-exit-code","12","--python",str(Path(__file__).resolve()),
                 "--",str(n),mask,str(work)]
            start=time.monotonic_ns()
            with (work/"console.log").open("w") as log:
                done=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=False)
            need(done.returncode==0,f"first native failure: {work}/console.log exit={done.returncode}")
            timing={k:float(v) for k,v in (line.split() for line in (work/"time.txt").read_text().splitlines())}
            capture_receipt=json.loads((work/"capture.json").read_bytes())
            runs.append(dict(block=block,n=n,threads=t,folder=work.name,timing_s=timing,
                             monotonic_start_ns=start,monotonic_end_ns=time.monotonic_ns(),**capture_receipt))
            print(f"{work.name} real={timing['real']:.2f} user={timing['user']:.2f} sys={timing['sys']:.2f}",flush=True)

    groups=defaultdict(list)
    for run in runs:
        groups[run["n"],run["threads"]].append(run)
    parity={}
    for n in (16,24):
        cohort=[run for run in runs if run["n"]==n]
        paths=[args.out/run["folder"] for run in cohort]
        geometry=[(p/"coords.f32").read_bytes() for p in paths]
        receipts=[(p/"r11.log").read_bytes() for p in paths]
        numeric=[verify(p,n) for p in paths]
        identical=all(x==geometry[0] for x in geometry) and all(x==receipts[0] for x in receipts)
        need(identical and all(x==numeric[0] for x in numeric),"cross-thread exact parity")
        parity[n]=dict(all_geometry_and_receipts_byte_identical=identical,geometry_sha256=cohort[0]["geometry_sha256"],
                       receipt_sha256=cohort[0]["receipt_sha256"],independent_metrics=numeric[0])
    summary={f"n{n}/t{t}":{name:statistics.median(r["timing_s"][name] for r in grp)
                            for name in ("real","user","sys")} for (n,t),grp in groups.items()}
    write_json(args.out/"benchmark.json",dict(checkpoint=HEAD,cloth_source=CLOTH_COMMIT,
        r11_blob=ANCHOR_BLOB,r3_blob=PARENT_BLOB,blender_sha256=BLENDER_SHA,cpus=cpus,
        core_sibling_groups=siblings,source_staged_run_reference=48508102634, runs=runs,
        summary_median_s=summary,parity=parity))
    print(json.dumps(summary,indent=2,sort_keys=True))


if __name__=="__main__":
    if "--" in sys.argv:
        n,mask,out=sys.argv[sys.argv.index("--")+1:]
        capture(int(n),list(map(int,mask.split(","))),Path(out))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--blender",type=Path,required=True)
        parser.add_argument("--out",type=Path,required=True)
        parser.add_argument("--cpus",required=True)
        args=parser.parse_args()
        args.blender=args.blender.resolve(strict=True)
        args.out=args.out.resolve()
        benchmark(args)
