# R40 · Force history and independent preload

Use the R39 measured coupon archive, preserving the original specimen, units and order. The endpoint is the average absolute force error at 19 lengths on each branch from 5% to 95% of the first upward stroke. On each specimen, predict cycles 2 through 5 from preceding cycles only. R39 already exposed the fifth-cycle outcomes, so this is a retrospective comparison on two specimens.

| Cycle 5 | Cumulative MAE, N | Previous cycle MAE, N | Previous cycle / observed interior loop work, mJ |
|---|---:|---:|---:|
| Clamped | 0.012755 | 0.006572 | 19.148 / 19.031 |
| Sliding | 0.053183 | 0.026218 | 71.798 / 69.183 |

Reusing the most recent cycle improved force prediction in 5 of 6 non-tied comparisons. Cycle 2 ties by construction. The clamped cycle 3 error rose from 0.012873 to 0.015782 N. Keep both models and reassess with new specimens. The sliding cycle 5 loop-work error decreased from +11.42% to +3.78%. The observations within each specimen are dependent.

## Controlled line in parallel

Prescribe identical end displacement to a coupon and a separate ideal tension-only line. At each observed length x in mm, add 0.02 × max(0, x − x₀ + d) N to the measured or predicted branch force. Here x₀ is the first **interior grid point**, d is −5, 0 or +5 mm, and stiffness and offsets are synthetic. The actuator sets the displacement, so adding this line leaves the coupon history unchanged. This tests a measurement blind spot. The line itself was never measured.

At +5 mm the line carries 0.1 N and stores 0.25 mJ at x₀. Compared with zero offset it adds 2.701 mJ to forward work in the clamped fixture and 8.103 mJ in sliding. Neglecting the offset with the correct coupon history misses force by 0.1 N at every grid location. Yet the branch difference integrated over the interior interval is identical because the line is conservative. Retain the signed loop integral and an absolute reaction measurement. A pooled path predicts zero loop work for every offset.

No R39 seam constants enter this calculation. Its [guided ties](../../wearable-r39-refinement/sewn/README.md) carried signed bilateral reactions. A tension-only parallel line has different kinematics and cannot substitute for them. The displacement-controlled example supplies no garment forces, allowable strain or solver parameters.

## Reproduce

From the R40 directory, use Python 3.12 and the extracted `r39-knit.zip` directory. The replay verifies the R39 data pins and requires exact agreement with the earlier cumulative force error and observed work.

```sh
python3 -B -m unittest history.test_preload
python3 -B history/preload.py /path/to/r39-knit
```

Data from Samuel Poincloux (2025), [Force and position dataset for Geometry and Elasticity of a Knitted Fabric, second version](https://doi.org/10.5281/zenodo.17075127), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [R39 attribution](../../wearable-r39-refinement/coupon/README.md). New rolling forecasts and ideal line superposition use both force tables.
