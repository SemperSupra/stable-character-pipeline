"""Rebuild the R40 decision from original archives. No network or Blender required."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import factors
from factors import require
import audit
from diagnostic import batch, crosscheck
from contact import membrane
from history import preload
from evidence import decision


def canonical(obj):
    return (json.dumps(obj,sort_keys=True,allow_nan=False)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes(),object_pairs_hook=audit.unique)


def unpack(path,pin,dest,expected):
    require(digest(path.read_bytes())==pin,"archive mismatch "+path.name)
    with ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and set(names)==expected,"archive census")
        require(all(not Path(s).is_absolute() and ".." not in Path(s).parts and
                    "\\" not in s for s in names),"archive path")
        require(sum(m.file_size for m in z.infolist())<=50_000_000 and z.testzip() is None,
                "archive integrity")
        z.extractall(dest)


def previous(root,index,k):
    c=k.split("-")
    pre="direct-" if c[3]=="24" else ""
    lane=pre+("refine" if c[2]=="3" else "-".join(c[:2]))
    prior=pre+k[:-3]+"total"
    name="r39-"+lane
    path=root/(name+".zip")
    require(digest(path.read_bytes())==index[name]["zip_sha256"],"R39 archive")
    with ZipFile(path) as z:
        require(z.read("source.txt").decode().strip()==index[name]["source"],"R39 source")
        receipt=z.read("receipt.json")
        require(digest(receipt)==index[name]["receipt_sha256"],"R39 receipt")
        return (json.loads(receipt,object_pairs_hook=audit.unique)["results"][prior]["samples"],
                z.read("raw/"+prior+".bin").partition(b"\n")[2])


def worker(args):
    directory,item,prior=args
    name=item["name"]
    lane=name.removeprefix("r40-")
    cases=factors.plan(lane)
    members={"source.txt","receipt.json","runtime.txt"}|{"raw/"+c["id"]+".bin" for c in cases}
    with tempfile.TemporaryDirectory() as work:
        dest=Path(work)
        unpack(directory/(name+".zip"),item["zip_sha256"],dest,members)
        require((dest/"source.txt").read_text().strip()==item["source"],"source")
        raw=(dest/"receipt.json").read_bytes()
        require(digest(raw)==item["receipt_sha256"],"receipt")
        records=audit.replay(lane,dest/"raw",[5,2,5])
        require(canonical(records)==raw,"reconstruction "+lane)
        diag={}
        for c in cases:
            k=c["id"]
            path=dest/"raw"/(k+".bin")
            diag[k]=batch.one(path,c)
            if lane in factors.ALL_LANES and c["forces"]=="111":
                samples,body=previous(directory,prior,k)
                require(path.read_bytes().partition(b"\n")[2]==body and
                        canonical(samples)==canonical(records["results"][k]["samples"]),"repeat "+k)
        return records["results"],diag


def auxiliary(directory,prior):
    with tempfile.TemporaryDirectory() as work:
        dest=Path(work)
        unpack(directory/"r39-knit.zip",prior["r39-knit"]["zip_sha256"],dest,
               {"ATTRIBUTION.txt","Read me.txt","clamped_force_data.txt",
                "hashes.json","sliding_force_data.txt"})
        history=preload.replay(dest)
    return dict(history=history,contact=membrane.report(),localization=crosscheck.check(directory))


def collect(directory,workers):
    prior=read(HERE.parents[1]/"wearable-r39-refinement"/"evidence"/"index.json")
    idx=read(HERE/"index.json")
    require(set(idx)=={"r40-"+l for l in factors.AVAILABLE} and
            all(k==v["name"] for k,v in idx.items()),"input roster")
    rows,diag={},{}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for records,events in pool.map(worker,[(directory,i,prior) for i in idx.values()]):
            require(not (rows.keys() & records.keys()),"duplicate")
            rows.update(records)
            diag.update(events)
    return rows,diag,decision.evaluate(rows,diag),auxiliary(directory,prior)


def render(out,rows,diag,result):
    subset={}
    for k,r in rows.items():
        subset[k]={field:r[field] for field in ("hoop_pct","gap_mm","vertex_count")}
        subset[k]["samples"]=[{f:s[f] for f in ("frame","hoop_pct","gap_mm")} for s in r["samples"]]
    payload=json.dumps(dict(rows=subset,diagnostics=diag,decision=result),
                       sort_keys=True,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    template=(HERE/"review.html").read_text()
    require(template.count("__DATA__")==1,"payload")
    out.write_text(template.replace("__DATA__",payload))


def verify(directory,workers,html=None):
    rows,diag,result,extras=collect(directory,workers)
    for name,value in (("diagnostics",diag),("decision",result),("controls",extras)):
        require(canonical(value)==(HERE/(name+".json")).read_bytes(),name+" drift")
    if html:
        render(html,rows,diag,result)
    return dict(archives=22,repeated_payloads=10,rows=len(rows),frames=len(rows)*72,
                original_eligible=result["original"]["eligible"],relief_eligible=result["relief"]["eligible"],
                relief_edges_passed=sum(c["passed"] for c in result["relief_edges"]),
                advance=result["advance"],physical_fit=None)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path,help="22 provider ZIPs and 7 R39 controls in one folder")
    cli.add_argument("--workers",type=int,choices=range(1,9),default=4)
    cli.add_argument("--html",type=Path)
    args=cli.parse_args()
    print(json.dumps(verify(args.directory,args.workers,args.html),sort_keys=True))
