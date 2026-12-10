# R22 third-resolution and nonlinear contact controls

Use the [R22 numerical DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7585428175) for outcomes, first failures and evidence limits. All inputs are original public fixtures. The [same-build Cycles benchmark](../wearable-r20-solver-contact-render-20261210/README.md#metal-comparison-on-an-admitted-native-macos-host) contains the BigMac Metal commands.

## Third solver resolution

Reproduce the coupon portion of [R20](../wearable-r20-solver-contact-render-20261210/README.md#coupon-sensitivity-at-fixed-cadence) using the immutable checkpoint `0318a794e52ca29b9ac223bf822ddf95df6f0062`. Preserve its `raw.json` and `result.json` as `r20_raw.json` and `r20_result.json`. Copy `third_resolution.py` from this checkpoint into that scratch directory, beside the pinned prior source and fixture inputs. The wrapper verifies the historical source and receipt digests and keeps the original fixed 24 fps and 7×9 setup.

```bash
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
  --python third_resolution.py
```

The wrapper estimates conditional contraction only when both successive signed changes exceed the measured repeat and tail envelopes, keep their sign and contract. The unresolved controls are recorded separately.

## Analytically bounded nonlinear 3D contact

Create an empty scratch directory and copy `nonlinear.py` and `verify_nonlinear.py` there. Build the unchanged pinned [R20 C++ comparator](../wearable-r20-solver-contact-render-20261210/README.md#conservative-3d-contact-comparison) in a `public_r20` subdirectory. The nonlinear tests need the resulting `probe` executable, pinned `probe.cpp` source and upstream checkout. Original analytic fixtures are built by the experiment. No native trace is required.

```bash
python3 -B nonlinear.py final
python3 -B verify_nonlinear.py final
```

The optional `python3 -B nonlinear.py first-negative --qualify-naive` command deliberately exits nonzero after recording unsafe endpoint and maximum-only aggregation outcomes. Summed bounds and subdivision handle the declared parabolic fixtures. Continuous native clearance stays unknown when there is no independently supported trajectory bound.
