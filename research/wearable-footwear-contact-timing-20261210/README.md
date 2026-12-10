# Footwear material correspondence and contact timing

The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7595088685) records exact receipts and result scope. Use the existing [footwear rehearsal](../wearable-footwear-rehearsal-20261210/README.md), [support evidence](../wearable-footwear-support-evidence-20261210/README.md) and [transfer controls](../wearable-footwear-transfer-20261210/README.md) to reproduce pinned geometry and receipts. Keep generated artifacts in local scratch.

## Exact material-relative tangent motion

```bash
scratch=$(mktemp -d)
python3 -B material_relative_motion.py --out "$scratch/material-motion.json"
```

The declared triangle lies on a tilted plane and its vertices follow affine paths. First the driver verifies same-face support through the interval. At each exact touching witness it evaluates the material velocity by holding the current barycentric weights constant, then subtracts that velocity from the world witness velocity. It independently checks the difference using the derivative of the weights. The initial material point and the point presently under the witness have separate records.

A stationary world witness shows opposite relative velocities on expanding and contracting material. A moving witness has zero material-relative velocity when it follows the source material. Loss of support or projected width returns UNKNOWN; a separated witness reports a nonzero signed gap. Add `--qualify-world-motion-heuristic` and an unused output path to reproduce the deliberate exit-1 failure. These geometric and kinematic witnesses establish no force, pressure, physical friction or native continuity.

## Competing projected support faces

```bash
scratch=$(mktemp -d)
python3 -B layer_support.py --out "$scratch/layers.json"
```

The exact fixtures use overlapping planar layers and a closed indexed seam. They keep declared source correspondence and direction-qualified frontmost intersection separate. The independent clipping and segment-intersection calculations verify common-XY ordering over a footprint with bounded plane heights. Ties, unresolved order, missing declared support and incomplete frontmost coverage withhold the corresponding witness. Add `--qualify-center-as-source` and an unused output path for the intentional failure.

## Evaluated material and spatial witnesses

Use verified Blender 5.2.5 build `5f2fd03c4701` and the existing public authored footwear sources. Stage the three scripts together, then use independent processes to author and reopen.

```bash
scratch=$(mktemp -d)
cp material_witness.py ../wearable-footwear-transfer-20261210/attachment_shape.py \
  ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
for phase in write reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/material_witness.py" -- --phase "$phase" --out-dir "$scratch"
done
cmp "$scratch/write.json" "$scratch/reopen.json"
```

The fixed barycentric point follows its original source vertices. The spatial witness keeps its initial XY location and intersects the same evaluated face at each sampled time. Attachment only, shape only and fully frozen cases isolate the contributions. The near-edge probe checks refusal after leaving the indexed face. Continuous motion and physical traction remain unqualified.

## Common-time swept culling

Set `CAPTURE` to the reopened footwear pose receipt and `BROAD_RUN` to the original rehearsal broad-phase output directory. Set `AXIS_RUN` to the complete axis-culling output from the prior transfer experiment for the same pose receipt.

```bash
scratch=$(mktemp -d)
cp common_time.py ../wearable-footwear-support-evidence-20261210/endpoint_identity.py "$scratch/"
python3 -B "$scratch/common_time.py" --public "$(git rev-parse --show-toplevel)" \
  --geometry "$CAPTURE/reopened.json" --axis-summary "$AXIS_RUN/summary.json" \
  --axis-candidates "$AXIS_RUN/candidates.tsv" \
  --original-broad-ids "$BROAD_RUN/capture-candidate-ids.tsv" --out "$scratch/time"
```

This driver verifies the exact prior candidate stream and the component-budget values. It intersects closed, axis-specific overlap-time sets and checks every resulting interval using an independent partition of the affine roots. Disjoint axes in time are a necessary-condition cull. Exact touching singleton times and disconnected windows are preserved. The report retains existing comparator possibles and achieved-tolerance flags alongside the time results.
