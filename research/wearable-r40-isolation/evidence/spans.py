"""Exploratory scale sensitivity. Never substitutes for the frozen decision."""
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


def compare(rows,edges):
    require(len(rows)==18 and len(edges)==21,"relief census")
    report={}
    for metric in ("hoop_pct","span_pct","p95_pct"):
        values=[]
        for edge in edges:
            a,b=(rows[edge[k]] for k in ("a","b"))
            require(a["eligible"] and b["eligible"],"ineligible pair")
            curves=[]
            for row in (a,b):
                samples=row["samples"]
                require([s["frame"] for s in samples]==list(range(1,73)),"clock")
                curve=[r[metric] for r in samples]
                require(max(curve)==row[metric],"peak drift")
                curves.append(curve)
            delta=abs(a[metric]-b[metric])
            first=next((i for i,(x,y) in enumerate(zip(*curves,strict=True),1)
                        if abs(x-y)>5),None)
            ok=delta<=5 and abs(a["gap_mm"]-b["gap_mm"])<=.5
            if metric=="hoop_pct":
                require(ok is edge["passed"],"primary gate disagreement")
            values.append(dict(a=edge["a"],b=edge["b"],peak_difference_pp=delta,
                               first_frame_over_five_pp=first,within=ok))
        report[metric]=dict(within=sum(e["within"] for e in values),
            max_difference_pp=max(e["peak_difference_pp"] for e in values),
            any_frame_over_five=sum(e["first_frame_over_five_pp"] is not None for e in values),
            pairs=values)
    return report


def evaluate(root):
    idx=v.read(HERE/"index.json")
    rows={}
    for lane in factors.RELIEF:
        name="r40-"+lane
        path=root/(name+".zip")
        require(v.digest(path.read_bytes())==idx[name]["zip_sha256"],"archive")
        with ZipFile(path) as z:
            b=z.read("receipt.json")
            require(v.digest(b)==idx[name]["receipt_sha256"],"receipt")
            records=json.loads(b,object_pairs_hook=v.audit.unique)["results"]
            require(set(records)=={c["id"] for c in factors.plan(lane)},"case roster")
            rows.update(records)
    return compare(rows,v.read(HERE/"decision.json")["relief_edges"])


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    result=evaluate(cli.parse_args().directory)
    require(v.canonical(result)==(HERE/"spans.json").read_bytes(),"scale drift")
    print(json.dumps({k:m["within"] for k,m in result.items()},sort_keys=True))
