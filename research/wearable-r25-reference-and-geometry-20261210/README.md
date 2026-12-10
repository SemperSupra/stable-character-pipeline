# R25 precision reference and contact geometry

These controls use original public geometry and run locally on CPU. Keep generated geometry, comparison rows and timing receipts in scratch. The [R25 DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7586204347) records the source identities, measurements and limits. [R24](../wearable-r24-measurement-and-adoption-20261210/README.md) provides the prior coupon and CPU contact results.

## Independent axial precision reference

```bash
python3 -B axial_reference.py --out /path/to/scratch/axial-reference.json
```

The clamped seven-edge chain carries equal fixed nodal loads. In dimensionless stiffness multiplier `s`, mean axial strain is `epsilon0/s` and its derivative at `s=1` is `-epsilon0`. A symmetric difference of half-width `h` has slope `-epsilon0/(1-h*h)`. The program checks local force balance and the central difference in exact rational arithmetic before simulating one round-to-nearest binary32 coordinate write. The shared clamped endpoint cancels between perturbations, and the remaining storage bound uses the two bottom-endpoint rounding intervals.

The three views use the same equilibrium, once at the original world origin, once with a 1 m translation, and once with that translation and a fixed lower-rest datum subtracted before storage. The scalar axial model omits transverse and dynamic degrees of freedom. Its sensitivity scale is declared and its controls establish how truncation and coordinate storage interact for that model. The observed R24 Blender cloth convergence remains unresolved.

## Contact distance convention

The [R20 Tight Inclusion comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison) tests minimum separation per coordinate. An endpoint bound or motion bound in Euclidean norm also bounds each coordinate. Conservative possible-contact flags can include geometrically separated pairs.

An independent stationary control used the origin as the query vertex and `(d,d,0)`, `(d+0.15,d,1)`, `(d,d+0.15,-1)` as the face. With minimum separation `0.1`, requested tolerance `1e-8`, and iteration limit `1000`, `d=0.075` gave possible contact at time zero with minimum Euclidean distance `0.106066`. The `d=0.125` control cleared. Both ended at the requested tolerance. This checks the distance convention of the pinned probe directly.

## CPU refit after spatial reorganization

Reproduce the R19 `clock-third-positions.json` input following the [R20 contact replay](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). Its SHA-256 is `887df00d010a6f387c12334140d946453b78e238e2586a99e1a72dac94b4f6c4`. From this directory in a Git clone containing R24, use Bash, Python 3, a C++17 compiler and Linux `taskset`.

```bash
scratch=$(mktemp -d)
cp bvh_refit/{run.sh,refit_study.cpp,summarize.py} "$scratch/"
ln -s "$(git rev-parse --show-toplevel)" "$scratch/public"
R24_RAW=/path/to/clock-third-positions.json R25_CPU=6 bash "$scratch/run.sh" capture
```

Choose an available logical CPU. The runner stages the pinned R24 inputs and filter kernels from Git. It removes the original C++ entry point in scratch and reuses the filter, padding, tree and candidate-ordering code. Sixteen spaced tiles provide a coherent control and two rearrangements of stable primitive IDs at the second measured interval. The tests compare four strategies against the same candidate census. The independent Python audit maps relocated primitive IDs back to physical slots and verifies the exact per-group sets across layouts.

The timing covers sweeping, build or refit, padding, traversal and candidate ordering for four intervals and three margins over 15 trials. It excludes Blender, fixture construction and the narrow phase. The rearranged primitives use disconnected indexed copies. Transfer to sewn or deforming production meshes and a policy for detecting when to rebuild remain open.

## Blender rigid arc and continuous contact

Use Blender 5.2.5 build `5f2fd03c4701` and the [pinned R20 comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison). Set `BLENDER` and `PROBE` to their executables. The runner verifies the probe SHA-256 `470a46f5bb72d3e13286f704b16fa17ff8f6640e011b85763e62f15984635781` before sending any queries.

```bash
scratch=$(mktemp -d)
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python rigid_arc.py -- --probe "$PROBE" --out "$scratch" --label capture
```

Add `--qualify-chord` to the final argument group and use a separate label to reproduce the unexpanded chord failure. The run writes its receipts and then exits 12.

The fixture rotates around its local y-axis at constant angular speed for one second. Analytic contact and tangency come from the circle and the overlapping projected supports. Blender separately evaluates all nine indexed poses with its dependency graph. Exact radical intervals enclose the ideal sample positions and bound the observed binary32 endpoint differences. For a chord of duration `dt`, the ideal trajectory deviates by at most `R * omega^2 * dt^2 / 8`. The runner rounds the sum of that bound and the endpoint guard upward for the comparator. A missing bound gives `UNKNOWN` without issuing a contact query. The experiment covers the authored analytic circle between samples. Continuous native cloth and unobserved between-key simulator geometry remain `UNKNOWN`.
