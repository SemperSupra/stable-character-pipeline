"""Same-build Cycles CPU/GPU comparison using the pinned R095 scene."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import bpy


ROOT = Path(__file__).resolve().parent
R095_COMMIT = "18013400adf720a737f29dabf2e7ded3ddf6617d"
BLOBS = {
    "render.py": "f3db061f2ef7fd4a5e32553c9fb2882bec105c4a",
    "material_contract.py": "123b6e33da8d8ea1f795206567207e8d66f5ea92",
}
PROFILES = {"preview": (128, 8), "review": (512, 32)}
FRAMES = (1, 12)
DEFAULT_RUNTIME = "5.2.5@5f2fd03c4701"


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def pinned_scene(output, version):
    for name, expected in BLOBS.items():
        raw = (ROOT / name).read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}".encode() + bytes([0]) + raw).hexdigest()
        require(blob == expected, f"source blob changed: {name}")
    template = ROOT / "render.py"
    source = template.read_text(encoding="utf-8")
    separator = chr(10) + "for frame in (1,12,24):"
    require(source.count(separator) == 1, "unexpected fixture/render boundary")
    os.environ["R095_OUT"] = str(output / "fixture")
    os.environ["R095_VERSION"] = version
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    exec(compile(source.split(separator, 1)[0], str(template), "exec"), {"__file__": str(template)})
    return bpy.context.scene


def configure(scene, backend):
    if backend == "CPU":
        scene.cycles.device = "CPU"
        return []
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    prefs.refresh_devices()
    selected = [device for device in prefs.devices if device.type == backend]
    require(len(selected) == 1, f"expected exactly one {backend} device")
    for device in prefs.devices:
        device.use = device.type == backend
    scene.cycles.device = "GPU"
    require(prefs.compute_device_type == backend and scene.cycles.device == "GPU"
            and all(device.use == (device.type == backend) for device in prefs.devices),
            f"{backend}-only settings failed readback")
    return [dict(name=device.name, type=device.type) for device in selected]


def render(scene, output, frame, profile):
    width, samples = PROFILES[profile]
    scene.frame_set(frame)
    scene.render.resolution_x = width
    scene.render.resolution_y = width
    scene.cycles.samples = samples
    scene.render.filepath = str(output)
    start = time.perf_counter()
    result = bpy.ops.render.render(write_still=True)
    wall_s = time.perf_counter() - start
    require(result == {"FINISHED"} and output.stat().st_size > 100, "missing completed render")
    return dict(image=output.name, sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                profile=profile, frame=frame, dimensions=[width, width], samples=samples, wall_s=wall_s)


def main(backend, output, mode, expected_runtime=DEFAULT_RUNTIME):
    require(backend in {"CPU", "CUDA", "METAL"} and mode in {"smoke", "paired"}, "unsupported run")
    version = ".".join(map(str, bpy.app.version))
    build = bpy.app.build_hash.decode()
    require(f"{version}@{build}" == expected_runtime, "unexpected Blender runtime")
    output.mkdir(parents=True, exist_ok=True)
    scene = pinned_scene(output, version)
    devices = configure(scene, backend)
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    scene.render.use_persistent_data = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.seed = 65020
    print("R20_RENDER_DEVICE", backend, devices, flush=True)
    warmup = render(scene, output / "warmup.png", 1, "preview")
    rows = []
    if mode == "paired":
        for profile in PROFILES:
            for frame in FRAMES:
                rows.append(render(scene, output / f"{profile}-{frame}.png", frame, profile))
    receipt = dict(backend=backend, scene_device=scene.cycles.device, blender=bpy.app.version_string,
                   build_hash=bpy.app.build_hash.decode(), upstream=R095_COMMIT,
                   source_blobs=BLOBS, cpu_threads=scene.render.threads, devices=devices,
                   adaptive=scene.cycles.use_adaptive_sampling, denoise=scene.cycles.use_denoising,
                   seed=scene.cycles.seed, warmup=warmup, runs=rows)
    (output / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + chr(10),
                                         encoding="utf-8")
    print("R20_RENDER_RECEIPT", output / "receipt.json", flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    require(len(args) in {3, 4}, "usage: -- CPU_OR_CUDA_OR_METAL OUTPUT_DIR smoke_OR_paired [VERSION@BUILD]")
    main(args[0], Path(args[1]).resolve(), *args[2:])
