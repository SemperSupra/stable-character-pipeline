# Sleeve history and allowance experiments

Research on a synthetic regular sleeve. The original 11 of 21 numerical comparisons in [R40](../wearable-r40-isolation/README.md) remain the decision of record. These experiments do not establish fabric safety, durability, human fit or production readiness.

## Measurement

Each trial starts a factory Blender 5.2.5 process (5f2fd03c4701) at 24 fps. A 36-frame pulse expands support station 4. The first and second digits specify peak expansion in mm. 08 starts fresh with a single 8 mm pulse. 68r repeats 68. 000 disables all loads, 010 applies expansion and 111 adds gravity and rotation. Q12 and Q24 are cloth quality settings. M2 and M3 subdivide each original edge into two and three parts.

For each of 24 original sectors at stations 2–4, sum the deformed lengths of the constituent edges and divide by their summed first-frame length. Subtract one and multiply by 100. Compare signed M2 minus M3 at the same station, sector and final-pulse frame. Each maximum covers 2,592 observations. These observations are correlated. No sector averaging or pooling across frames. The diagnostic 5 percentage point threshold does not replace the original peak hoop and gap comparisons.

Each mesh or change tuple in the [manifest](offline/manifest.json) records the signed value at maximum absolute difference, final-pulse frame (1–36), station, zero-based sector and number strictly over 5 points in magnitude. Change arrays compare M2, M3, then the difference of those changes. The repeat check excludes the header containing process identity. It includes all frame numbers, support and sleeve positions and evaluated triangle diagonals.

## Replay

From repository root, use Python 3.12 and NumPy 2.3.5. Supply the retained evidence directory with provider run IDs as subdirectories and unchanged archive names. The manifest binds archives to provider digests and capture commits. A missing receipt is recorded only for the two rejected direct Q12 combined-load jobs. Replay of a rejected capture does not qualify its boundary conditions.

```sh
python -B -m unittest discover -s research/wearable-r44-history
python -OB -m unittest discover -s research/wearable-r45-cut
python -B research/wearable-r44-history/offline/check_geometry.py
python -B research/wearable-r44-history/offline/verify.py evidence --full
```

The independent replay evaluates the radius of the sampled support rings and uses their mean at each height for the axisymmetric reference. Triangle pruning uses a lower bound from projected radius and the maximum profile radius over the face height interval. Any face that can beat the vertex minimum goes to the existing exact piecewise-linear minimizer. The synthetic crossing control and 39 random comparisons check this optimization against exhaustive evaluation. Gap is a sampled radial distance. Inward normals are fold warnings. Neither establishes continuous collision freedom, pressure or material limits.

The R44 workflow currently isolates the Q12 combined-load correction. Earlier direct-control runs remain pinned separately. The [R45 screen](../wearable-r45-cut) changes two station allowances by +1 mm each and four by −0.5 mm each. Both cuts keep the 66 mm sum, both ends and the 4–9 mm bounds. The station sum is not equal fabric area or equal mass. The screen uses Q24 expansion only. Undoing this research requires no product migration.

## Results and disposition

[First matrix](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/52823942302) and [second matrix](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/52824044912) each returned five successful jobs and one failed boundary check. The second commit added tests only. All 52 frame payloads matched byte for byte between runs (3,456 frames per run). This includes the failed negative control. The direct Q12 combined-load rim missed its target by 68.892 µm. [Reinstating the prior compensated command](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/52824861858) reduced peak tracking error to 0.528 µm. The measured fresh versus continuing boundary passed the 1 µm match criterion. Combined load comparisons between Q12 and Q24 include the command difference.

Maximum absolute M2 minus M3 path strain in percentage points, stations 2–4 only

| Quality and load | Fresh 8 | 6→8 | 8→8 | 6→6 | 8→6 |
|---|---:|---:|---:|---:|---:|
| Q12 expansion | 10.09 | 8.53 | 9.10 | 3.56 | 2.73 |
| Q24 expansion | 12.96 | 11.22 | 13.67 | 4.21 | 3.51 |
| Q12 combined, compensated | 5.39 | 7.39 | 6.00 | 2.97 | 3.26 |
| Q24 combined | 18.20 | 12.41 | 13.66 | 4.08 | 4.46 |

All four 68 repeats matched pointwise. At fixed second command of 8 mm the prior 8 versus prior 6 changes the signed discrepancy locally by as much as 16.94 points (Q24 combined). History matters. Fresh starts still exceed 5 in all four cases. A prior pulse is unnecessary for the discrepancy. The two tested amplitudes cannot identify a universal threshold. At Q24 combined, M3 88 reached 54.292% absolute local hoop strain. Minimum sampled clearance across the accepted-boundary history cases was 2.126 mm and no inward face was detected. These geometry observations cannot qualify that strain.

[Equal-budget screen](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/52825310279) compared Q24 expansion only. The original, shoulder and flank cuts respectively had fresh peaks of 12.96, 8.00 and 8.26 points (23, 7 and 9 exceedances). Under 6→8 the peaks were 11.22, 12.64 and 11.58 (30, 29 and 19 exceedances). Both alternatives improved fresh-start behavior while worsening the matched-history peak. Retain the incumbent. Optimizing counts alone would promote a regression.

Next compare rest discretization and stiffness scaling against an independently calibrated specimen. Preserve the worst local signed difference, original hoop and clearance checks, matched rim and fresh controls. Keep the 8 mm challenge. A 6 mm-only test cannot qualify the original operating range.

Across the two R45 histories, the peak local hoop change rose from 26.70% for the original to 44.23% for shoulder and 32.61% for flank. Minimum sampled clearance stayed positive (1.742 mm and 2.011 mm respectively). This is a second reason to reject the changes. The raw archives use each provider artifact name plus .zip under its numerical run directory. The offline checks do not fetch dependencies or contact the network.
