# Footwear contact under motion bounds and frame changes

The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7589135903) records cases, first failures and evidence limits. Use the original public [footwear rehearsal](../wearable-footwear-rehearsal-20261210/README.md) to reproduce evaluated geometry and affine receipts. Use the [prior motion experiment](../wearable-footwear-follow-on-20261210/README.md#authored-motion-and-dense-evaluated-observations) to reproduce the exact stored-key reference and analytic chord bounds. Keep generated geometry, queries and outputs in local scratch.

## Coordinatewise minimum separation

Set `PROBE` to the [pinned R20 comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). The exact stationary fixtures cover vertex–face and edge–edge, four distances, three common rotations, and two minimum separations. The probe checks the same exact geometry on both endpoints.

```bash
scratch=$(mktemp -d)
python3 -B rotated_norm.py --probe "$PROBE" --out "$scratch/rotated"
```

A common rigid rotation preserves Euclidean distance. Its components can change the coordinatewise minimum distance in the pinned comparator. With an oblique 3:4:5 rotation, two Euclidean-separated cases become conservative possibles at the same positive minimum-separation parameter. The axis-permutation control preserves the flags. Add `--qualify-euclidean` and a separate output directory to reproduce the rejected interpretation. The receipt retains achieved tolerances above the requested value.

## Evaluated common rotation

Set `CAPTURE` to the scratch directory containing the original rehearsed scene and its reopened pose receipt. Set `BLENDER` to the verified Blender 5.2.5 build `5f2fd03c4701`. Keep the prior footwear source beside the new driver. The test applies one common parent rotation to the original foot and shoe of each side. It compares an inverse-transformed source-frame witness, an oriented-plane distance and the result of a fixed world-vertical projection. Moderate roll/pitch cases and extreme orientation controls are reported separately.

```bash
scratch=$(mktemp -d)
cp rotation.py ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
for phase in capture reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/rotation.py" -- --scene "$CAPTURE/footwear.blend" \
    --endpoints "$CAPTURE/reopened.json" --out-dir "$scratch" --phase "$phase"
done
```

The reopen phase verifies the saved compound and extreme controls with a fresh process. A numerical touch band is part of the sampled label check. Clearance in the rotated plane keeps its source-frame interpretation even when the fixed vertical ray loses support or points to the opposite side of the plane.

## Authored witness roots

Use `MOTION_RUN` for the output directory from the prior motion experiment on this same `CAPTURE`, including its `authored_model.json` and `motion.json`. Stage the exact earlier audit, motion and footwear sources alongside the driver.

```bash
scratch=$(mktemp -d)
cp authored_gap.py ../wearable-footwear-follow-on-20261210/motion.py \
  ../wearable-footwear-rehearsal-20261210/{audit_footwear.py,footwear.py} "$scratch/"
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python "$scratch/authored_gap.py" -- --scene "$CAPTURE/footwear.blend" \
  --poses "$CAPTURE/reopened.json" --model "$MOTION_RUN/authored_model.json" \
  --motion "$scratch/motion.py" --auditor "$scratch/audit_footwear.py" --out "$scratch/gap.json"
python3 -B verify_gap.py "$MOTION_RUN/authored_model.json" "$CAPTURE/reopened.json" "$scratch/gap.json"
```

The driver rereads the saved Action and shape-key settings and independently compares the retained exact stored-key model. It verifies exactly fixed relative XY support, solves the signed affine gaps on each interval and gives each zero event a single interval owner. Add `--qualify-endpoint-only` and a separate output file to reproduce the deliberate exit 12. The bounds and roots cover the declared witness pairs on the authored model. The isolated Bezier override shows how a change of interpolation can invalidate a result even when key poses match.

## Compose the two surface motion bounds

Set `AFFINE_DIR` to the original all-pairs query and result directory and use the exact same `MOTION_RUN` and `CAPTURE` as above. Use a public Git clone containing `eaf520836f7d7c074a854ec18bfb9ec8fa06152d` for the pinned comparator parser.

```bash
scratch=$(mktemp -d)
python3 -B motion_margin.py --public "$(git rev-parse --show-toplevel)" \
  --motion "$MOTION_RUN/motion.json" --endpoints "$CAPTURE/reopened.json" \
  --queries "$AFFINE_DIR/queries.txt" --oracle "$AFFINE_DIR/results.tsv" \
  --probe "$PROBE" --cpu 6 --out "$scratch/margin"
```

Choose an available CPU. The run sums the per-surface coordinatewise allowances for each side and interval, rounds each revised separation upward, and audits the complete census together with original tolerance and time fields. Separate vertex–face and edge–edge negatives expose the underbudget from using only the larger surface allowance. These margins belong to the independently justified authored path. Continuous native contact remains `UNKNOWN` pending actual motion and correspondence evidence.
