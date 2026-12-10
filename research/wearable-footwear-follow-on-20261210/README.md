# Footwear follow-on motion and contact controls

Continue from the [original two-foot rehearsal](../wearable-footwear-rehearsal-20261210/README.md). Every input is original and public. The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7588680326) records measurements, first failures and interpretation limits. Set `CAPTURE` to the scratch directory containing the saved/reopened Blender scene and receipts. Set `AFFINE_DIR` to the all-pairs output directory from the original rehearsal. Set `CANDIDATES` to its exact candidate ID file. Run the commands from this directory. Keep generated geometry and output in scratch.

## Authored motion and dense evaluated observations

Use the verified Blender 5.2.5 build `5f2fd03c4701`. The analysis reconstructs the ideal stored-key model from the independently pinned original source, checks Blender's actual Action channel settings, and reads indexed local and world geometry on the dense grid. The authored path is piecewise affine with a constant identity linear object transform. Its difference from the chord of evaluated endpoints is affine per interval, which bounds its norm by the maximum endpoint norm on that interval. Dense native readback provides a separate observed residual.

```bash
scratch=$(mktemp -d)
cp motion.py ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python "$scratch/motion.py" -- --scene "$CAPTURE/footwear.blend" \
  --endpoints "$CAPTURE/reopened.json" --out-dir "$scratch"
```

The report distinguishes the exact authored bound from the inspected Blender samples. It preserves wrong-clock, nonlinear Action and insufficient-guard controls. Native motion between observed poses remains `UNKNOWN`.

## Coordinate boxes for sampled plantar witnesses

```bash
scratch=$(mktemp -d)
auditor=../wearable-footwear-rehearsal-20261210/audit_footwear.py
python3 -B witness_intervals.py --poses "$CAPTURE/reopened.json" --auditor "$auditor" \
  --out "$scratch/intervals.json"
python3 -B verify_corners.py "$CAPTURE/reopened.json" "$auditor" "$scratch/intervals.json"
```

The auditor and fixture observations are pinned. A separately reconstructed scene can have distinct `.blend` bytes. The coordinate boxes are hypothetical independent input bounds. Each projected orientation is affine in any one coordinate with the others held fixed. Once the denominator's sign and strict support are established, the barycentric weights and gap are linear-fractional in each projected coordinate. Their extrema therefore occur at corners. The independent verifier checks the full corner products for representative witnesses. Use `--qualify-nominal` with a separate output path to reproduce the deliberate exit 1 for treating exact touches as definite under nonzero error.

## Candidate-only affine comparison

```bash
scratch=$(mktemp -d)
python3 -B filtered_replay.py --queries "$AFFINE_DIR/queries.txt" --oracle "$AFFINE_DIR/results.tsv" \
  --candidates "$CANDIDATES" --probe "$PROBE" --cpu 6 --out "$scratch/filtered"
```

Choose an available CPU and the pinned R20 probe from the original rehearsal. This compares the candidate subset against the **entire pinned all-pairs oracle**, including the complement, result identity, output bytes and achieved tolerances. The positive outcome qualifies this frozen fixture's candidate set. Applying candidate-only execution to new geometry needs independently justified pruning and motion bounds.

## Independent capture and source-ID checks

Use `--before` with the original [affine comparator entry point](../wearable-footwear-rehearsal-20261210/README.md#audit-the-complete-affine-comparator-census) to recheck the independently retained before-save bytes, frozen ordered point IDs and regenerated witness audit before issuing queries. Use separately retained files and the approved source custody path in actual native work. The public fixture demonstrates file binding and audit regeneration. Authority and producer authentication stay with the approved execution and custody path.

```bash
scratch=$(mktemp -d)
python3 -B ../wearable-footwear-rehearsal-20261210/verify_custody.py \
  --poses "$CAPTURE/reopened.json" --before "$CAPTURE/before.json" \
  --candidate-ids "$CANDIDATES" --geometry-receipt "$GEOMETRY_AUDIT" \
  --broadphase-receipt "$BROADPHASE_RECEIPT" --out "$scratch/controls"
```
