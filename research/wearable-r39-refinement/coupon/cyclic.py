"""Empirical force paths from two cyclic tests. Fresh cycle, same specimen."""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean

if __package__:
    from . import acquire, closure
else:
    import acquire
    import closure


def parse(data):
    lines = data.decode("utf-8-sig").splitlines()
    if not lines or lines[0].split() != ["time","[s]","extension","[mm]","force","[N]"]:
        raise ValueError("unexpected column meanings")
    points = []
    for line in lines[1:]:
        t,x,y = map(float, line.split())
        if (not all(map(math.isfinite,(t,x,y))) or x <= 0 or
                (points and (t < points[-1][0] or (t == points[-1][0] and x != points[-1][1])))):
            raise ValueError("nonfinite, clock or length error")
        points.append((t,x,y))
    return points


def turns(points):
    """Use only the displacement channel. Ignore reversals smaller than 1 mm."""
    sign, pivot, indices = -1, 0, []
    for i,(_,x,_) in enumerate(points):
        change = sign*(x-points[pivot][1])
        if change > 0:
            pivot = i
        elif change <= -1:
            indices.append(pivot)
            pivot, sign = i, -sign
    indices.append(pivot)
    if len(indices)!=11:
        raise ValueError(f"expected five cycles, found {len(indices)} extrema")
    return indices


def sample(path, grid):
    """First crossing in the original time order, without sorting by force."""
    out = []
    for x in grid:
        for (_,a,b), (_,c,d) in zip(path,path[1:]):
            if a!=c and min(a,c)<=x<=max(a,c):
                out.append(b+(x-a)*(d-b)/(c-a))
                break
        else:
            raise ValueError("outside measured stroke")
    return out


def fit(cycles):
    """Keep deployment independent of the later measurements."""
    if len(cycles)!=4:
        raise ValueError("require the first four cycles")
    return [[fmean(row) for row in zip(*(c[k] for c in cycles),strict=True)]
            for k in (0,1)]


def loss_mj(grid, cycle):
    differences = [a-b for a,b in zip(*cycle,strict=True)]
    return math.fsum((b-a)*(u+v)/2 for a,b,u,v in
                     zip(grid[:-1],grid[1:],differences[:-1],differences[1:],strict=True))


def score(data):
    points = parse(data)
    marks = turns(points)
    begin, end = points[marks[0]][1], points[marks[1]][1]
    grid = [begin+(end-begin)*k/20 for k in range(1,20)]
    def read(i):
        a,b,c = marks[2*i:2*i+3]
        return [sample(points[a:b+1],grid), sample(points[b:c+1],grid)]
    model = fit([read(i) for i in range(4)])
    pooled = [fmean(pair) for pair in zip(*model,strict=True)]
    observed = read(4)
    def mae(pred):
        return fmean(abs(x-y) for a,b in zip(pred,observed,strict=True)
                     for x,y in zip(a,b,strict=True))
    # The complete recorded path and the interior interpolation grid represent
    # different integration domains. A displacement in mm times N gives mJ.
    applied = [math.fsum((x1-x0)*(f0+f1)/2 for (_,x0,f0),(_,x1,f1) in
                        zip(points[a:b],points[a+1:b+1],strict=True))
               for a,b in zip(marks[:-2:2],marks[2::2],strict=True)]
    return dict(raw_samples=len(points), turns=marks,
                equal_time_pairs=sum(a[0]==b[0] for a,b in zip(points,points[1:])),
                turn_times_s=[points[i][0] for i in marks],
                complete_path_mj=applied, mean_first_four_mj=fmean(applied[:4]),
                lengths_mm=[points[i][1] for i in marks],
                grid_mm=grid, predicted_n=model, observed_cycle5_n=observed,
                branch_mae_n=mae(model), pooled_mae_n=mae([pooled,pooled]),
                predicted_interior_mj=loss_mj(grid,model),
                observed_interior_mj=loss_mj(grid,observed))


# Second-stage pins from the first retrieval of the three MD5-checked tables.
PINS = {
    "Read me.txt": "75e0b3e0916924c8ce578b347592ced53a8c39a8244232ff0841a51df90a92b9",
    "clamped_force_data.txt": "7cd7ac0b92a9f22b568c4bf90aa59386862c7cf4eac78e45aed96830592734bf",
    "sliding_force_data.txt": "8ff6d6980d5229558f0aea3df78b6c20b28e0828ff5677266960b42fa5f8d4d1",
}


def replay(root):
    results = {}
    for name,pin in PINS.items():
        data = (root/name).read_bytes()
        if acquire.check(name,data)!=pin:
            raise ValueError(f"{name} SHA-256 mismatch")
        if name.endswith("_force_data.txt"):
            results[name.split("_")[0]] = score(data)
    return dict(doi="10.5281/zenodo.17075127", sha256=PINS,
                split=dict(fit=[1,2,3,4],test=[5],branches=["loading","unloading"]),
                scope="cycle transfer on each specimen independently",
                results=results, independent_table_audit=closure.audit(),
                solver_mapping=None, allowable_strain=None, physical_fit=None)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path,help="directory with the three authentic Zenodo inputs")
    print(json.dumps(replay(cli.parse_args().directory),sort_keys=True,allow_nan=False))
