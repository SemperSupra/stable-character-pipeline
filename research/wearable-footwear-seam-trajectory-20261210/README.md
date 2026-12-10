# Footwear seam transfer and evaluated trajectory

The [owning workcell receipt](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7595524447) records the source, outcomes and first negative observations. Use the existing [footwear rehearsal](../wearable-footwear-rehearsal-20261210/README.md), [support transfer controls](../wearable-footwear-transfer-20261210/README.md) and [material correspondence controls](../wearable-footwear-contact-timing-20261210/README.md) for the frozen fixture sources and previous evidence. Keep generated geometry and receipts in local scratch.

## Indexed seam transfer

```bash
scratch=$(mktemp -d)
cp seam_transfer.py ../wearable-footwear-contact-timing-20261210/layer_support.py "$scratch/"
python3 -B "$scratch/seam_transfer.py" --out "$scratch/seam.json"
```

The exact probe crosses two affine projected charts under common translation. The driver compares closed windows from oriented half-plane clipping and an independent barycentric Gram solve. Transfer requires complete support and a unique two-sided transition with identical source-edge endpoints and weights. Coincident world positions or local index values alone are insufficient. Add `--qualify-position-only` and an unused output path for the deliberate exit-1 control. [Indexed seam receipt](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7595620537)

## Evaluated temporal overshoot

Use the verified Blender 5.2.5 build `5f2fd03c4701`. The driver checks source hashes before authoring, then compares pinned linear and Bézier schedules with matching endpoint outputs.

```bash
scratch=$(mktemp -d)
cp trajectory_overshoot.py ../wearable-footwear-transfer-20261210/attachment_shape.py \
  ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
for phase in write reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/trajectory_overshoot.py" -- --phase "$phase" --out-dir "$scratch"
done
cmp "$scratch/write.json" "$scratch/reopen.json"
```

The equivalent Bézier control checks the sampled linear path. The overshoot and hidden-excursion controls fix the attachment and the comparison surface and exercise the ToeFlex shape channel. Use `--phase negative` with the same scratch directory for the deliberate Blender exit 12. Fresh runs compare the printed `numeric_sha256`, which omits saved-file digests. The measured result concerns sampled vertex positions. [Evaluated trajectory receipt](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7595612929)

## Signed interval decisions

```bash
scratch=$(mktemp -d)
python3 -B interval_decision.py --out "$scratch/interval.json"
python3 -OB interval_decision.py --out "$scratch/interval-optimized.json"
cmp "$scratch/interval.json" "$scratch/interval-optimized.json"
```

The driver combines exact scalar enclosures for one declared witness. Inputs must use exact fractions. It partitions the closed domain into boundary points and open spans. At each atom it intersects the enclosures and checks consistency. A positive lower bound must cover every point to report CLEAR. An exact zero and complete nonnegative coverage prove TOUCH. A consistent negative upper bound on a nonempty atom proves OVERLAP even if other intervals are uncovered. Preserve the exact zero observation when its surrounding signs remain unresolved. A contradiction in the declared source withholds the classification and suppresses its proof locations. Endpoint pairs with different times denote open spans. A source mismatch cannot fill a coverage gap.

A completed-square minimum independently checks the composed classification for quadratic fixtures. Reversing the records and repeating one record must preserve the outcome. Add `--qualify-endpoints-only` and an unused output path for the deliberate exit-1 control. The result applies to the declared scalar witness, with continuous native contact still unqualified. [Earlier consumer audit](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7595406825)
