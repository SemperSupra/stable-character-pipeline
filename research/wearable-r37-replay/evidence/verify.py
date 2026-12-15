"""Audit all five original provider archives. Optional self-contained HTML from measured data."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from attachment import require
from integration import drape
from replay import replay

VERSION = [5, 2, 5]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(archives, root):
    results = {}
    for entry in json.loads((HERE/"index.json").read_text()):
        name = entry["name"]
        archive = archives/(name+".zip")
        require(digest(archive) == entry["zip_sha256"], f"{name} archive digest")
        directory = root/name
        # The hash binds these exact, already reviewed provider ZIPs.
        with zipfile.ZipFile(archive) as z:
            require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), "members")
            z.extractall(directory)
        require((directory/"source.txt").read_text().strip() == entry["source"], "source revision")
        require(digest(directory/"receipt.json") == entry["receipt_sha256"], "stored receipt")
        lane = name.removeprefix("r37-")
        raw = directory/"raw"
        result = drape.replay(raw, VERSION) if lane == "drape" else replay(lane, raw, VERSION)
        serialized = json.dumps(result, sort_keys=True, allow_nan=False)+"\n"
        require(serialized.encode() == (directory/"receipt.json").read_bytes(), f"{lane} replay drift")
        results[lane] = result
    require(set(results) == {"attachment","transfer","bend","shear","drape"}, "coverage")
    return results


def profile(data):
    frames = []
    for r in data["frames"]:
        xyz = r["xyz_m"]
        center = r["center_m"]
        gap = min(drape.triangle_distance(center, *(xyz[i] for i in f)) for f in drape.FACES)-.1
        strain = max(abs(math.dist(xyz[i],xyz[j])/math.dist(drape.REST[i],drape.REST[j])-1)
                     for i,j in drape.EDGES)
        def xz(p):
            return [round(1000*p[i], 4) for i in (0,2)]
        frames.append(dict(gap=gap*1000, strain=strain*100, center=xz(center),
                           line=[xz(p) for p in xyz[55:66]]))
    return frames


def review(results, root, output):
    obs = root/"r37-drape"/"raw"
    data = {v: profile(json.loads((obs/(v+".json")).read_bytes())) for v in ("visible","disabled")}
    for v, frames in data.items():
        ref = results["drape"]["variants"][v]
        require(abs(min(f["gap"] for f in frames)/1000-ref["min_gap_m"]) < 1e-12, "gap")
        require(abs(max(f["strain"] for f in frames)/100-ref["max_abs_edge_strain"]) < 1e-12, "strain")
    data["transfer"] = results["transfer"]["result"]["rows"]
    html = (HERE/"template.html").read_text(encoding="utf-8")
    with output.open("x", encoding="utf-8") as file:
        file.write(html.replace("__OBSERVATIONS__", json.dumps(data, allow_nan=False, separators=(",",":"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, help="directory with the original five r37-*.zip files")
    parser.add_argument("--html", type=Path, help="new report file")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        evidence = verify(args.archives, Path(tmp))
        if args.html:
            review(evidence, Path(tmp), args.html)
        print(json.dumps(dict(verified=sorted(evidence),
                              transfer=evidence["transfer"]["result"]["summary"],
                              drape=evidence["drape"]["controls"]), sort_keys=True))
