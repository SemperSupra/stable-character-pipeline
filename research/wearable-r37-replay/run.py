"""Run one whole case per fresh child. Never pool Blender scenes between cases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess

from design import cases

HERE = Path(__file__).resolve().parent
SOURCES = {"native-blender-sew-plane-20261209/screen.py":
           "7ce72b04fa1088b698ed7bcbc81fbbe8815486b9",
           "wearable-r21-matched-mass-20261210/matched.py":
           "d5398a097dd03d9e47e957dbd23c6f43ae5b5acb",
           "native-blender-sew-plane-20261209/coupon.py":
           "81b891ae25d61068afca8ad6f563786e24a615e0"}


def verify(root):
    for name, expected in SOURCES.items():
        data = (root/name).read_bytes()
        if hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest() != expected:
            raise ValueError(f"source mismatch {name}")


def child(program, *args):
    subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                    "-t", "2", "--python-exit-code", "12", "--python",
                    HERE/program, "--", *args], check=True, timeout=180)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="frozen R21 research directory")
    parser.add_argument("lane", choices=["shear", "bend", "attachment", "transfer"])
    parser.add_argument("out", type=Path, help="new directory")
    parser.add_argument("--workers", type=int, default=1, choices=[1, 2, 3])
    args = parser.parse_args()
    root = args.root.resolve()
    verify(root)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    if args.lane == "attachment":
        child("native_attachment.py", out/"attachment.json")
    else:
        from cohort import plan
        transfer = args.lane == "transfer"
        jobs = plan() if transfer else cases(args.lane)

        def execute(case):
            identity = case["id"]
            print(identity, flush=True)
            if transfer:
                child("native_transfer.py", root, identity, out/(identity+".json"))
            else:
                child("capture.py", root, args.lane, identity, out/(identity+".json"))
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(execute, jobs))


if __name__ == "__main__":
    main()
