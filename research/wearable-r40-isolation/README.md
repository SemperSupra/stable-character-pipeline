# R40 · Sleeve load isolation and clearance redistribution

**Keep the revised panel for research. Hold adoption.** On the fine regular sleeve with all loads active, moving some existing clearance toward the expansion band removed sampled overlap. Peak absolute hoop change fell from 374.11% to 20.06% at Q12 and from 438.38% to 31.98% at Q24. Large sensitivity remains. Only 11 of the 21 predeclared revised-panel comparisons passed, including just two of seven under all loads.

[Experiment owner #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650) · [draft #990](https://github.com/SemperSupra/stable-character-pipeline/pull/990) · [reusable decisions](LESSONS.md) · [prior series](../wearable-r39-refinement/README.md)

## Architecture and evidence

[Plan](factors.py) → [capture](native.py) → [raw geometry replay](audit.py) → [independent onset measurements](diagnostic/README.md) → [decision](evidence/decision.py). Each stage has its own output. The review reads these records without running a solver. Invalid settings or incomplete clocks stop replay. Numerically poor results remain visible.

| Experiment | Frozen code | Public CPU run | Jobs | Cases |
|---|---|---|---:|---:|
| [Eight load combinations](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7750655907) | `8f4c1b5255121a9de71a645204329618d76dfdc5` | [49653631964](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49653631964) | 16 | 80 |
| [Revised regular cut](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7750794138) | `9d6f9c0482b0155c9997a1d5103efaf15bab7b37` | [49654645436](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49654645436) | 6 | 18 |
| [Supplementary controls](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7750917669) | `a04497b2c9e4c368894c94f4f207c94bc1e89e81` | [49655564395](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49655564395) | 5 | 5 |

The branch workflow advanced from one matrix to the next. Use each push revision for the corresponding workflow. All 27 jobs succeeded with Blender 5.2.5 build 5f2fd03c4701. Each process captured 72 frames at 24 fps. [Primary index](evidence/index.json) and [control index](evidence/probe-index.json) bind provider job, artifact, SHA-256, source, expiration and capture-process resource measurements. The provider retains the ZIPs for seven days. The reproducibility package retains the original bytes. The local 4.3.2 compatibility pilots do not contribute to any count.

## Isolating the failure

Three bits switch gravity, station-4 radial expansion and joint support/rim rotation in that order. Compare each input while holding the other two fixed within a cut, mesh and quality. Q12 uses the compensated pin command. Q24 uses direct motion. A cross-quality edge compares those configurations together. Subdivision levels M1, M2 and M3 have 264, 1,008 and 2,232 vertices.

- Expansion raised peak absolute hoop change in **40/40** matched pairs, by 9.83–499.38 percentage points. Gravity raised it in 15/40 and rotation in 23/40. Effects vary by cell. Runs are deterministic controls with no population uncertainty estimate.
- 73/80 passed the sampled geometry screen. All seven misses were M3 regular/profile with expansion on. Expansion alone produced the first negative sampled gap at frame 59 for both qualities. On 111, inward faces first appeared at frames 56 and 21 and vertex overlap at 61 and 27 respectively. Three other cases showed inward faces despite a positive gap and successful rim tracking.
- All ten 111 repeats reproduced the R39 raw frame payload after the identity header **byte for byte**, including evaluated diagonals. The [independent review](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7750831582) used the first observed frame as rest and agreed on peak hoop change at every sampled frame within 0.000245 percentage points. It reclassified clearance and tracking from archived samples. Our separate replay recomputed those fields from geometry.

## Testing a correction

The regular cut starts with 6 mm of apothem clearance at each station. The revised cut uses **6, 5, 5, 7.5, 9, 7.5, 5, 5, 5, 5, 6 mm**. The design keeps the 66 mm sum, both ends and the 4–9 mm bounds. It moves 6 mm of the budget, with 3 mm at the peak and 1.5 mm on each neighbor. The rest area changes by −0.0273%. Mass is recomputed at the original nominal total per area. This is a targeted intervention after observing the challenge. Other shapes and expansion locations require independent tests.

| Fine regular sleeve | Original peak hoop | Revised peak hoop | Original minimum gap | Revised minimum gap |
|---|---:|---:|---:|---:|
| Expansion only, Q12 | 388.24% | 16.19% | −60.603 mm | +2.568 mm |
| Expansion only, Q24 | 508.36% | 19.41% | −41.684 mm | +2.307 mm |
| All loads, Q12 | 374.11% | 20.06% | −39.489 mm | +2.543 mm |
| All loads, Q24 | 438.38% | 31.98% | −61.747 mm | +2.391 mm |

All 18 revised cases maintained minimum sampled face gap >0.001 mm and maximum tracking error <10 µm. None showed inward normals. The 21 edges compare adjacent meshes at fixed quality and the two configurations at fixed mesh for each of 000, 010 and 111. Both ends must be eligible. Absolute differences must be ≤5 percentage points for peak hoop and ≤0.5 mm for the minimum gap. Results were 6/7, 3/7 and 2/7 respectively. All ten failures exceeded the hoop tolerance. The largest difference was 16.63 points for 010 at Q24 between M1 and M2. [Decision and differences](evidence/decision.json) · [first sampled events](evidence/diagnostics.json).

## Does the choice of strain metric explain the disagreement?

In a post hoc [scale check](evidence/spans.json), hold the original thresholds and 21 pairs fixed. A span connects the same original circumferential endpoints after subdivision. It measures the chord between those endpoints. A local edge measures adjacent vertices at the current resolution. The 95th percentile summarizes the edge population inside each frame.

| Metric | Pairs inside the peak and gap tolerances | Pairs exceeding 5 points at some matched frame |
|---|---:|---:|
| Peak absolute local edge change, original decision | 11/21 | 17/21 |
| Maximum absolute original-endpoint chord change | 5/21 | 19/21 |
| Maximum of per-frame 95th percentiles | 21/21 | 0/21 |

The worst chord comparison differs by 36.09 points between M1 and M2 for expansion-only Q12. It first exceeds five at frame 4. A percentile would hide the very localized failures under investigation. Chord shortening can reflect bending. Keep the original decision, retain all three observables and examine both chord length and the sum of segment lengths along the same material path.

## Additional controls and limits

[Five controls](evidence/probes.json) are separate from the 98 qualification cases. On 000, turning off cloth collision left nonzero motion at frame 2 in all three pairs. First byte differences appeared at frame 3 for regular M1 Q12 and at frame 2 for full M2 Q12 and regular M3 Q24. All three disabled runs entered the support. A contact-free run can have a smaller peak and worse geometry. The source of unloaded drift remains open.

With rotation disabled, both command paths are zero for 010. The 011 moving controls distinguish them. Swapping the rim commands on M3 raised Q12 tracking error from 0.528 to 68.891 µm and Q24 from 0.016 to 34.447 µm. Reject both swapped runs as movement matches. No solver-only inference follows.

[Contact force reference](contact/README.md), [measured knit history and synthetic preload](history/README.md) and [the four R39 onset checks](diagnostic/README.md) have separate [results](evidence/controls.json). No measured coupon parameter enters the sleeve solver. A radially inward normal is a fold warning. It cannot establish intrinsic element inversion. The gap uses the axisymmetric reference profile at sampled times. Neither continuous clearance nor physical fabric limits, anatomical fit, manufacturing or release are certified.

## Reproduce

From this directory with Python 3.12 and no third-party packages, set EVIDENCE to a directory with the 27 R40 archives and seven unchanged R39 archives. The latter are r39-knit and the ordinary and direct forms of regular-profile, full-adaptive and refine. Keep all ZIPs intact. Use the linked manifests to verify downloaded bytes.

```sh
python3 -B -m unittest discover
python3 -OB -m unittest discover
python3 -B evidence/verify.py "$EVIDENCE" --workers 4 --html review.html
python3 -OB evidence/verify.py "$EVIDENCE" --workers 4
python3 -B evidence/probes.py "$EVIDENCE"
python3 -OB evidence/probes.py "$EVIDENCE"
python3 -B evidence/spans.py "$EVIDENCE"
```

The two replay commands check all standard records, ten R39 repeats, independent events and auxiliary controls. The probe commands check five supplementary pairs. Treat a disagreement as evidence. Preserve the environment, first mismatch and original archives. Reverting the additive research branch removes this experiment without changing defaults.
