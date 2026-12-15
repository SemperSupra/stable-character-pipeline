# Wearable Assembly Foundry · R37

**What changed.** The new distributed-load model met the 5% axial transfer target on six fresh synthetic grid/load cases. A 72-frame native collision test isolated visual opacity from mechanics. A reusable Go package replaces a caller-supplied prior state with validated history. These are research results on synthetic meshes. Human fit, real material calibration and release remain open.

[Experiment owner #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650) · [Frozen design](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7743163712) · [Source #987](https://github.com/SemperSupra/stable-character-pipeline/pull/987) · [Archive index](evidence/index.json)

## Replay the evidence

Use Python 3.12 from this directory. Place the original five ZIPs, still compressed, in a single directory. The filenames are r37-attachment.zip, r37-bend.zip, r37-drape.zip, r37-shear.zip and r37-transfer.zip. The hosted copies have seven-day retention. The evidence index records the immutable source, run and job IDs, provider artifact IDs and SHA-256 digests.

```sh
python3 -B -m unittest discover
python3 -B retrospective.py
python3 -B evidence/verify.py /path/to/archives --html review.html
python3 -OB evidence/verify.py /path/to/archives
```

The verifier checks the original ZIPs, revision, receipt digest and byte-for-byte reconstruction. The report uses the same captures as the numerical replay. It requires a new output filename and opens offline. A different valid rerun can have different bytes. Use the lane replay commands below for new observations. A successful replay confirms consistency. Read the actual tolerances and controls before using it as evidence.

## Architecture review

| Boundary | Failure observed | Implemented correction |
|---|---|---|
| Parameter proposal → native observation | R33 prescribed uniform strain. All six earlier directional corrections missed the target. | `truss.py` solves free in-plane motion under distributed load with a pinned edge. Check force residual and work balance. `cohort.py` freezes the trials. |
| Native simulation → measurement | Summary-only output prevented coordinate replay. One scalar maximum mixed dimensions. | Fresh child per case. Ordered evaluated meshes, raw gravity and solver settings for shear/bend. Independent `gauges.py` checks material skew, angle and displacement separately. The transfer lane retains the R21 aggregate observables. |
| Layer visibility → mechanics | Declaring an active hidden part did not establish its effect. | Dynamic panel over an animated collider in `integration/native.py`. Change visibility and opacity, then disable collision as an independent control. |
| Attachment → clearance | Vertex-only tests missed a face-interior penetration. | `attachment.py` measures signed radial clearance to closed triangles and material anchor error. `integration/drape.py` adds interval bounds for linearly interpolated coordinates. |
| Ordered assembly → history | Unchanged R30 accepted five corrupted predecessors. | `integration/timeline` copies the plan and anchors and advances state only on a valid frame. It reuses R11 surface, anchor, fit and material types. Rejected appends can be corrected and retried. |
| Native results → review | Provider archives expire. Hosted success alone could hide a scientific miss. | `evidence/verify.py` verifies five fixed sets of observations and builds the offline review. Preserve the ZIPs with their digests. |

### Transfer and mode sensitivity

R33 fixed and directional candidates remain 0/6. Inverse mean rest-edge scaling was selected retrospectively from four variants. For fixed mass sum setting 7 and anchor grid 7×9, the truss proposes `k = 0.085 × compliance(grid) / compliance(anchor)`. A single zero-subtracted native anchor at 4 m/s² supplies the comparison slope. Acceptance requires settled zero and excited observations plus ≤5% relative area-strain error. Fresh 9×10 alternating X, 8×11 single Z and 11×9 mirror uniform use loads 2 and 6 m/s².

| Native Blender 5.2.5 | Fixed passes | Truss passes | Worst fixed error | Worst truss error |
|---|---:|---:|---:|---:|
| Fresh grid/load pairs | 0/6 | 6/6 | 31.094% | 1.121% |
| Historical regression | 0/6 | 6/6 | 58.729% | 0.982% |

The proposed multiplier is specific to the tested triangular grids and small axial response. Six triangular groups had zero sensitivity to the shear knob. Five quad groups, including the repeat, changed skew cosine by 0.007288–0.007585. The normalized shear/tension matrix had condition numbers 18.71–20.69 for quads. Rank-deficient triangle results have no finite condition estimate. No physical modulus is inferred.

Use strict exploratory spans of 0.2 mm per displacement and 0.0001 for skew cosine or angle in radians. A stable pair also requires both windows to pass and their means to differ by less than each limit. The early low-damping bend case passed displacement alone and failed angle. All late bend pairs passed. At 48 fps all samples within the matched endpoints are included. These checks do not establish numerical convergence.

### Contact and ordered history

In the prescribed attachment fixture, a lift of 12 mm appeared at frame 25 and a 1 mm face penetration at frame 37. The closest vertex remained 2.96 mm clear. In the separate moving-support experiment the 121-vertex, two-material panel ran with native cloth. All positions were identical across visible, hidden and opacity-sweep trials. Collision off produced first penetration at frame 20 and a 37.085 mm maximum at frame 36. Collision on gave a minimum 6.687 mm gap at frame 43. The 100 mm sphere encloses the polygonal support. The maximum measured radial faceting difference was 1.775 mm.

A fixed barycentric point moves at most the maximum vertex travel in relative coordinates. Over the nearer half of a linear interval, subtract half that travel from the smaller endpoint distance. Recursively subdivide uncertain intervals. The minimum lower bound was 5.200 mm across all 71 intervals. This assumes affine interpolation between saved samples. Blender substeps may follow another path. A nonpositive bound alone does not establish a hit.

Peak absolute edge strain was 20.182%. No admissible material strain limit was supplied. The independent Go test consumes all four raw drapes, maps 1-based Blender frames to zero-based R11 frames, transforms a guide anchor and recomputes strain. Its guide coating is a declared synthetic ledger fixture. The panel and trim have separate material slots and one cloth solver setting. No calibrated heterogeneous elasticity, measured physical mass or two-way tissue coupling is claimed.

### New runs

The [four-lane workflow](../../.github/workflows/wearable-r37-replay.yml) and [moving-support workflow](../../.github/workflows/wearable-r37-drape.yml) show the pinned acquisition, offline Go staging and exact commands. With Blender 5.2.5 on PATH and R21 research at `6eb56666156038edab80d118b171c75558c76b41`, use one new directory per lane.

```sh
python3 -B run.py /path/to/R21/research shear /tmp/new-shear --workers 2
python3 -B replay.py shear /tmp/new-shear > shear.json
```

Substitute bend, transfer or attachment as needed. The explicit `--compatibility` switch on replay accepts only the 4.3.2 pilot. Never mix target and pilot rows. For the Go bridge, supply the R11 module from `4d936d9ef2d3741277ff6d106da099046522579a` and an extracted drape artifact directory to `bash integration/check.sh`. The script expects five historical false accepts, then runs the corrected package and vet. The original source stays unchanged.

## Next decision

Qualify an admitted moving surface with persistent face IDs, physical clock and source-bound anchors. Start with one garment region, vary the support motion, and inject detached and penetrating examples. Measure an independent material limit before judging strain. Until that evidence exists, keep separate holds on fitting, force calibration, visual review and acceptance. Revert this additive candidate by excluding the draft branch. No earlier experiment or production source was modified.
