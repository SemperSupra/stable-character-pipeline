# Wearable Assembly Foundry · R39

**Hold automated cut selection for physical transfer.** All nine shape–cut combinations failed at least one numerical sensitivity check at the third expansion site. R38's two-motion fit remains a useful regression case. The results here narrow its scope. They do not retest or overturn its observations at the two original sites.

[Owner #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650) · [Draft #989](https://github.com/SemperSupra/stable-character-pipeline/pull/989) · [Decision JSON](evidence/decision.json) · [Archive index](evidence/index.json) · [Reusable findings](LESSONS.md)

## Architecture

1. **Declare rest geometry and controls.** [grid.py](grid.py) subdivides the R38 trapezoids in place without projecting new vertices onto a circle. All nine cuts preserve their original vertices and rest area. One ring remains pinned, gravity is unchanged, and the same two radial pulses occur at ring 4. Every case has 72 samples at 24 fps. Quality changes the internal solver setting. No new frame-rate claim is made.
2. **Capture the actual build.** [native.py](native.py) uses a fresh Blender process per case. The measured 5.2.5 build reports `5f2fd03c4701`. Every raw file contains a JSON header followed by little-endian frame IDs, 720 support positions, all sleeve positions and one diagonal choice per ordered quad. Float32 packing checks lossless round-trip and rejects unrecognized triangulations. The vertex mass property, limits, setting, time scale, forces, pins, collision settings and evaluated topology remain bound to the case.
3. **Measure separately.** [measure.py](measure.py) checks the source, pose, clock, rim, units and vertex census and uses the R38 piecewise radial face oracle. It retains signed gap, witness, tracking, axial motion, edge strain, peak of frame-wise 95th percentiles and lengths over the original coarse edge spans. The latter spans are straight chords and need not equal the sum of refined edges.
4. **Gate the comparison.** [decision.py](evidence/decision.py) retains rejected outcomes. The fixed engineering screen requires rotating rim error below 10 µm, sampled gap above 1 µm and differences no larger than 5 percentage points in peak absolute hoop strain and 0.5 mm in minimum gap. These tolerances were selected for this research comparison. They are neither physical textile limits nor proof of numerical convergence. The stability list requires both mesh comparisons and both solver comparisons for each cut.
5. **Keep the reference experiments separate.** [Measured knit cycles](coupon/README.md), [guided seam mechanics](sewn/README.md) and [time-aligned shank transport](motion/README.md) have distinct inputs and validation targets. The native sleeve still starts from a preformed shell. No swatch force, seam preload or walking acceleration was silently inserted into the solver.

## What changed the fitting decision

The original 1/quality angular correction failed tracking in all 19 quality-24 trials. Changing only to direct commands at 24 passed all 19 with worst error below 0.019 µm. Two direct cases still overlapped. Keep the empirically tested compensation at 12 and 48 for these fixtures only. At 24 use the direct control and still check each measured frame. The experiments do not establish the solver's internal cause.

| Comparison at matched total mass per area | Eligible | Passed | Finding |
|---|---:|---:|---|
| 264 → 1,008 vertices | 17/18 | 2/18 | Only regular shape-based and full uniform at quality 12 passed. |
| Quality 12 → 24 | 17/18 | 3/18 | Only regular two-motion, full shape-based and full two-motion on the coarse mesh passed. |
| All four tests per cut | 9 combinations tested | 0/9 | No automatic choice survives both axes. |

One 1,008-vertex slim two-motion case at quality 24 failed the gap check. It appears in both comparison counts. At quality 12 on the regular geometry, the lowest measured peak changed from shape-based (44.39%) on 264 vertices to uniform (45.93%) on 1,008. The full shape-based cut ranked first at all four settings, yet its peak varied from 16.11% to 32.49%. Rank consistency alone is insufficient.

### Mass accounting

Blender's recorded property describes mass per vertex. The numerical reference is 0.01 × 264 divided by the original regular uniform surface area, approximately 30.223 in nominal mass units per m². This is an artificial regression load. For N vertices and P pins on area A, the matched-total setting is ρA/N. The matched-active setting is ρ(240/264)A/(N−P). The active quantity is a proxy that counts unpinned vertices. Neither formula measures the actual internal mass matrix or local mass density.

For regular uniform, 264 → 1,008 changes 0.01 to 0.00261905 at constant total loading, or 0.0025 at constant active loading. Keeping total loading increases nominal active loading by 4.76% as the pinned fraction changes. Switching these conventions changed the regular two-motion peak by 22.52 percentage points on the refined mesh. Both conventions and the unchanged-setting negative controls remain recorded.

### Fine mesh failure isolation

All rows below use the 2,232-vertex regular uniform cut and a tracking command that passed. Negative gaps refer to the idealized radial envelope at the saved samples. The solver became unreliable. Very large strains quantify the failure and cannot represent a real fabric response.

| Quality / contact iterations | Mass convention | First overlap frame | Minimum gap, mm |
|---|---|---:|---:|
| 12 / 5 | Total | 61 | −39.49 |
| 24 / 5 | Total | 27 | −61.75 |
| 48 / 5 | Total | 54 | −23.56 |
| 12 / 10 | Total | 57 | −43.07 |
| 48 / 10 | Total | 58 | −16.20 |
| 12 / 5 | Active | 63 | −40.22 |
| 12 / 5 | Fixed setting 0.01 | None | +2.10 |

The last row increased nominal total mass by 8.45×. Increasing contact iterations alone worsened the overlap at quality 12, while combining more steps and contacts reduced the magnitude without eliminating the failure. No cause has been isolated sufficiently to rescale material properties.

## Reproduce the results

Use Python 3.12 from this directory. Standard library only for offline verification. Extract only the outer evidence ZIP. Its root contains the 26 R39 provider ZIPs, the R38 match-full archive, and a byte-pinned copy of the original public motion producer as produce.py.txt. The motion replay evaluates only the exact pinned source. The use of published numerical data follows [the coupon attribution](coupon/README.md).

```sh
python3 -B -m unittest discover
python3 -OB -m unittest discover
python3 -B evidence/verify.py /path/to/evidence --html review.html
python3 -OB evidence/verify.py /path/to/evidence
```

The optional report requires a fresh filename. Use `--workers 1` on a constrained host. Each ZIP is checked against its SHA-256 before extraction. Source revision, original receipt, raw records, decision, knit results, seam outputs and motion controls are independently reconstructed. Expected decision SHA-256 is `8164a9a3e881d4d840bf8748250722a3cce234678d4bac482357228345282f57`. A new solve can have different bytes.

| Experiment | Frozen source | Public CPU run |
|---|---|---|
| Published data | [04309b86](https://github.com/SemperSupra/stable-character-pipeline/commit/04309b8689b5a8b66d13d13a45997d471f6d4e61) | [Acquisition and digest checks](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49634746224) |
| [Initial 67](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7748144139) | [44ea3028](https://github.com/SemperSupra/stable-character-pipeline/commit/44ea302888d02210c8e87721b59b5f7dbb80755b) | [Mass, mesh and solver](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49635599059) |
| [Corrective 19](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7748306432) | [7616e291](https://github.com/SemperSupra/stable-character-pipeline/commit/7616e291a259ff7dd2b5fd07a26449e8be079a63) | [Quality 24 direct](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49636183528) |
| [Diagnostics 5](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7748355394) | [66930500](https://github.com/SemperSupra/stable-character-pipeline/commit/66930500609682ce1a67bf03e98173e6d55ce0bc) | [Fine mesh controls](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49636554057) |

The [workflow](../../.github/workflows/wearable-r39-refinement.yml) shows the current diagnostic matrix, pinned acquisition and exact CLI. Use its historical revisions above for earlier matrices. All lanes are accepted by the current runner, for example `python3 -B simulate.py /path/to/R21/research direct-regular-profile /tmp/new-raw` followed by `python3 -B measure.py direct-regular-profile /tmp/new-raw`. Compatibility builds stay outside the decision.

## Next controlled experiment

Hold topology, mass, clock and anchors fixed. First replay at the same density with motion off, with axial gravity alone, then with radial expansion and rotation added separately. Track first distorted element, local energy and contact residuals before global failure. Compare with an independent membrane/contact calculation at the same material reference. Keep original high-strain failures in the regression set. Delay physical parameter transfer until the solver response, area-density distribution, directional coupon and sewn rest state have independent support. Human motion admission remains separate.
