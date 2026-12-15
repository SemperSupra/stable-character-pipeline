# R39 · Measured knit loading and unloading

Preserve the loading direction in a cyclic force model. Averaging the two branches gives zero signed loop work and misses the later force response in both experiments. The measured location in these files is the total specimen length. A displacement fraction here is a fraction of the commanded stroke, **not engineering strain**.

| Experiment | Samples | Cycle 5 force MAE, pooled | Separate branches | Predicted / observed work over 5–95% of stroke | Relative work error |
|---|---:|---:|---:|---:|---:|
| Clamped | 60,115 | 0.36375 N | 0.01275 N | 19.246 / 19.031 mJ | +1.13% |
| Lateral sliding | 18,141 | 0.45767 N | 0.05318 N | 77.087 / 69.183 mJ | +11.42% |

The [design](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7748116332) reserves cycle 5 of each specimen. Detect turns by a 1 mm reversal of measured length. At each of 19 points from 5% to 95% of the first upward stroke, interpolate the first crossing in time order. Predict by averaging cycles 1–4 separately for loading and unloading. The baseline uses their mean at each position. Score both against the same 38 later force observations per specimen. Integrate their branch difference along increasing length by trapezoids. Signed force offsets are retained. The complete raw paths also give mean training / held-out work of 21.534 / 21.330 mJ and 91.931 / 83.223 mJ, respectively. These use the entire measured excursion.

**Limits.** This is a within-specimen repeat. The two stockinette fabrics differ in stitch count (51×51 vs 20×30), nylon monofilament diameter (80 vs 200 µm), loading and restraint. No causal attribution to restraint alone is justified. The trace lengths span about 30 mm and 90 mm respectively. The general 30 mm protocol in the paper does not describe both recorded strokes. Ten adjacent clamped readings have identical timestamps and positions. They contribute zero incremental work. Keep their order and avoid inferring local velocity from them. New specimens, motion histories and material-to-solver transfer remain unverified. R38 cotton/elastane loop forces and this nylon test remain separate. No allowable strain, cuff pressure or sleeve parameters follow.

## Replay

From this directory use an existing extracted r39-knit archive for offline replay. To acquire the three inputs from Zenodo, run the first command once with a fresh directory.

```sh
python3 -B acquire.py /tmp/knit
python3 -B cyclic.py /tmp/knit
python3 -OB cyclic.py /tmp/knit
python3 -B -m unittest discover
```

Source checksums and pinned SHA-256 bind the numerical files and metadata. The replay verifies the inputs independently of the supplied manifest. The synthetic tests exercise a known signed-work loop, forbidden fifth-cycle leakage, malformed input, altered bytes and a separate cross-table control.

## Independent cross-table control

For the plaited jersey study in R38, equation 3 requires the elastic and unrecovered elongations to sum to the test amplitude. Compare that sum in Tables 6–7 with the corresponding Table 5 target. Allow 0.60 percentage points as a screen for a whole-percent target setting and two components reported to tenths. Four of 14 rows differ by 8.40–16.24 points. Both WE16 and WE17 directions are quarantined. No automatic relabeling is justified. Both WE14 directions remain consistent under this screen. None of these data is used in the nylon fit.

## Attribution

- Samuel Poincloux (2025), [Force and position dataset for Geometry and Elasticity of a Knitted Fabric, second version](https://doi.org/10.5281/zenodo.17075127), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Two original force files and readme. New branch interpolation, cycle split and work comparison. See [Poincloux, Adda-Bedia and Lechenault (2018), sections II and VI](https://doi.org/10.1103/PhysRevX.8.021075).
- Tea Jovanović, Željko Penava and Zlatko Vrljičak (2022), [Materials 15(19), 6512, equation 3 and Tables 5–7](https://doi.org/10.3390/ma15196512), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected elongations converted to hundredths of a percentage point and compared. The screening decision is ours.
