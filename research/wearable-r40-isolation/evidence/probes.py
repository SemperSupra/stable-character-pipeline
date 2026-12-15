"""Independently replay five supplementary controls against original payloads."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import factors
from factors import require
from evidence import verify as v


def positions(blob,vertices,faces):
    data=blob.partition(b"\n")[2]
    frame_size=4+720*12+vertices*12+faces
    require(len(data)==72*frame_size,"position clock")
    for f in range(72):
        start=f*frame_size+4+720*12
        yield data[start:start+12*vertices]


def evaluate(root):
    controls=v.read(HERE/"probe-index.json")
    original=v.read(HERE/"index.json")
    require(set(controls)=={"r40-"+x for x in factors.PROBES},"control roster")
    out={}
    for lane,(parent,bits) in factors.PROBES.items():
        name="r40-"+lane
        item=controls[name]
        require(item["name"]==name,"binding")
        rows,events=v.worker((root,item,{}))
        base="r40-"+parent
        pin=original[base]
        archive=root/(base+".zip")
        require(v.digest(archive.read_bytes())==pin["zip_sha256"],"paired baseline")
        prior,=[c for c in factors.plan(parent) if c["forces"]==bits]
        k=prior["id"]
        with ZipFile(archive) as z:
            a=json.loads(z.read("receipt.json"),object_pairs_hook=v.audit.unique)["results"][k]
            raw=z.read("raw/"+k+".bin")
            require(v.digest(raw)==a["sha256"],"partner")
        b=rows[lane]
        with ZipFile(root/(name+".zip")) as z:
            changed=z.read("raw/"+lane+".bin")
        n=prior["mesh"]
        def series(data):
            return positions(data,(10*n+1)*24*n,240*n*n)
        first=next((i for i,(before,after) in enumerate(zip(series(raw),series(changed),strict=True),1)
                    if before!=after),None)
        def summary(r):
            return dict(hoop_pct=r["hoop_pct"],gap_mm=r["gap_mm"],tracking_um=r["tracking_um"],
                        frame2_hoop_pct=r["samples"][1]["hoop_pct"],frame2_gap_mm=r["samples"][1]["gap_mm"])
        out[lane]=dict(paired_with=k,first_different_frame=first,original=summary(a),
                       probe=summary(b),first=events[lane]["first"],qualification=None)
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    result=evaluate(cli.parse_args().directory)
    require(v.canonical(result)==(HERE/"probes.json").read_bytes(),"supplement drift")
    print(json.dumps(result,sort_keys=True,allow_nan=False))
