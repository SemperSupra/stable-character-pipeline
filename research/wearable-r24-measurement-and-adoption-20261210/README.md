# R24 measurement and adoption controls

All inputs are original public fixtures. The [R24 DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7585801938) records the source identities, first failures and measured limits. Keep raw geometry, renders and timing logs in scratch.

## Render-call routing

Use the original CUDA summary and process logs from [R20](../wearable-r20-solver-contact-render-20261210/README.md#cycles-cpu-and-cuda-comparison), and the original Metal summary and logs from the [R22 benchmark](../wearable-r20-solver-contact-render-20261210/README.md#metal-comparison-on-an-admitted-native-macos-host). The accepted summaries are byte-pinned. A new measurement needs its own receipt and analysis.

```bash
python3 -B batch_routing.py /path/to/r20-cuda /path/to/r22-metal > routing.json
```

The crossover compares the observed extra GPU warm-up with its measured savings per review frame in one process. It covers render calls and PNG writes. It excludes process startup, work scheduling and changes in scene complexity. The range is taken across the four measured frame pairs and is not a confidence interval. A null result means the GPU lost each sampled per-frame comparison at that profile.

## Coupon coordinate precision

Reproduce the R22 coupon in the [R22 scratch workflow](../wearable-r22-metal-and-bounds-20261210/README.md#third-solver-resolution). Preserve its files as `r22_raw.json` and `r22_result.json`. Keep the prior pinned R18/R19/R20 sources, fixture inputs and `r20_raw.json` in the same scratch directory. Copy `axial_precision.py` from this checkpoint beside them.

```bash
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python axial_precision.py
python3 -B axial_precision.py --analyze
```

The analysis reconstructs the legacy finite difference from stored native vertices. It compares compensated and high-precision readouts, then bounds isolated round-to-nearest binary32 storage. The tighter bound assumes shared upper pin coordinates before rounding. This scope leaves internal solver arithmetic and physical convergence unresolved.

## Contact receipt validation

Use the full audit in the existing [R20 comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). To reproduce the first failure without overwriting the corrected source, copy the historical file to scratch.

```bash
audit=research/wearable-r20-solver-contact-render-20261210/evaluate.py
validator=research/wearable-r24-measurement-and-adoption-20261210/validate_audit.py
scratch=$(mktemp -d)
git show "77e4e4b0482f67d61e800e01ff89ecccb13b5d3c:$audit" > "$scratch/original.py"
if python3 -B "$validator" "$scratch/original.py"; then
    echo 'Historical malformed-row check unexpectedly passed' >&2
    exit 1
else
    test "$?" -eq 1
fi
python3 -B "$validator" "$audit" --overflow
python3 -BO "$validator" "$audit" --overflow
```

The historical audit exits 1 on the malformed-row test. The changed audit exits zero on the valid and rejection controls, including when Python optimizes assertions. Rerun the R20 native-derived comparator inputs to check the full authentic output against the original R20 digests. The guard validates the wire formats and retains finite above-target tolerance counts.

## CPU swept filtering

Reproduce the R19 sleeve positions and authentic R20 comparator receipts with the [existing commands](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). Copy `run.sh`, `fixture.py` and `swept_filter.cpp` from this checkpoint to a new Linux scratch directory.

```bash
git clone --filter=blob:none --single-branch --branch research/wearable-r17-follow-on-20261210 \
    https://github.com/SemperSupra/stable-character-pipeline.git public
git -C public checkout --detach 77e4e4b0482f67d61e800e01ff89ecccb13b5d3c
export R24_RAW=/path/to/clock-final-positions.json
export R24_R20=/path/to/original-r20-comparator-directory
export R24_CPU=6
bash run.sh capture
```

Set `R24_CPU` to an available logical CPU. The run verifies candidate IDs against the authentic R20 Cartesian audit and compares exact per-group results across Cartesian, BVH rebuild and BVH refit paths. The 4× and 16× geometries are spaced copies for scaling. The timing covers construction, sweeping, padding, queries and stable output ordering. It excludes Blender and the narrow-phase solver.
