"""Public numerical data from S. Poincloux (2025), Zenodo 17075127, CC BY 4.0."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

# Zenodo's file checksums guard against partial downloads and HTML responses.
# The receipt additionally binds the actual bytes read through HTTPS to SHA-256.
FILES = {
    "Read me.txt": "819bd06725800041190b97068a0ef1c6",
    "clamped_force_data.txt": "611c276c6e63e6f2e152148e4a91d165",
    "sliding_force_data.txt": "1d821853a5e90c4ac56fb668347173e5",
}
CREDIT = """Samuel Poincloux (2025). Force and position dataset for
"Geometry and Elasticity of a Knitted Fabric" (second version).
https://doi.org/10.5281/zenodo.17075127
Creative Commons Attribution 4.0 International
https://creativecommons.org/licenses/by/4.0/
Unmodified subset of the original dataset, two force tables and readme.
Associated publication https://doi.org/10.1103/PhysRevX.8.021075
"""


def check(name, data):
    if hashlib.md5(data, usedforsecurity=False).hexdigest() != FILES[name]:
        raise ValueError(f"{name} differs from Zenodo record")
    return hashlib.sha256(data).hexdigest()


def acquire(root):
    root.mkdir(exist_ok=False, parents=True)
    (root/"ATTRIBUTION.txt").write_text(CREDIT, encoding="utf-8")
    manifest = {}
    for name in FILES:
        path = urllib.parse.quote(name)
        for url in (f"https://zenodo.org/records/17075127/files/{path}?download=1",
                    f"https://zenodo.org/api/records/17075127/files/{path}/content",
                    f"https://zenodo.org/records/17075127/files/{path}"):
            try:
                with urllib.request.urlopen(url,timeout=25) as response:
                    data = response.read(2_000_000)
                digest = check(name,data)
            except (OSError,ValueError) as error:
                print(name,type(error).__name__,getattr(error,"code",None),flush=True)
                continue
            (root/name).write_bytes(data)
            manifest[name] = dict(url=url,sha256=digest,bytes=len(data))
            print(name,len(data),digest,flush=True)
            break
    (root/"hashes.json").write_text(json.dumps(manifest,sort_keys=True)+"\n")
    if manifest.keys()!=FILES.keys():
        raise ValueError("incomplete force dataset")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    acquire(cli.parse_args().directory)
