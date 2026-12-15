"""R40 measured coupon replay with an ideal conservative line in parallel."""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean
import sys

_R39 = str(Path(__file__).resolve().parents[2]/"wearable-r39-refinement")
sys.path.insert(0,_R39)
try:
    from coupon import cyclic
finally:
    sys.path.remove(_R39)

# Prescribed research fixtures, independent of the seam solver and coupon.
K = .02  # N/mm
OFFSETS = (-5.,0.,5.)  # mm relative to the low end of the observation grid


def line(grid, offset):
    """Tension-only line. No cap, damping or state-dependent stiffness."""
    if type(offset) not in (float,int) or offset not in OFFSETS:
        raise ValueError("use a prescribed line offset in mm")
    if len(grid)<2 or any(not math.isfinite(x) or x<=0 for x in grid) or any(
            x>=y for x,y in zip(grid,grid[1:])):
        raise ValueError("expected ordered positive lengths in mm")
    rest=grid[0]-offset
    if rest<=0:
        raise ValueError("nonpositive line rest length")
    return [K*max(0.,x-rest) for x in grid]


def forecast(past):
    """Exactly the available prefix. Loading and unloading share a length grid."""
    if not 1<=len(past)<=4:
        raise ValueError("require 1 to 4 completed cycles")
    n=len(past[0][0])
    if n<2 or any(len(c)!=2 or any(len(b)!=n or not all(map(math.isfinite,b))
                                   for b in c) for c in past):
        raise ValueError("invalid branch records")
    mean=[[fmean(t) for t in zip(*(c[j] for c in past),strict=True)] for j in (0,1)]
    pooled=[fmean(t) for t in zip(*mean,strict=True)]
    return dict(cumulative=mean, latest=past[-1], pooled=[pooled,pooled])


def combine(branches, contribution):
    return [[x+y for x,y in zip(b,contribution,strict=True)] for b in branches]


def mae(left,right):
    return fmean(abs(x-y) for a,b in zip(left,right,strict=True) for x,y in zip(a,b,strict=True))


def contrast(grid, measured, models, offset):
    # Independent control expression uses a piecewise applied displacement.
    def oracle(d):
        return 0. if d<=-offset else K*d+K*offset
    contribution=[oracle(x-grid[0]) for x in grid]
    target=combine(measured,contribution)
    base=cyclic.loss_mj(grid,measured)
    candidate=line(grid,offset)
    work=cyclic.loss_mj(grid,target)
    if abs(work-base)>1e-10 or max(abs(x-y) for x,y in
            zip(contribution,candidate,strict=True))>1e-12:
        raise ArithmeticError("superposition or work invariant")
    predicted={name:combine(model,candidate) for name,model in models.items()}
    for name,p in predicted.items():
        if abs(cyclic.loss_mj(grid,p)-cyclic.loss_mj(grid,models[name]))>1e-10:
            raise ArithmeticError("spurious line dissipation")
    # Same extension at both ends of a closed path. Cycle loss is unchanged,
    # even if the offset raises all forces and the forward stroke work.
    energy=lambda force:force**2/(2*K)
    return dict(offset_mm=offset,initial_force_n=candidate[0],end_force_n=candidate[-1],
                stored_at_start_mj=energy(candidate[0]),
                line_forward_work_mj=energy(candidate[-1])-energy(candidate[0]),
                target_loop_mj=work,model_mae_n={k:mae(v,target) for k,v in predicted.items()},
                ignore_offset_mae_n=mae(combine(models["latest"],line(grid,0.)),target),
                ignore_offset_exact_history_mae_n=mae(combine(measured,line(grid,0.)),target))


def evaluate(grid,cycles):
    if len(cycles)!=5 or any(len(c)!=2 or any(len(b)!=len(grid) or
            not all(map(math.isfinite,b)) for b in c) for c in cycles):
        raise ValueError("expected five paired measured cycles")
    rows=[]
    for i in range(1,5):
        models=forecast(cycles[:i])
        observed=cycles[i]
        rows.append(dict(target_cycle=i+1,
            mae_n={k:mae(v,observed) for k,v in models.items()},
            predicted_mj={k:cyclic.loss_mj(grid,v) for k,v in models.items()},
            observed_mj=cyclic.loss_mj(grid,observed)))
    return dict(forecasts=rows, fifth_cycle=[contrast(grid,observed,models,o) for o in OFFSETS])


def replay(root):
    original=cyclic.replay(root)
    out={}
    for name,ref in original["results"].items():
        filename=name+"_force_data.txt"
        data=(root/filename).read_bytes()
        if cyclic.acquire.check(filename,data)!=cyclic.PINS[filename]:
            raise ValueError("changed input")
        points=cyclic.parse(data)
        marks,grid=ref["turns"],ref["grid_mm"]
        cycles=[]
        for i in range(0,10,2):
            a,b,c=marks[i:i+3]
            cycles.append([cyclic.sample(path,grid) for path in (points[a:b+1],points[b:c+1])])
        out[name]=evaluate(grid,cycles)
        last=out[name]["forecasts"][-1]
        if (last["mae_n"]["cumulative"]!=ref["branch_mae_n"] or
                last["observed_mj"]!=ref["observed_interior_mj"]):
            raise ArithmeticError("R39 baseline drift")
    return dict(doi=original["doi"],sha256=original["sha256"],line_n_per_mm=K,
                scope="retrospective same-specimen branches with synthetic parallel line",
                specimens=out,seam_transfer=None,solver_mapping=None,physical_fit=None)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path,help="extracted r39-knit archive")
    print(json.dumps(replay(cli.parse_args().directory),sort_keys=True,allow_nan=False))
