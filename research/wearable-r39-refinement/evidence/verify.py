"""Audit the archived native runs, knit measurements, sewn controls and motion."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import grid
from grid import require
import measure
from coupon import cyclic
from motion import bridge
from sewn import seam
from evidence import decision


def serialize(x):
    return (json.dumps(x,sort_keys=True,allow_nan=False)+"\n").encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def unpack(directory,item,work):
    path=directory/(item["name"]+".zip")
    require(digest(path.read_bytes())==item["zip_sha256"],"archive mismatch "+item["name"])
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and all(not Path(f).is_absolute() and
            ".." not in Path(f).parts for f in names) and z.testzip() is None,"archive members")
        z.extractall(work)


def worker(args):
    directory,item=args
    lane=item["name"].removeprefix("r39-")
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        unpack(directory,item,root)
        require((root/"source.txt").read_text().strip()==item["source"],"revision")
        raw=(root/"receipt.json").read_bytes()
        require(digest(raw)==item["receipt_sha256"],"receipt hash")
        actual=measure.replay(lane,root/"raw",[5,2,5])
        require(serialize(actual)==raw,"reconstruction "+lane)
        return actual


def auxiliary(directory,index):
    with tempfile.TemporaryDirectory() as work:
        unpack(directory,index["r39-knit"],Path(work))
        coupon=cyclic.replay(Path(work))
    motion=bridge.evaluate(*bridge.load_sources((directory/"produce.py.txt").read_bytes(),
                                             (directory/"match-full.zip").read_bytes()))
    bridge.check(motion)
    require(serialize(motion)==(HERE.parent/"motion"/"replay.json").read_bytes(),"motion trace")
    sewn=seam.report()
    require(digest(serialize(sewn))==index["r39-knit"]["sewn_sha256"],"seam drift")
    require(digest(serialize(coupon))==index["r39-knit"]["coupon_sha256"],"coupon drift")
    return dict(coupon=coupon,motion=motion,sewn=sewn)


def assemble(receipts):
    out={}
    for receipt in receipts:
        require(receipt["allowable_strain"] is None and receipt["blender"]==[5,2,5],"scope")
        for key,r in receipt["results"].items():
            require(key not in out and len(r["samples"])==72,"duplicate or incomplete")
            out[key]=r
    return out


def verify(directory,workers):
    index=json.loads((HERE/"index.json").read_bytes())
    require(set(index)=={"r39-"+l for l in grid.ALL_LANES}|{"r39-knit"},"archive roster")
    extras=auxiliary(directory,index)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        tasks=[(directory,index["r39-"+l]) for l in grid.ALL_LANES]
        rows=assemble(pool.map(worker,tasks))
    verdict=decision.decide(rows)
    require(serialize(verdict)==(HERE/"decision.json").read_bytes(),"decision drift")
    return rows,verdict,extras


def report(rows,verdict,extras,output):
    compact={k:{field:r[field] for field in ("hoop_pct","gap_mm","tracking_um","p95_pct",
             "span_pct","eligible","total_per_area","active_per_area")} for k,r in rows.items()}
    for k,r in rows.items():
        compact[k]["trace"]=[[round(s["hoop_pct"],4),round(s["gap_mm"],5)] for s in r["samples"]]
    payload=dict(cases=compact,decision=verdict,extras=extras)
    template=(HERE/"template.html").read_text(encoding="utf-8")
    require(template.count("__DATA__")==1,"payload")
    with output.open("x",encoding="utf-8") as f:
        f.write(template.replace("__DATA__",json.dumps(payload,separators=(",",":"),
            allow_nan=False,sort_keys=True).replace("<","\\u003c")))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    cli.add_argument("--workers",type=int,choices=range(1,9),default=4)
    cli.add_argument("--html",type=Path)
    args=cli.parse_args()
    rows,verdict,extras=verify(args.directory,args.workers)
    if args.html:
        report(rows,verdict,extras,args.html)
    print(json.dumps(dict(cases=verdict["cases"],frames=verdict["frames"],
                     decision_sha256=digest(serialize(verdict)),physical_fit=verdict["physical_fit"])))
