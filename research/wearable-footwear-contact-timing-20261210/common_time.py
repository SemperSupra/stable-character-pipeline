#!/usr/bin/env python3
"""Intersect closed swept-box overlap times on the frozen footwear candidate set."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import time

from endpoint_identity import read_pose

CHECKPOINT = "ddd1e210404a8c865dc4256d525d3b85b5f09b63"
AXIS_CANDIDATES = "6e82fca3a78afb9b0bc0124dd6764da440f0fbae6f37de97b5c6c30f26acd814"
AXIS_BUDGETS = "99d99163e5570825c9c1d979786949946d8b8a0be08c5e2b3173772d827db6d7"
AXIS_CHECKPOINT = "94944802b2b0602d89b4142286b4cb91c27941be"
PREVIOUS_IDS = "8ad524de0d52badf3bb5157cc4cafac0532694c49acd7c6961f68d9b84cd8d7d"
GROUPS = {"skin_v-shoe_f": ("skin","v","shoe","f"),
          "shoe_v-skin_f": ("shoe","v","skin","f"),
          "ee": ("skin","e","shoe","e")}
SCALE = 2 ** 80
ZERO, ONE = F(0), F(1)
UNIT = ((ZERO, ONE),)


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def grid(value):
    fixed = F(value) * SCALE
    need(fixed.denominator == 1, "input lacks checked exact common dyadic representation")
    return fixed.numerator


def as_traces(start, stop):
    """For each axis store each vertex's affine values at t=0 and t=1."""
    return tuple(tuple((grid(p[i]), grid(q[i])) for p,q in zip(start,stop,strict=True))
                 for i in range(3))


def coalesce(parts):
    merged = []
    for lo,hi in sorted(parts):
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(hi,merged[-1][1]))
        else:
            merged.append((lo,hi))
    return tuple(merged)


def intersect(a,b):
    return coalesce((max(l1,l2),min(h1,h2)) for (l1,h1),(l2,h2) in
                    itertools.product(a,b) if max(l1,l2) <= min(h1,h2))


def inequality_times(a,b,margin):
    """Union of times when any a(t)+margin >= any b(t)."""
    exits, enters = [], []
    for (a0,a1),(b0,b1) in itertools.product(a,b):
        d0, d1 = a0-b0+margin, a1-b1+margin
        if d0 >= 0 and d1 >= 0:
            return UNIT
        if d0 >= 0:
            exits.append(F(d0,d0-d1))
        elif d1 >= 0:
            enters.append(F(-d0,d1-d0))
    return coalesce(([(ZERO,max(exits))] if exits else []) +
                    ([(min(enters),ONE)] if enters else []))


def analytical(a,b,margin):
    axes = tuple(intersect(inequality_times(x,y,m),inequality_times(y,x,m))
                 for x,y,m in zip(a,b,margin,strict=True))
    return intersect(intersect(axes[0],axes[1]),axes[2]), axes


def sampled_exact_partition(a,b,margin):
    """Independent root partition, tested with direct min/max at exact event times and interiors."""
    cuts = {ZERO, ONE}
    for x,y,m in zip(a,b,margin,strict=True):
        for (x0,x1),(y0,y1) in itertools.product(x,y):
            for threshold in {m,-m}:
                u,v = x0-y0+threshold,x1-y1+threshold
                if u*v < 0:
                    cuts.add(F(-u,v-u))
    cuts = sorted(cuts)

    def overlaps(t):
        n,d = t.numerator,t.denominator
        for x,y,m in zip(a,b,margin,strict=True):
            xp,yp = ([p*(d-n)+q*n for p,q in trace] for trace in (x,y))
            if max(xp)+m*d < min(yp) or max(yp)+m*d < min(xp):
                return False
        return True

    events = [overlaps(t) for t in cuts]
    parts = [(t,t) for t,keep in zip(cuts,events,strict=True) if keep]
    for i,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
        mid = F(lo.numerator+hi.numerator,lo.denominator+hi.denominator)
        if overlaps(mid):
            need(events[i] and events[i+1], "closed intervals must keep limiting events")
            parts.append((lo,hi))
    return coalesce(parts)


