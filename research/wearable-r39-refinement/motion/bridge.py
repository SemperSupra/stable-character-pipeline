"""Transport an authenticated R38 cuff along an authored articulated shank."""
import argparse
import cmath
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import zipfile

# Reviewed public original-authored procedural fixture and archived R38 source.
SOURCE = "76f926e021ca7906d41b79d54024fa4392e58ed2b6bf6001df94b8d345c324a1"
ARCHIVE = "25ec4971f5e872d88cbc3f893e0e3cddc7dde9301ce7de4a875b8fd0706e4f6d"
CASE = "match-full-minimax-shift-corrected"
ACTORS = ("CobaltOriginal","MarigoldOriginal")
LIMIT = 1e-5


def require(ok, label):
    if not ok:
        raise ValueError(label)


def load_sources(program, archive):
    require(hashlib.sha256(program).hexdigest()==SOURCE, "unexpected motion source")
    require(hashlib.sha256(archive).hexdigest()==ARCHIVE, "unexpected R38 archive")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        cloth = json.loads(z.read("raw/"+CASE+".json"))
    # Execute only the exact in-memory bytes checked above. No path re-open.
    mod = {"__name__":"pinned_fixture"}
    exec(compile(program,"produce.py","exec"),mod)
    return mod["produce"](), mod["character"], cloth


def clock(rows, first, fps):
    require(len(rows)==72, "frame census")
    for i, row in enumerate(rows):
        require(type(row["frame"]) is int and row["frame"]==i+first, "frame order")
        if first==0:
            require(row["time_seconds"]==round(i/fps,9), "motion time")


def transform(bone, facing):
    """Right-handed axes. Local +Z points from ankle to knee, in world XZ."""
    a,b,c = bone["tail"]
    x,y,z = bone["head"]
    length = math.hypot(x-a,z-c)
    require(facing in (-1,1) and y==b and length>0 and z>c, "planar shank")
    u,w = (x-a)/length, (z-c)/length
    def world(point):
        i,j,k = point
        return a+w*facing*i+u*k, b+facing*j, c-u*facing*i+w*k
    return world


def reference(point, bone, facing):
    # Independent angular construction in the Z + iX plane.
    a,b,c = bone["tail"]
    x,_,z = bone["head"]
    px,py,pz = point
    v = complex(pz,facing*px)*cmath.rect(1.,math.atan2(x-a,z-c))
    return a+v.imag, b+facing*py, c+v.real


def targets(row, radii):
    # The top cuff is registered to support ring 12. Preserve its initial
    # radial offset and use each evaluated material direction, not a silhouette.
    for i, radius in enumerate(radii):
        x,y,z = row["skin"][12*48+2*i]
        r = math.hypot(x,y)
        require(abs(r-.057)<1e-6 and abs(z-.27)<1e-6, "support anchor")
        yield (radius*x/r, radius*y/r, z)


def midpoint(a,b):
    return {k:[(x+y)*.5 for x,y in zip(a[k],b[k])] for k in ("head","tail")}


def evaluate(scene, character, cloth):
    require(scene["fps"]==12 and scene["actor_ids"]==list(ACTORS)
            and scene["source_class"]=="ORIGINAL_SELF_AUTHORED_SYNTHETIC"
            and scene["measured_human"]=="NOT_ADMITTED", "unsupported motion")
    require(cloth["case"]["id"]==CASE and cloth["fps"]==24 and cloth["units_m"]==1
            and cloth["pins"]==list(range(240,264)), "unexpected sleeve")
    clock(scene["frames"],0,12)
    clock(cloth["frames"],1,24)
    radii = [math.hypot(*p[:2]) for p in cloth["frames"][0]["xyz"][240:]]
    require(len(radii)==24 and max(abs(r-.061/math.cos(math.pi/24)) for r in radii)<1e-6,
            "rest cuff geometry")
    records = []
    for actor, facing in zip(ACTORS,(1,-1)):
        for side in ("left","right"):
            key = side+"_shin"
            source = [r["actors"][actor]["bones"][key] for r in scene["frames"]]
            errors = {name:[] for name in ("clock","index","linear","other_side","detached")}
            knee_index, knee_linear = [], []
            for i, row in enumerate(cloth["frames"]):
                # R38 frame 1 is t=0. Sample the source function at that time.
                bones = character(actor,i/24)["bones"]
                exact = bones[key]
                require(abs(math.dist(exact["head"],exact["tail"])-.48)<2e-8, "shank length")
                if i%2==0:
                    require(exact==source[i//2], "motion mismatch at common time")
                lerp = source[i//2] if i%2==0 else midpoint(source[i//2],source[i//2+1])
                knee_index.append(math.dist(exact["head"],source[i]["head"]))
                knee_linear.append(math.dist(exact["head"],lerp["head"]))
                world = transform(exact,facing)
                expected = [reference(t,exact,facing) for t in targets(row,radii)]
                pins = row["xyz"][240:]
                require(len(pins)==24 and all(len(p)==3 and all(map(math.isfinite,p)) for p in pins),
                        "invalid pin set")
                trials = dict(clock=world, index=transform(source[i],facing),
                              linear=transform(lerp,facing), detached=world,
                              other_side=transform(bones[("right" if side=="left" else "left")+"_shin"],facing))
                for name, mapping in trials.items():
                    observed = [mapping(p) for p in pins]
                    if name=="detached" and i==40:
                        x,y,z = observed[0]
                        observed[0]=(x,y,z+.012)
                    errors[name].append(max(map(math.dist,expected,observed)))
            def peak(series):
                return {"m":max(series),"frame":series.index(max(series))+1}
            records.append(dict(actor=actor,side=side,knee_index=peak(knee_index),
                                knee_linear=peak(knee_linear),
                                cuff={k:peak(v) for k,v in errors.items()},
                                misses={k:sum(e>=LIMIT for e in v) for k,v in errors.items()}))
    return dict(case=CASE, source_sha256=SOURCE, archive_sha256=ARCHIVE,
                scope="rigid kinematic transport of one synthetic cuff, no new dynamics",
                human_admission=False, target_fps=24, source_fps=12, frames_per_track=72,
                threshold_m=LIMIT,tracks=records)


def check(result):
    require([(r["actor"],r["side"]) for r in result["tracks"]]==[
        (a,s) for a in ACTORS for s in ("left","right")], "track census")
    for track in result["tracks"]:
        misses = track["misses"]
        require(misses["clock"]==0 and misses["index"]==71 and misses["linear"]==36
                and misses["other_side"]==72 and misses["detached"]==1
                and track["cuff"]["detached"]["frame"]==41, "motion contrast")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("producer",help="pinned produce.py file or - for stdin")
    cli.add_argument("archive",type=Path,help="original match-full.zip")
    args = cli.parse_args()
    source = sys.stdin.buffer.read() if args.producer=="-" else Path(args.producer).read_bytes()
    result = evaluate(*load_sources(source,args.archive.read_bytes()))
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    check(result)
