# R39 · Decisions that must survive a new session

The decision applies to a synthetic leg and ring-4 expansion. [R38](../wearable-r38-sleeve/LESSONS.md) carries the earlier tests. Preserve the counterexamples below when changing any boundary.

| Decision | Counterexample to retain | Executable check | Evidence needed to change it |
|---|---|---|---|
| Derive mass from rest area and state which vertices count. | A fixed 0.01 setting at 2,232 vertices cleared the support but multiplied total mass by 8.45. Matching active mass changed some peaks by over 20 percentage points. | [Mass and topology tests](test_grid.py) | Measured local weights, pin treatment and solver mass distribution. |
| Measure attachment after each solver change. | Quality 24 failed 19/19 with the angular compensation and passed 19/19 with direct rotation. Two direct trials still overlapped. | [Observed tracking](measure.py) and [strict gate tests](evidence/test_decision.py) | Repeat with the actual clock, transforms and build. Never hard-code this outcome for a new quality level. |
| Treat numerical sensitivity as a prerequisite to fitting. | The regular cut ranking switched as the mesh changed. The full cut winner remained the same while peak strain doubled. | [Decision](evidence/decision.py) and [record](evidence/decision.json) | A predeclared equivalence test over independent mesh and solver changes with a common reference. |
| Keep seam reference coordinates in the assembly. | Six tied flat patterns stored energy where the coincident preformed controls did not. A bilateral tie can carry either sign. | [Seam derivative and equilibrium tests](sewn/test_seam.py) | Directional loading, slip, unilateral thread behavior and independently measured sewn deformation. |
| Index observations by physical time and material identity. | Matching frame numbers caused up to 1.278 m of error. Linear midpoint interpolation still missed by 18.606 mm on the authored shank. | [Clock and attachment tests](motion/test_bridge.py) | Source timestamps, evaluated transforms or separately verified interpolation, plus correspondence and independent motion rights. |
| Retain loading history and evaluate force and work separately. | Branch-specific interpolation reduced force error yet overpredicted the sliding specimen's interior loop work by 11.42%. | [Cycle separation and work tests](coupon/test_cyclic.py) | New specimens, unseen amplitudes, loading rates, independent material axes and solver-to-coupon agreement. |
| Keep data inconsistencies explicit. | Four WE16/WE17 direction records miss the cross-table closure screen. Equal-time pairs at the same displacement contribute zero work while velocity remains undefined. | [Table screen](coupon/closure.py) and [input validation](coupon/cyclic.py) | Reconciled source definitions or raw records. Preserve the originals and avoid inferring new labels. |

## Continuing the work

Start from [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650) and the immutable [archive index](evidence/index.json). Verify before reuse. When an observation changes, preserve both revisions, the failed test and the settings that caused the change. Update the scope of any downstream fitting decision. The current stability lists are empty for all three shapes. Keep automated physical fit unqualified.
