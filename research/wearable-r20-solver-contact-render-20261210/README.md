# R20 solver, contact and rendering controls

All inputs are original public fixtures. The [R20 numerical DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7584899139) records results, first failures and evidence limits. Use the checksum-verified Blender 5.2.5 LTS build documented in [R18](../wearable-r18-native-controls-20261210/README.md#source-and-runtime). Keep native receipts and images in scratch storage.

## Coupon sensitivity at fixed cadence

Run the coupon portion of [R19](../wearable-r19-clock-refinement-20261210/README.md) to reproduce `raw.json` and `result.json`. In that scratch directory, preserve those files as `r19_raw.json` and `r19_result.json`. Copy `quality_factorial.py` from this checkpoint beside the pinned prior inputs, then run:

```bash
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python quality_factorial.py
```

The factorial varies stiffness bracket and cloth steps per frame, with 24 fps and all other fixture inputs held. It reuses the exact R19 control and independently checks its baseline. The late-window rank check, full-horizon control, and per-component drift are distinct results.

## Sleeve cadence at matched solver step

Run the sleeve portion of [R19](../wearable-r19-clock-refinement-20261210/README.md). Copy `cadence.py`, `cadence.patch` and `verify_cadence.py` from this checkpoint into that scratch directory. Then run:

```bash
cp clock.py clock_cadence.py
patch --quiet clock_cadence.py cadence.patch
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python cadence.py -- first
python3 -B verify_cadence.py first-summary.json first-positions.json clock-final-positions.json
```

The patch lets the existing public R19 runner vary quality alongside cadence. The experiment retains the fixed-quality comparison and checks a reversed-read repeat. It compares native samples at matched times.

## Conservative 3D contact comparison

Use an empty scratch directory on Ubuntu 24.04 with the `noble-updates/universe` package source enabled. The byte-identical probe was built with GCC/G++ `13.3.0-6ubuntu2~24.04.1`, Git, curl, Python and `dpkg-deb`. Copy `build.sh`, `probe.cpp` and `evaluate.py` from this checkpoint there. Build from the original upstream files and rerun the R19 sleeve to get `clock-final-positions.json`.

```bash
set -euo pipefail
git clone https://github.com/Continuous-Collision-Detection/Tight-Inclusion.git upstream
git -C upstream checkout --detach ad973f2f7c8c1eedede754cd8b57e474fbed6d20
mkdir -p deps benchmark
(
    cd deps
    apt-get download libeigen3-dev=3.4.0-4build0.1
    echo '56c05756bd5bf1e7d1c30ea545786a51684b3c796f8289b20cc803b2f1e6f754  libeigen3-dev_3.4.0-4build0.1_all.deb' | sha256sum --check
    dpkg-deb -x libeigen3-dev_3.4.0-4build0.1_all.deb eigen
)
git clone --branch v1.11.0 --depth 1 https://github.com/gabime/spdlog.git deps/spdlog
test "$(git -C deps/spdlog rev-parse HEAD)" = ad0e89cbfb4d0c1ce4d097e134eb7be67baebb36

samples=https://raw.githubusercontent.com/Continuous-Collision-Detection/Sample-Queries/a744562c7a842e9eee033fcea290e75a4a8e7b4e/unit-tests
for i in 0 1; do
    curl -fsSL "$samples/edge-edge/data_0_$i.csv" -o "benchmark/ee$i.csv"
    curl -fsSL "$samples/vertex-face/data_0_$i.csv" -o "benchmark/vf$i.csv"
done
bash build.sh
echo '470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781  probe' | sha256sum --check
python3 -B evaluate.py /path/to/clock-final-positions.json final
```

The audit checks every selected pair, including candidates the swept AABB rejected. It uses affine endpoint motion and hypothetical separation margins. The native continuous status remains `UNKNOWN` where no independently justified trajectory bound exists.

## Cycles CPU and CUDA comparison

From the checkout root, use Bash to stage the exact original R095 setup and PNG comparator.

```bash
set -euo pipefail
scratch=$(mktemp -d)
r095=18013400adf720a737f29dabf2e7ded3ddf6617d
source=research/r095-render-pixel-parity
current=research/wearable-r20-solver-contact-render-20261210
git fetch --no-tags origin "$r095"
cp "$current/render_benchmark.py" "$current/summarize_render.py" "$scratch/"
for file in render.py material_contract.py compare_png.py; do
    git show "$r095:$source/$file" > "$scratch/$file"
done
test "$(git hash-object "$scratch/compare_png.py")" = 28bdf78e85dabc8ee6591a8640dd0a9a59b60a30
cd "$scratch"

for tag in CPU-1 CUDA-1 CUDA-2 CPU-2; do
    backend=${tag%-*}
    "$BLENDER" --factory-startup --background --disable-autoexec --debug-cycles \
        --threads 4 --python-exit-code 12 --python render_benchmark.py \
        -- "$backend" "$PWD/$tag" paired > "$tag.log" 2>&1
done
python3 -B summarize_render.py "$PWD" > summary.json
```

The comparison measures per-render wall time including PNG write, with separate warm-ups and actual backend readback from Cycles. Its parity screen is normalized RGB RMSE ≤0.02 across matching images. The 128² and 512² profiles use 8 and 32 samples respectively. The observed performance is scoped to the tested scene, devices, software and settings.

## Metal comparison on an admitted native macOS host

Stage the same pinned fixture. Substitute `METAL` for `CUDA` and set `runtime` from installed Blender readback. The BigMac canary uses `5.3.0@02f0899d78e3`. CPU and Metal must use the same host and pinned runtime.

```bash
runtime=5.3.0@02f0899d78e3
for tag in CPU-1 METAL-1 METAL-2 CPU-2; do
    backend=${tag%-*}
    "$BLENDER" --factory-startup --background --disable-autoexec --debug-cycles \
        --threads 4 --python-exit-code 12 --python render_benchmark.py \
        -- "$backend" "$PWD/$tag" paired "$runtime" > "$tag.log" 2>&1
done
python3 -B summarize_render.py "$PWD" METAL "$runtime" > summary.json
```

This compares backends on the same build. The benchmark build does not change the pinned R009 runtime.
