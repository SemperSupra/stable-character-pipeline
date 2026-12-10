# R26 evaluated measurement and contact controls

All geometry is original and synthetic. Run these controls on CPU and keep generated meshes and receipts in scratch. The [R26 DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7586583418) contains the observations, negative controls and unresolved limits. Run commands from this directory. Set `BLENDER` to Blender 5.2.5 build `5f2fd03c4701`.

## Evaluated coordinate measurement

The fixed ±5% experiments use the exact axial reference from [R25](../wearable-r25-reference-and-geometry-20261210/README.md#independent-axial-precision-reference). The driver verifies its Git blob. Store the generated scene in scratch and reopen it in a fresh Blender process.

```bash
scratch=$(mktemp -d)
cp evaluated_axial.py ../wearable-r25-reference-and-geometry-20261210/axial_reference.py "$scratch/"
for phase in write reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$scratch/evaluated_axial.py" -- --phase "$phase" --out-dir "$scratch"
done
cmp "$scratch/before.json" "$scratch/reopened.json"
```

The assay compares original storage, world-first storage and rebasing before and after the first write. It records both evaluated mesh-local coordinates and the world transform. A translated Blender scene can erase a measured difference in the derived world gauge even while the local mesh retains it. The saved scene digest can vary across independent scene creations. Compare the same scene within each write and reopen pair. The assay controls observation precision in a static chain. Native cloth convergence and material transfer stay open.

## Bounded contact scheduling

Set `PROBE` to the [pinned R20 comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). The driver verifies the comparator checksum and the exact R25 source that constructs the evaluated poses and analytic envelope.

```bash
scratch=$(mktemp -d)
cp ../wearable-r25-reference-and-geometry-20261210/rigid_arc.py "$scratch/"
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python adaptive_arc.py -- --r25 "$scratch/rigid_arc.py" \
  --probe "$PROBE" --out "$scratch" --label capture
```

Uniform coverage queries eight subintervals. Adaptive coverage checks the widest outstanding interval first, breaking ties by its left endpoint. It records finalized and pending intervals as an exact partition and abstains if any fraction remains uncertified. Add `--qualify-exhaustion-as-clear` and a separate label to reproduce the deliberate exit 12 after four false clears. These certificates cover the authored rigid circle and samples. Native continuous cloth remains `UNKNOWN`.

## Connected-mesh broad phase

```bash
scratch=$(mktemp -d)
cp connected_bvh/{run.sh,connected.cpp,verify.py} "$scratch/"
ln -s "$(git rev-parse --show-toplevel)" "$scratch/public"
R26_CPU=6 bash "$scratch/run.sh" capture
```

Choose an available logical CPU. The Linux runner uses Bash, Git, Python 3, a C++17 compiler and `taskset`. It extracts the existing exact swept-bound kernels from Git. The tool generates two indexed sheets with shared-edge adjacency, and verifies stable index order, exact candidate lists, and independently recomputed witness pairs. It compares rebuild and refit with ordered Cartesian output over five windows and three margins. The stale-tree control is audited outside the timing path.

The adverse fixture strongly shears connected bands and creates a dense candidate output. Timing includes candidate ordering and excludes fixture generation, audit, and narrow-phase contact. The distortion is deliberately larger than a sewn garment acceptance workload. It gives a counterexample to a universal rebuild trigger inferred from the disconnected R25 fixture.

## Evaluated source correspondence

The capture reads the dependency graph and the evaluated point-domain source ID layer. The Go probe imports the exact anatomy boundary consumer from [draft #955](https://github.com/SemperSupra/stable-character-pipeline/pull/955). The consumer's digest binds face indices, order and regions. The probe checks ordered source IDs separately and reports the old consumer's anchor under `Anchor` for the diagnostic comparison. The exercise requires the approved source-ID map to be available and survive evaluation. Authentication of whoever supplied the map stays outside the fixture.

```bash
repo=$(git rev-parse --show-toplevel)
pin=4d936d9ef2d3741277ff6d106da099046522579a
rel=research/garment-anatomy-boundary-r11-20261210
scratch=$(mktemp -d)
# If the pinned commit is missing locally, fetch refs/pull/955/head from the public origin.
mkdir "$scratch/boundary"
git -C "$repo" show "$pin:$rel/boundary/boundary.go" > "$scratch/boundary/boundary.go"
git -C "$repo" show "$pin:$rel/go.mod" > "$scratch/go.mod"
test "$(git hash-object "$scratch/boundary/boundary.go")" = e6b71a3997a3d6027061a28e71033b9f50ecb817
test "$(git hash-object "$scratch/go.mod")" = 9f3eae588597ce8167b1a0d7e3ca9c70d2a276a7
cp correspondence/compare_correspondence.go "$scratch/"
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python correspondence/capture_correspondence.py -- --out "$scratch/poses.json"
(cd "$scratch" && GOTOOLCHAIN=local GOPROXY=off go build -o compare ./compare_correspondence.go)
"$scratch/compare" -in "$scratch/poses.json" > "$scratch/receipt.json"
```

Use Go 1.23 or later. Add `-qualify-topology-only` to reproduce the deliberate exit 1. The output shows why a face-order negative and a point-order negative need separate signatures and why benign deformation should retain source IDs.
