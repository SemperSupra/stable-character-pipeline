# R40 · What to keep and what to challenge

[Prior decisions](../wearable-r39-refinement/LESSONS.md) remain in scope. Every item below is bounded to its named fixture. Preserve raw controls when proposing a change.

| Retain | Evidence and counterexample | Next falsifier |
|---|---|---|
| Keep the 010 reduced failure beside the 111 challenge. | Expansion alone reproduced both fine failures. Gravity and rotation changed sign across the factorial. [Contrasts](evidence/decision.json) | Repeat on an unseen station and shape with matched controls. |
| Check normal orientation, area, rim and clearance separately. | Three eligible cases had inward faces, including Q12 M3 110 with 101.58% deformation. A half-area warning also preceded an uneventful recovery on the earlier M2 Q24 case. [Onsets](evidence/diagnostics.json) | Measure continuous face intersection and distinguish folding from element inversion. |
| A feasible panel can remain numerically unstable. | The revised geometry cleared 18/18 and reduced four fine peaks. Only 11/21 edges passed. 000 became worse for regular M1 Q24. [Gate](evidence/decision.py) | Compare chord shortening against summed segment length to distinguish curvature and stretch on the same station. |
| Test the effective command and verify actual motion. | Crossing the command labels at zero rotation is a duplicate. At nonzero rotation both swapped controls miss the rim. [Probes](evidence/probes.json) | Trace the version-matched integrator clock with an additional quality. Require measured pin agreement before attributing sensitivity to solver quality alone. |
| Preserve all early frames in zero-load trials. | Collision disabled still deforms at frame 2. First differences vary with the geometry and resolution. [Controls](test_probe.py) | Isolate initial geometry, constraints and native forces on a planar strip and a closed cylinder with shared rest lengths and unit checks. |
| Record absolute force, loop work and stored energy separately. | The synthetic line adds 0.1 N at 5 mm preload with unchanged signed loop work. A recent-cycle forecast wins five of six non-ties and loses clamped cycle 3. [History](history/README.md) | Predict a new specimen prospectively and keep fixture conditions separate. |
| Record both gap and load through approach and release. | A static regular contact at frame 19 has zero load. The independent scalar reference and assembled solve agree over 432 equilibria. [Contact](contact/README.md) | Introduce time-resolved measured reactions before transferring to a dynamic sleeve. |

[The scale check](evidence/spans.json) found 21/21 percentile passes but 5/21 common-endpoint chord passes. The worst chord pair departs at frame 4. A percentile alone would conceal concentrated behavior. The most useful next result is an independent paired path-length and chord-length replay. The numerical criterion remains unchanged. No promotion to garment fit.
