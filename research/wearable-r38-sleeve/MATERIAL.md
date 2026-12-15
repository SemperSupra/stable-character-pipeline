# R38 · Directional knit response

A sleeve pattern needs both a fabric ID and a material direction. For the control rib knit R1, the reported maximum load at 20% strain was 10.60 N along the wales and 1.89 N along the courses. Treating those directions as interchangeable loses a factor of 5.61 in this example. The direction must follow material coordinates through pattern rotation and deformation.

## Reproduce the comparison

Run `python3 -B material.py` for JSON and `python3 -B -m unittest -v test_material` for the regression checks. Both commands use the standard library. No data downloads are required.

The input comes from Tables 2 and 5 of [Mohd Idris et al. (2024)](https://doi.org/10.3993/jfbim03141). S1 is single jersey and R1 is 1×1 rib. Both have nominal 95% cotton and 5% elastane content. Their mass and thickness differ, so this comparison cannot isolate construction as the only cause. Section 2.4 describes sewn loops made from 290 × 75 mm pieces, conditioned at 21 ± 2 °C and 65 ± 3% relative humidity for at least 24 hours. Extension and retraction ran at 500 mm/min. The authors report five cycles and five repetitions per strain level using different specimens. We use maximum loop loads in newtons for the control treatment only.

For each knit and direction we interpolate linearly between the published 10% and 20% central values. We compare the estimate with the 15% central value withheld from the calculation. The baseline uses the average of both directional estimates within the same fabric. This is a retrospective interpolation test. The complete publication was visible during design.

| Specimen and direction | Observed at 15%, N | Directional estimate, N | Pooled estimate, N |
|---|---:|---:|---:|
| S1 wale | 3.66 | 3.565 | 3.2175 |
| S1 course | 3.35 | 2.870 | 3.2175 |
| R1 wale | 7.81 | 7.855 | 4.6550 |
| R1 course | 1.49 | 1.455 | 4.6550 |

**The directional model wins three comparisons out of four.** Mean absolute error falls from 1.72375 N to 0.16375 N. S1 course remains a counterexample. Interpolation underestimates the reported load by 0.48 N, or 14.33%, while pooling misses by 0.1325 N. The source reports accompanying variation. We do not have replicate-level observations for uncertainty estimation, and these four residuals describe central values alone. Table 6 repeats S1, so it provides no independent evidence.

## Keep recovery and strength separate

[Jovanović et al. (2022)](https://doi.org/10.3390/ma15196512) report unrecovered elongation of 13.8% in the wale direction and 5.5% in the course direction for WE14 in cycle five, Tables 6 and 7. This is a separate polyamide-based knit at its own test amplitudes. Keep these records separate from S1 and R1. A maximum force at a given strain cannot determine recovery, fatigue life or an allowable operating strain.

The interpolation accepts fractional specimen strain from 0.10 to 0.20 inclusive. R37's 20.18% peak absolute edge strain falls outside this range. Even within range a mesh edge can be oblique to the knit, compressed or subject to biaxial loading. Its strain alone cannot be substituted into a uniaxial loop test. No pressure, material acceptance, solver stiffness mapping or physical fit follows from this benchmark.

**Next calibration test.** Bind the actual swatch, direction, basis length, width, preconditioning, rate and cycle history. Collect loading and unloading traces with independent specimens and reserve unseen loads and directions for verification. Check a simulated coupon with the same boundary conditions before applying parameters to the sleeve. Require a separately justified strain criterion for durability.

## Data attribution

- Muhammad Khalis Mohd Idris, Siti Hana Nasir, Carolina Quintero Rodriquez, Azrin Hani Abdul Rashid and Abdul Waqar Rajput. [Journal of Fiber Bioengineering and Informatics 17(1), 13–24, control samples S1 and R1](https://www.mdpi.com/2617-8699/17/1/13). © 2024 Textile Bioengineering and Informatics Society. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Tea Jovanović, Željko Penava and Zlatko Vrljičak. [Materials 15(19), 6512, WE14](https://www.mdpi.com/1996-1944/15/19/6512). © 2022 the authors. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Both sources consulted 15 December 2026. Selected numerical observations were transcribed and strains converted from percentages to fractions. The comparison, error calculations and controls are new. No publisher endorsement is implied.
