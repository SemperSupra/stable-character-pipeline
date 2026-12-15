# Wearable Assembly Foundry · R38

**Use the two-motion cut as a research baseline for the two specified motions. Re-evaluate the fit when the expansion field moves.** Under identical moving cuffs the two-motion cut minimized the worst peak absolute hoop strain on both design motions taken together for all three synthetic shapes. A different cut won on each shape at the third location.

[Owner #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650) · [Draft #988](https://github.com/SemperSupra/stable-character-pipeline/pull/988) · [What to reuse](LESSONS.md) · [Knit benchmark](MATERIAL.md) · [Evidence index](evidence/index.json)

## Matched comparison

Worst peak absolute hoop strain across original and low expansion. Lower is better for this experiment. Each entry is relative to that cut's own preformed shell. The last column compares the selected cut with the best at a location excluded from the optimizer. The location had already been explored in the second experiment. This is a transfer challenge, not a prospective population study.

| Shape | Uniform | Shape-based | Two-motion | Best at ring 4 | Selected cut at ring 4 | Excess |
|---|---:|---:|---:|---|---:|---:|
| Slim | 61.72% | 87.25% | **34.19%** | Uniform 37.05% | 52.81% | 15.76 pp |
| Regular | 55.85% | 72.29% | **25.43%** | Two-motion 48.33% | 48.33% | 0.00 pp |
| Full | 79.13% | 68.79% | **56.08%** | Shape-based 19.41% | 28.03% | 8.61 pp |

All 27 matched cases had a sampled radial gap above 1.76 mm and rotating target error below 0.57 µm. All nine repeated two-motion cases reproduced all 72 measured rows. No admissible textile strain was supplied. High strain and possible solver sensitivity remain open, even when tracking and sampled clearance pass.

## Architecture and changes

1. **Declare the fixture.** [design.py](design.py) and [pattern.py](pattern.py) separate motion from geometry. A prescribed circular profile has 15 axial knots, 48 angular samples, two 6 and 8 mm pulses and a ±0.08 rad oscillation. The sleeve has 11 rings, 24 vertices each and 240 outward quads. Each solve starts in a new Blender process. No human, photographed garment or imported body mesh is used.
2. **Propose a cut.** Geometry-only panel choice uses the fewest equal gores under a 5% principal extension screen. Adaptive cuts need 8/8/12 panels in slim/regular/full order. The screen does not define a textile allowance. The exported seams describe a net pattern with no construction allowances. The native solver starts from 3D geometry, so the flat-to-sewn strain and seam forces are absent.
3. **Bound the motion.** [robust/fit.py](robust/fit.py) allocates 4–9 mm radial ease per station with a 66 mm sum. At a proposed gap, each ring must cover the larger of 4 mm and its maximum excursion plus the gap. A cap violation or excess total proves infeasibility. Exact optima are +1, +1 and +0.83 mm for the two known fields. The tests independently check all 2,047 nonempty station subsets per shape. Across arbitrary 8 mm peak locations the best possible minimum is −2 mm. These are rest-polygon bounds.
4. **Separate commands and observations.** [native.py](native.py) exports evaluated positions, support correspondence, topology, pin IDs, clock, gravity and settings. [observe.py](observe.py) validates them and measures face gaps, pin error, indexed angular mismatch, axial migration and edge strain. [clearance.py](clearance.py) minimizes radial gap on each triangle over the piecewise-linear support. R37 supplies replay primitives and the independent hidden-layer regression. Visibility is absent from the fitting objective.
5. **Correct the moving reference.** Directly keying the cloth transform to the support produced up to 71.23 µm error despite matching command angles. A local pilot suggested a one-substep lead. For target angle θ and previous command u, try (12θ + u)/13 with initial u = 0. The independent measurement still compares with the original θ. Direct keying passed 0/9 at 10 µm. Compensation passed 9/9 with peak error 0.544 µm. Hoop strain increased in 5/9. This empirical command model applies only to the tested solver and clock.
6. **Keep the decision reproducible.** [selection.py](evidence/selection.py) accepts only the two design motions. It excludes unresolved clearance and failed tracking and can abstain when no candidate remains. It selects by the smaller worst-case absolute hoop strain. The independent third-motion comparison reports excess in percentage points. [regressions.py](evidence/regressions.py) tests the failed and successful controls rather than treating a completed job as approval.

## Evidence and reproduction

| Staged design | Native source | 5.2.5 run | Solves |
|---|---|---|---:|
| [Initial design](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7744973864) | [ad20c4cf7](https://github.com/SemperSupra/stable-character-pipeline/commit/ad20c4cf739058acd665faec76ebf9bd2ec8fec9) | [Original](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49612711825) | 16 |
| [Fitting and cuff correction](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7745290477) | [b43c9e0f3](https://github.com/SemperSupra/stable-character-pipeline/commit/b43c9e0f3e376701ea1176350a4f5879d6532a0e) | [Extension](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49613804442) | 45 |
| [Matched cuff comparison](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7745426668) | [0ec8eae94](https://github.com/SemperSupra/stable-character-pipeline/commit/0ec8eae941c8fb9bb598a9db00765b9402791ed8) | [Matched](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/49614816365) | 27 |

Use Python 3.12 from this directory. The first five commands need no archives. For full replay supply the nine intact provider ZIPs in a single directory. The [index](evidence/index.json) contains run, job, artifact, source and digest bindings. Hosted retention is seven days. The offline evidence bundle retains the exact ZIPs. Do not unpack the inner ZIPs or change their names.

```sh
python3 -B -m unittest discover
python3 -OB -m unittest discover
python3 -B pattern.py --export full adaptive
python3 -B robust/fit.py
python3 -B material.py
python3 -B evidence/verify.py /path/to/archives --html review.html
python3 -OB evidence/verify.py /path/to/archives
```

The verifier reconstructs each receipt from the original observations, checks the sensitivity results and repeated traces, then emits a JSON decision summary. The optional report requires a fresh filename. The [machine-readable decision](evidence/decision.json) captures the outcome for automation. Preserve the coordinates and their hashes for independent checks.

For new observations use the [workflow](../../.github/workflows/wearable-r38-sleeve.yml) to stage the exact older helper and Blender build. Run `python3 -B simulate.py /path/to/R21/research full /tmp/new-raw --match` then `python3 -B observe.py full /tmp/new-raw --match`. Use a fresh directory and the same option on both commands. Omit the option for the original design, or use `--fit` for the extension. Never mix the 4.3.2 compatibility pilot with 5.2.5.

## Transfer holds

The collider is a 48-sided approximation to an ideal circular profile. 185 of 190 negative frames in the three collision-off controls remained negative outside the nominal faceting band. Reversing all quad diagonals changed one sign. Contact is sampled at 24 fps. There is no continuous guarantee, pressure measurement or proof of solver-internal contact. The same vertex mass setting on different areas does not establish constant textile areal density.

Next, test whether strain converges under spatial and time refinement with matched area density. Revalidate the moving frame before comparing cuts. Calibrate direction-specific loading and unloading on an admitted swatch, then validate a sewn assembly against an independent motion. Keep anatomy, biological response, visual presentation and release decisions separate. The additive draft can be excluded without changing R37 or earlier branches.
