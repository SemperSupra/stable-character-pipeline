# Public footwear integration rehearsal

Run this original, two-foot synthetic fixture on CPU from this directory. The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7587005077) records the first failure, exact results and limits. Keep generated geometry, Blender scenes, query text and receipts in a Linux scratch directory with at least 512 MiB available.

## Capture and verify evaluated geometry

Set `BLENDER` to Blender 5.2.5 build `5f2fd03c4701`. The writer creates the meshes and animation. A separate process reopens the scene and checks local and world readbacks and ordered point-domain IDs.

```bash
repo=$(git rev-parse --show-toplevel)
scratch=$(mktemp -d)
for phase in write reopen; do
  "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python footwear.py -- --phase "$phase" --out-dir "$scratch"
done
cmp "$scratch/before.json" "$scratch/reopened.json"
python3 -B audit_footwear.py --receipt "$scratch/reopened.json" \
  --compare "$scratch/before.json" --negative-controls --out "$scratch/geometry-audit.json"
```

Each side has a supported plantar witness per tick across stance and transition. Samples are integers and half frames on the same saved Action clock. Compare the same-scene receipts with `cmp`. Newly authored scene files can have different file hashes despite identical geometry and provenance fields. The remap receipt exercises reordered points, source-ID restoration and stale face-index usage. The independent audit checks the sampled witnesses in exact rational arithmetic and rejects mutated coverage, correspondence and support.

## Compare swept CPU candidate sets

```bash
revision=8ce1a98d280a7fda407ea833f575e7e8fbf4fa52
git -C "$repo" cat-file -e "$revision^{commit}" 2>/dev/null ||
  git -C "$repo" fetch --no-tags origin "$revision"
mkdir "$scratch/broadphase"
cp broadphase/{run.sh,footwear.cpp,geometry.py} "$scratch/broadphase/"
ln -s "$repo" "$scratch/broadphase/public"
FOOTWEAR_CPU=6 bash "$scratch/broadphase/run.sh" "$scratch/reopened.json" capture
```

Choose an available logical CPU. The Linux runner uses Bash, Git, Python 3, a C++17 compiler and `taskset`. It extracts the existing swept kernels at their pinned public Git blob. The candidate file covers both feet, both vertex–face directions and edge–edge pairs for each consecutive sample window at 0 and 2 mm. The independent Cartesian oracle verifies exact IDs. Timing includes sweep, build or refit, padding, traversal and output ordering. Stale bounds are a negative control outside that timing.

## Audit the complete affine comparator census

Set `PROBE` to the [pinned R20 comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). The driver verifies its SHA-256, binds the component receipts to the exact pose and candidate bytes, and queries every Cartesian pair on the eight sampled intervals. Pass the independently retained before-save file with `--before` to verify separate retained bytes, the original source-ID order and a regenerated geometry audit. Existing invocations without that option use digest-only receipt binding. It checks row IDs, tolerances, sampled touch retention, and possible flags outside nominal and numerically padded bounds. Add `--qualify-nominal-pruning` to qualify nominal-pruning parity for this fixture.

```bash
python3 -B audit_affine.py --poses "$scratch/reopened.json" \
  --before "$scratch/before.json" \
  --candidate-ids "$scratch/broadphase/capture-candidate-ids.tsv" \
  --geometry-receipt "$scratch/geometry-audit.json" \
  --broadphase-receipt "$scratch/broadphase/capture-summary.json" \
  --probe "$PROBE" --out "$scratch/affine"
```

The receipts distinguish projected sampled witnesses, affine comparisons between endpoints, and unqualified continuous motion. Sampled integer and half-frame agreement cannot establish a full motion-error bound for actual native footwear. Anatomical fit, material behavior, and protected integration acceptance remain outside this fixture.
