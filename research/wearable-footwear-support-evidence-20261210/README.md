# Footwear support and contact evidence

The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7589908367) records the qualification results. Use the original public [footwear rehearsal](../wearable-footwear-rehearsal-20261210/README.md) to reproduce evaluated geometry and affine receipts. Use the [prior motion-bound experiments](../wearable-footwear-motion-bounds-20261210/README.md) to reproduce the authored witness and composed-motion receipts. Keep generated geometry, queries and outputs in local scratch.

## Signed-gap time windows

Use the prior authored witness experiment to produce the signed-gap receipt. Set `GAP_RECEIPT` to that file and `GAP_SHA256` to the digest of the corresponding independently verified receipt. The reference loader checks the digest and confirms complete, continuous affine pieces with uniquely owned knots.

```bash
scratch=$(mktemp -d)
python3 -B gap_time_bounds.py --reference "$GAP_RECEIPT" \
  --reference-sha256 "$GAP_SHA256" --point-error-m 1/8192 \
  --plane-error-m 1/8192 --continuous-gap --out "$scratch/time-windows.json"
```

The example budgets are hypothetical bounds, in metres, on the point height and the supported plane height in the same oriented measurement direction. They require a separate justification for the chosen projection and for the entire candidate interval. The implementation adds the two bounds and solves the exact closed band `|reference_gap| <= combined_error` within each owned piece. Outside this band the sign is determined under the assumed bounds. When signed separation is continuous and the known signs on either side differ, at least one zero lies in the band. Without the continuity premise omit `--continuous-gap`. Multiple roots remain possible even with continuity. Add `--qualify-unique` and a separate output path to reproduce the rejected uniqueness claim. Native support and continuous gap remain unqualified.

## Evaluated affine attachment frame

Set `CAPTURE` to the original footwear scratch capture and `BLENDER` to the verified Blender 5.2.5 build `5f2fd03c4701`. Stage the released rotation source from Git so its blob bytes are preserved.

```bash
scratch=$(mktemp -d)
revision=781765a2f5f379e6a6b7dfecf3e48893d8284153
repo=$(git rev-parse --show-toplevel)
git -C "$repo" cat-file -e "$revision^{commit}" 2>/dev/null ||
  git -C "$repo" fetch --no-tags origin "$revision"
git -C "$repo" show \
  "$revision:research/wearable-footwear-motion-bounds-20261210/rotation.py" > "$scratch/rotation.py"
cp affine.py ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
for phase in capture reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/affine.py" -- --scene "$CAPTURE/footwear.blend" \
    --endpoints "$CAPTURE/reopened.json" --out-dir "$scratch" --phase "$phase"
done
```

The check preserves point identity through positive scale, shear and reflection. Inverse mapping measures source-frame clearance and support. An inverse-transpose anatomical normal measures signed perpendicular world distance. Reflection reverses face-winding orientation, and shear can change the support of a perpendicular world projection. The driver deliberately exercises a singular map and requires refusal before emitting any clearance rows. The exercised maps are static and the native meshes are sampled.

## Moving projected support

Set `CAPTURE` to the reopened public footwear capture and `MOTION_RUN` to the authored motion output for that capture.

```bash
scratch=$(mktemp -d)
python3 -B sliding_edge.py --poses "$CAPTURE/reopened.json" \
  --model "$MOTION_RUN/authored_model.json" --out "$scratch/sliding.json"
```

The two indexed outsole faces share an edge in the original left shoe at stored ToeFlex 1. The witness trajectories are manufactured exact affine paths over the frozen patch. A synthetic backing closes the extracted patch. The driver compares barycentric clipping with a separate boundary-intersection method. At a handoff, the arriving face owns the time event once even though both closed faces contain the point. Add `--qualify-closed-face-counts` and a separate output path for the intentional failure. The coverage and inconsistent shared-edge tests yield `UNKNOWN`.

## Complete grouped comparator evidence

Use the composed-motion experiment to generate `MARGIN_RUN`, containing `summary.json`, `budgets.json`, `requests.txt` and `results.tsv`. Use the original affine query directory for `AFFINE_DIR` and the same public pose receipt for `CAPTURE`.

```bash
scratch=$(mktemp -d)
python3 -B grouped_evidence.py --public "$(git rev-parse --show-toplevel)" \
  --stage "$MARGIN_RUN/summary.json" --budgets "$MARGIN_RUN/budgets.json" \
  --endpoints "$CAPTURE/reopened.json" --original "$AFFINE_DIR/queries.txt" \
  --queries "$MARGIN_RUN/requests.txt" --results "$MARGIN_RUN/results.tsv" \
  --out "$scratch/census" --fault-tests
```

The summary requires the complete pinned sequence and all 96 group denominators. Each possible or above-target response retains its original source ordinal, row identities, and exact reported numeric strings. The grouped observation distinguishes a reported possible and above-target tolerance from a group with no possible flag. A validated group with no possible flag supports only that observation on this authored comparator run. Missing rows, altered numerical fields or mismatched custody produce an `INCONCLUSIVE` receipt without group evidence. The fault pass exercises the same intake code on each corruption. Raw receipt bytes can vary across authored scene regenerations and timings. Normalized group evidence retains its exact identities.
