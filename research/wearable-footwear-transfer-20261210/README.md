# Footwear support and motion through transfer

The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7594656181) records exact receipts and the scope of each result. Use the existing [footwear rehearsal](../wearable-footwear-rehearsal-20261210/README.md), [motion bounds](../wearable-footwear-motion-bounds-20261210/README.md) and [support evidence](../wearable-footwear-support-evidence-20261210/README.md) for the frozen inputs. Keep generated geometry, query streams and receipts in local scratch.

## Affine triangle motion and gap roots

```bash
scratch=$(mktemp -d)
python3 -B affine_triangle_gap.py --out "$scratch/roots.json"
```

The declared projected triangle has a moving width `w(t)` with fixed origin and depth. Its two other vertices have affine heights. For a fixed projected witness `(x,y)` with affine height `z(t)`, the signed-height numerator is `w(t) [z(t) - y c(t)] - x b(t)`, where `b(t)` and `c(t)` are the moving vertex heights. Positive width and whole-interval closed-face support are checked analytically before solving. The implementation uses exact rational roots for the admitted cases and checks gap heights independently using the world-plane normal.

In one fixture, the two positive endpoint gaps enclose two crossings at normalized times 1/4 and 3/4. The interior height falls below the supported plane although endpoint linear interpolation stays positive. The experiment also checks a tangency, both domain endpoints, and a single owner at the half-open knot. It abstains for a lost projection, missing support, a zero plateau and roots outside the rational isolation scope. Add `--qualify-endpoint-signs` and an unused output path to reproduce the deliberate exit-1 failure.

## Two-dimensional support uncertainty

Set `CAPTURE` to the reopened public footwear capture and `MOTION_RUN` to its authored motion output. Stage the exact earlier support code from Git if the checkout changes those files.

```bash
scratch=$(mktemp -d)
cp footprint.py ../wearable-footwear-support-evidence-20261210/{sliding_edge.py,endpoint_identity.py} "$scratch/"
python3 -B "$scratch/footprint.py" --poses "$CAPTURE/reopened.json" \
  --model "$MOTION_RUN/authored_model.json" --out "$scratch/footprint.json"
```

The two indexed left outsole faces and their fixed ToeFlex pose are the same as the prior moving-support control. For each footprint rectangle, the driver clips to both closed projected faces, verifies total area coverage and shared-edge coordinates, and evaluates the signed-height extrema on the clipped polygons. A separate vertex and edge-intersection enumeration checks the clipping. Point and plane height bounds are each 1 µm. A reachable neighboring face can overturn nominal-face clearance, and lost area forces an unresolved result. Add `--qualify-nominal` and an unused output path for the intentional failure.

## Evaluated attachment and shape motion

Use verified Blender 5.2.5 build `5f2fd03c4701`. Copy the original footwear source alongside the driver. Each phase runs in a separate Blender process.

```bash
scratch=$(mktemp -d)
cp attachment_shape.py ../wearable-footwear-rehearsal-20261210/footwear.py "$scratch/"
for phase in write reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/attachment_shape.py" -- --phase "$phase" --out-dir "$scratch"
done
cmp "$scratch/write.json" "$scratch/reopen.json"
```

The original left skin and shoe share a keyed diagonal attachment scale. The test samples the real ToeFlex Action and independently freezes one factor for each control case. The declared linear factors give world chord departure `-t(1-t) ΔA Δp` at normalized time `t`. The finite evaluated samples and storage precision residuals are recorded independently of the analytic model. Reauthoring can change saved-file serialization hashes. The write and reopen receipts must agree byte-for-byte for the same saved files.

## Axis-specific swept culling

Set `CAPTURE` and `MOTION_RUN` to the same public scene and authored motion receipts. Set `AFFINE_DIR` to the rehearsal's complete nominal affine query and result directory, and `MARGIN_RUN` to the composed scalar-motion run from the earlier experiment. Set `PROBE` to the pinned public executable.

```bash
scratch=$(mktemp -d)
cp axis_culling.py ../wearable-footwear-support-evidence-20261210/endpoint_identity.py "$scratch/"
python3 -B "$scratch/axis_culling.py" --public "$(git rev-parse --show-toplevel)" \
  --geometry "$CAPTURE/reopened.json" --model "$MOTION_RUN/authored_model.json" \
  --motion "$MOTION_RUN/motion.json" --queries "$AFFINE_DIR/queries.txt" \
  --oracle "$AFFINE_DIR/results.tsv" --scalar "$MARGIN_RUN/results.tsv" \
  --probe "$PROBE" --out "$scratch/census"
```

The evaluated-query endpoints are compared with the exact authored path per component, then the two surface allowances are summed on each axis. A nonzero lateral endpoint discrepancy refutes the pure-Z allowance for this capture even though the fixture's local shape motion runs in Z. Add `--qualify-pure-z` and a new output directory to reproduce that refusal. The full frozen census compares exact indexed bounds with an independent outward-rounded calculation from raw query points. Strict disjointness along an axis is a necessary-condition cull on this authored path. Separate stationary vertex–face and edge–edge controls compare a too-small motion allowance with the sum and show why the corresponding scalar margin can report extra possibles.
