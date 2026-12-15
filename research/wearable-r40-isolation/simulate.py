"""One child per solve with the R37 pinned input preflight."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import hashlib
import factors as grid

HERE = Path(__file__).resolve().parent

def verify(root):
    data = (root/"native-blender-sew-plane-20261209"/"screen.py").read_bytes()
    if hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest() != "7ce72b04fa1088b698ed7bcbc81fbbe8815486b9":
        raise ValueError("unrecognized screen.py")


def capture(root, lane, case, out):
    name = case["id"]
    print(name, flush=True)
    subprocess.run(["blender","-b","--factory-startup","--disable-autoexec","-t","2",
                    "--python-exit-code","12","--python",HERE/"native.py","--",root,
                    lane,name,out/(name+".bin")],check=True,timeout=420)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path,help="frozen R21 research directory")
    p.add_argument("lane",choices=grid.ALL_LANES)
    p.add_argument("out",type=Path,help="fresh raw directory")
    args = p.parse_args()
    verify(args.root)
    args.out.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda c: capture(args.root.resolve(),args.lane,c,args.out.resolve()),grid.plan(args.lane)))