def show(windows):
    return ",".join(f"{lo}..{hi}" for lo,hi in windows) or "-"


def inputs(args):
    need(sha(args.axis_candidates) == AXIS_CANDIDATES, "wrong pinned axis candidate bytes")
    need(sha(args.original_broad_ids) == PREVIOUS_IDS, "wrong prior broad-phase membership")
    broad = set(args.original_broad_ids.read_text().splitlines())
    geometry, pose_digest = read_pose(args.geometry)
    summary_bytes = args.axis_summary.read_bytes()
    prior = json.loads(summary_bytes)
    budgets = json.dumps(prior["budgets"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    need(hashlib.sha256(budgets).hexdigest() == AXIS_BUDGETS, "axis budget values differ")
    need(prior["checkpoint"] == AXIS_CHECKPOINT and prior["inputs"]["geometry"] == pose_digest and
         prior["candidates_sha256"] == AXIS_CANDIDATES and
         (prior["counts"]["rows"],prior["counts"]["axis"],len(prior["groups"])) == (523264,14704,96) and
         prior["native_continuous_status"] == "UNKNOWN", "prior complete census custody")
    mappings = {}
    objects,samples = geometry["objects"],geometry["samples"]
    for side,tick,margin,group in itertools.product(("l","r"),range(8),range(2),GROUPS):
        cohort = f"{side}:{tick}-{tick+1}:{margin}:{group}"
        key = cohort.rsplit(":",1)[0]
        cell = prior["budgets"][key]
        base = F((0.,.002)[margin])
        first,second = map(lambda row: tuple(map(F,row)),cell["surface_xyz"])
        declared = tuple(map(F,cell["axis_xyz"]))
        need(declared == tuple(base+x+y for x,y in zip(first,second,strict=True)),
             f"axis margin changed in {key}")
        mappings[cohort] = tuple(map(grid,declared))
    traces = {}
    for name,obj in objects.items():
        selected = {"v": [(i,) for i in range(len(obj["ids"]))], "f": obj["faces"], "e": obj["edges"]}
        for tick,(a,b) in enumerate(zip(samples,samples[1:])):
            need(a["tick"] == tick and b["tick"] == tick+1 and
                 a["source_ids"][name] == b["source_ids"][name] == obj["ids"], "indexed identities changed")
            start,stop = (p["world"][name] for p in (a,b))
            for kind,primitives in selected.items():
                traces[name,tick,kind] = [as_traces([start[i] for i in idx],[stop[i] for i in idx])
                                         for idx in primitives]
    input_hashes = dict(geometry=pose_digest, axis_summary=hashlib.sha256(summary_bytes).hexdigest(),
                        axis_candidates=AXIS_CANDIDATES, original_broad_ids=PREVIOUS_IDS)
    return mappings,traces,broad,input_hashes


def run(args,margins,traces,broad):
    fields = ("baseline_possible","baseline_above_target","scalar_probe_possible","scalar_probe_above_target")
    counts,groups,seen = Counter(),defaultdict(Counter),set()
    examples = {}
    with args.axis_candidates.open(newline="") as stream, (args.out/"times.tsv").open("w") as out:
        print("id\tcommon_time\tX_times\tY_times\tZ_times\t"+"\t".join(fields),file=out)
        for row in csv.DictReader(stream,delimiter="\t"):
            ident = row["id"]
            need(ident in broad and ident not in seen and row["axis_box"] == row["scalar_box"] == "1",
                 f"candidate identity or swept flags {ident}")
            seen.add(ident)
            side,tick,margin,group,il,ir = ident.split(":")
            start = int(tick.split("-")[0])
            group_key = ident.rsplit(":",2)[0]
            pa,ka,pb,kb = GROUPS[group]
            a,b = (traces[f"{p}_{side}",start,k][int(idx)] for p,k,idx in ((pa,ka,il),(pb,kb,ir)))
            m = margins[group_key]
            windows,axes = analytical(a,b,m)
            need(windows == sampled_exact_partition(a,b,m),f"independent exact result differs for {ident}")
            flags = [row[f] for f in fields]
            need(set(flags) <= {"0","1"},f"invalid preserved flags for {ident}")
            hit = bool(windows)
            singleton = hit and all(lo == hi for lo,hi in windows)
            stats = dict(swept=1, common=hit, culled=not hit, all_axes_separately=all(axes),
                         culled_time_misaligned=not hit and all(axes),
                         culled_axis_never_overlaps=not all(axes), singleton_only=singleton,
                         multiple_windows=len(windows)>1)
            for field,value in zip(fields,flags,strict=True):
                stats[field] = value == "1"
                stats[f"{field}_culled"] = value == "1" and not hit
                if stats[f"{field}_culled"]:
                    examples.setdefault(f"{field}_culled",{"id":ident,"axes":list(map(show,axes))})
            if stats["culled_time_misaligned"]:
                examples.setdefault("each_axis_but_no_common_time",{"id":ident,"axes":list(map(show,axes))})
            if singleton:
                examples.setdefault("singleton",{"id":ident,"axes":list(map(show,axes)),"times":show(windows)})
            counts.update(stats)
            groups[group_key].update(stats)
            print(ident,show(windows),*map(show,axes),*flags,sep="\t",file=out)
    need(seen == broad and counts["swept"] == 14704 and
         (counts["baseline_possible"],counts["baseline_above_target"],
          counts["scalar_probe_possible"],counts["scalar_probe_above_target"]) == (3666,177,3666,177),
         "incomplete candidate or scalar status census")
    return counts,groups,examples


def controls():
    out = {}
    mid = F(1,2)
    for name,constant in (("skew-times",F(-3,2)),("point-boundary",F(-1))):
        for primitive,world in (("vf",[(0,0,0),(1,0,0),(0,1,0)]),
                                ("ee",[(0,1,0),(1,0,0)])):
            start,end = [(0,constant,0)],[(2,constant+2,0)]
            if primitive == "ee":
                start.append((0,constant,1))
                end.append((2,constant+2,1))
            a,b = as_traces(start,end),as_traces(world,world)
            result,axes = analytical(a,b,(0,0,0))
            expected = () if name == "skew-times" else ((mid,mid),)
            need(all(axes) and result == expected == sampled_exact_partition(a,b,(0,0,0)),
                 f"adversarial {name} {primitive}")
            out[f"{primitive}-{name}"] = {"axes":list(map(show,axes)),"common":show(result)}
    a = as_traces([(F(-1,4),0,0),(F(3,4),0,0)],[(F(3,4),0,0),(F(-1,4),0,0)])
    b = as_traces([(0,0,0)],[(0,0,0)])
    w = analytical(a,b,(0,0,0))[0]
    need(w == ((ZERO,F(1,4)),(F(3,4),ONE)) == sampled_exact_partition(a,b,(0,0,0)),
         "two disconnected closed windows")
    out["disconnected"] = {"common":show(w)}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("public","geometry","axis-summary","axis-candidates","original-broad-ids","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir()
    start = time.perf_counter()
    commit = subprocess.check_output(["git","-C",str(args.public),"rev-parse",CHECKPOINT+"^{commit}"],
                                     text=True,timeout=15).strip()
    need(commit == CHECKPOINT,"source checkpoint")
    margins,traces,broad,input_hashes = inputs(args)
    staged = time.perf_counter()
    counts,groups,examples = run(args,margins,traces,broad)
    checked = time.perf_counter()
    witnesses = controls()
    finished = time.perf_counter()
    report = dict(checkpoint=commit,input_hashes=input_hashes,
                  source_sha256=sha(Path(__file__)), previous_full_rows=523264,
                  counts=counts, groups=groups, examples=examples, controls=witnesses,
                  times_sha256=sha(args.out/"times.tsv"), native_continuous_status="UNKNOWN",
                  stage_s=staged-start,audit_s=checked-staged,controls_s=finished-checked,end_to_end_s=finished-start)
    (args.out/"summary.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({key:report[key] for key in ("counts","examples","controls","end_to_end_s")},sort_keys=True))


if __name__ == "__main__":
    main()
