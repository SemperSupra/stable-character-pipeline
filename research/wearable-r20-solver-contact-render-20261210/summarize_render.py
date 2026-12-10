"""Verify Cycles devices and compare paired CPU/GPU images and render time."""
import hashlib
import json
from pathlib import Path
import statistics
import sys

from compare_png import compare, png_pixels


LIMIT = 0.02
PROFILES = {"preview": (128, 8), "review": (512, 32)}
DEFAULT_RUNTIME = "5.2.5@5f2fd03c4701"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def read_run(root, tag, expected_runtime):
    folder = root / tag
    backend = tag.split("-")[0]
    receipt = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    require(receipt["backend"] == backend and receipt["scene_device"] == ("GPU" if backend == "CUDA" else "CPU"),
            f"device mismatch in {tag}")
    version = receipt["blender"].split()[0]
    require(f"{version}@{receipt['build_hash']}" == expected_runtime and receipt["cpu_threads"] == 4
            and receipt["seed"] == 65020 and not receipt["adaptive"] and not receipt["denoise"],
            f"settings mismatch in {tag}")
    lines = (root / f"{tag}.log").read_text(encoding="utf-8").splitlines()
    tracing = [line.split("Path tracing on: ", 1)[1] for line in lines if "Path tracing on: " in line]
    require(len(tracing) == 5 and all(f"({backend.lower()})" in device.lower() for device in tracing),
            f"runtime device log mismatch in {tag}")
    rows = {(row["profile"], row["frame"]): row for row in receipt["runs"]}
    require(len(receipt["runs"]) == len(rows) == 4
            and set(rows) == {(profile, frame) for profile in PROFILES for frame in (1, 12)},
            f"missing render in {tag}")
    for (profile, _), row in rows.items():
        width, spp = PROFILES[profile]
        png = folder / row["image"]
        require(row["dimensions"] == [width, width] and row["samples"] == spp
                and row["wall_s"] > 0 and hashlib.sha256(png.read_bytes()).hexdigest() == row["sha256"]
                and png_pixels(png)[0] == (width, width), f"image or render mismatch in {tag}")
    return receipt, rows, tracing[0]


def main(root, gpu_backend="CUDA", expected_runtime=DEFAULT_RUNTIME):
    require(gpu_backend in {"CUDA", "METAL"}, "unsupported GPU backend")
    runs = ("CPU-1", f"{gpu_backend}-1", f"{gpu_backend}-2", "CPU-2")
    data = {tag: read_run(root, tag, expected_runtime) for tag in runs}
    warmup = {tag: value[0]["warmup"]["wall_s"] for tag, value in data.items()}
    backend_key = gpu_backend.lower()
    profiling = {}
    all_rows = []
    for profile in PROFILES:
        rows = []
        for rep in (1, 2):
            cpu = f"CPU-{rep}"
            gpu = f"{gpu_backend}-{rep}"
            for frame in (1, 12):
                a, b = [data[tag][1][profile, frame] for tag in (cpu, gpu)]
                metrics = compare(root / cpu / a["image"], root / gpu / b["image"])
                rows.append(dict(rep=rep, frame=frame, cpu_wall_s=a["wall_s"],
                                 **{f"{backend_key}_wall_s": b["wall_s"]}, **metrics))
        cpu = statistics.median(row["cpu_wall_s"] for row in rows)
        gpu = statistics.median(row[f"{backend_key}_wall_s"] for row in rows)
        profiling[profile] = dict(cpu_median_s=cpu, pairs=rows,
                                  **{f"{backend_key}_median_s": gpu, f"cpu_over_{backend_key}": cpu / gpu})
        all_rows.extend(rows)
    result = dict(rmse_limit=LIMIT, max_rmse=max(row["rmse"] for row in all_rows),
                  paired_images=len(all_rows), cold_warmup_wall_s=warmup,
                  devices={tag: data[tag][2] for tag in runs}, profiles=profiling)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    require(result["max_rmse"] <= LIMIT, "same-build CPU/GPU image parity failed")


if __name__ == "__main__":
    require(2 <= len(sys.argv) <= 4, "usage: summarize_render.py BENCHMARK_ROOT [CUDA_OR_METAL] [VERSION@BUILD]")
    main(Path(sys.argv[1]), *sys.argv[2:])
