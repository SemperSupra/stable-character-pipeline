# R40 sleeve diagnostics

Replayed the four regular-profile total-mass records from R39 at
`56023008fb06f85803cd52590ccac29df6ace6ca`. Each includes 72 frames at 24 fps.
The table shows the first sampled frame for each event. A dash means no sample
crossed the threshold. Peak hoop distortion uses the measured frame 1 reference.

| Vertices | Quality | Hoop >25% | Hoop >50% | Area <½ | Inward | Vertex inside | Peak hoop |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,008 | Q12 | 17 | — | — | — | — | 45.93% |
| 1,008 | direct Q24 | 18 | 52 | 53 | — | — | 70.97% |
| 2,232 | Q12 | 15 | 19 | 51 | 56 | 61 | 374.11% |
| 2,232 | direct Q24 | 17 | 18 | 20 | 21 | 27 | 438.38% |

On the finer mesh, both first 25% crossings were on ring 12. The first
inward-facing triangles were on strips 9 and 7 respectively. Five and six
samples later, the deepest newly detected inside vertex was on free ring 0
(vertices 5 and 8). Track those locations separately when testing interventions.
The timing alone cannot establish that the earlier events caused the later ones.
On the coarser direct Q24 run, triangle 956 on strip 9 crossed the half-area
threshold for a single frame with no inward triangles or vertex intrusion.

## Reproduce

From this directory, with Python 3.10+ and the R39 archive directory as input,
run the following commands. Repeat with `-OB` for optimized checks.

```sh
python3 -B -m unittest -v
python3 -B localize.py "$R39_EVIDENCE"
python3 -B crosscheck.py "$R39_EVIDENCE"
python3 -B localize.py "$R40_CAPTURE_BIN"
```

From the parent directory call `from diagnostic.localize import inspect` and
`inspect(path)` on an authenticated compatible binary. Single-file mode checks
record layout and geometry and reports a hash. The caller verifies the capture
origin, intended solver, units, run identity and driver. Directory mode selects
four exact ZIP entries and requires the pinned SHA-256 digests in `BASE`.

## Interpretation and limits

- `first` gives the worst hoop edge, least area triangle, first inward triangle in
  mesh order, or deepest inside vertex on the event's first frame. Rings, strips,
  sectors, triangles and vertices start at zero. `frames` counts affected samples
  per event. `extrema` covers the full record. Thresholds are descriptive and
  carry no material acceptance claim.
- Hoop distortion is absolute relative change in circumferential edge length.
  Triangle area is divided by its frame 1 area using the current diagonal at
  both times. Inward means the oriented normal has negative dot product with
  the centroid's radial direction. A fold can trigger this indicator without
  intrinsic element inversion.
- Vertex intrusion uses a radial gap below −1 µm to the measured coaxial
  48-sided support interpolated in height. It misses intersections confined to
  edges or face interiors and events between samples. Keep the face check.
- `crosscheck.py` compares the independent replay to `baseline.json` and then to
  the R39 receipts. Both hoop threshold onsets matched in all four cases.
  The maximum peak discrepancy was 0.000120 percentage points against the
  original design reference. First negative face-gap samples below −1 µm
  agreed with vertex onset in this subset, including both absent cases.
  Gap magnitudes differed, as expected from the different measurements.
