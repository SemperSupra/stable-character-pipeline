"""Rebuild three frozen experiments from the original provider archives, offline."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import design
import material
import observe
import pattern
from robust import fit
from attachment import require
from evidence import sensitivity, selection


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False)


def verify_one(item):
    archives, entry = item
    name = entry["name"]
    stage, shape = name.split("-")
    extended = stage in ("fit","match")
    path = archives/(name+".zip")
    require(digest(path.read_bytes())==entry["zip_sha256"], f"{name} archive mismatch")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            require(len(set(names))==len(names) and all(not Path(f).is_absolute()
                and ".." not in Path(f).parts for f in names) and z.testzip() is None, "zip")
            z.extractall(root)
        require((root/"source.txt").read_text().strip()==entry["source"], "revision")
        blob = (root/"receipt.json").read_bytes()
        require(digest(blob)==entry["receipt_sha256"], "stored receipt")
        require(json.loads((root/"material.json").read_bytes())==material.benchmark(), "material")
        panel = pattern.flatten(shape,"adaptive",pattern.choose(shape,"adaptive"))
        require(json.loads((root/"panel.json").read_bytes())==json.loads(encode(panel)), "panel")
        if extended:
            record = json.loads((root/"fit.json").read_bytes())
            require(record["cases"]==[fit.audit(s) for s in design.SHAPES]
                and record["any_station_best_gap_mm"]==fit.solve([8]*11)[1], "fit")
        fresh = observe.replay(shape,root/"raw",[5,2,5],stage=="fit",stage=="match")
        require((encode(fresh)+"\n").encode()==blob, f"{name} replay drift")
        extra = {} if extended else sensitivity.audit(root/"raw",shape)
        return name, fresh, extra


def verify(archives, workers):
    entries = json.loads((HERE/"index.json").read_bytes())
    expected = {p+"-"+s for p in ("r38","fit","match") for s in design.SHAPES}
    require({x["name"] for x in entries}==expected and len(entries)==9, "archive coverage")
    runs, extra = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name, result, audit in pool.map(verify_one,[(archives,x) for x in entries]):
            print(name, "verified", file=sys.stderr, flush=True)
            runs[name] = result
            extra.update(audit)
    require(digest(encode(extra).encode()) ==
        "72a6dbf9dc570209ad9431e703452ec208a2d96973a3257d6f7247d1c165655b", "sensitivity drift")
    for shape in design.SHAPES:
        for v in ("on","shift","challenge"):
            key = f"{shape}-minimax-{v}-corrected"
            a = runs["fit-"+shape]["results"]["fit-"+key]
            b = runs["match-"+shape]["results"]["match-"+key]
            require(a["samples"]==b["samples"], f"changed moving-rim trace {key}")
    return runs, extra


def review(runs, extra):
    """Retain failed controls and a measured frame series for every comparison."""
    rows = {}
    for run in runs.values():
        for key,r in run["results"].items():
            c = r["case"]
            samples = r["samples"]
            rotating = (max(f["rotating_rim_m"] for f in samples)
                        if "rim" in c else extra[key]["peak_corotating_pin_error_m"])
            rows[key] = dict(hoop=100*r["peak_absolute_strain"]["hoop"],
                axial=100*r["peak_absolute_strain"]["axial"], gap=1000*r["minimum_gap_m"],
                migration=1000*r["peak_migration_m"], tracking_um=rotating*1e6,
                tracking_pass=rotating<1e-5, negative=r["negative_frames"],
                history=[[round(100*max(map(abs,f["strain"]["hoop"])),5),
                          round(1000*f["gap_m"],6)] for f in samples])
    require(len(rows)==88,"solve census")
    return dict(rows=rows, selection=[selection.evaluate(rows,s) for s in design.SHAPES],
                fits=[fit.audit(s) for s in design.SHAPES],
                material=material.benchmark(), sensitivity=extra)


def write_review(path, summary):
    template = (HERE/"template.html").read_text(encoding="utf-8")
    require(template.count("__DATA__")==1,"payload")
    with path.open("x", encoding="utf-8") as f:
        f.write(template.replace("__DATA__",encode(summary).replace("<","\\u003c")))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archives",type=Path)
    cli.add_argument("--workers",type=int,choices=range(1,7),default=3)
    cli.add_argument("--html",type=Path)
    args = cli.parse_args()
    summary = review(*verify(args.archives,args.workers))
    from regressions import check
    outcome = check(summary)
    require(outcome==json.loads((HERE/"decision.json").read_bytes()),"decision drift")
    print(encode(outcome))
    if args.html:
        write_review(args.html,summary)
