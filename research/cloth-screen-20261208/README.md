# Original synthetic cloth/contact qualification — research

Owning public [numerical DLE #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650). NeDO and GarmentCode are donor candidates, not executed here. No private data, vendor code, weights, native garment fit or production adoption.

## Execute and inspect

Qualified source: [#845](https://github.com/SemperSupra/stable-character-pipeline/pull/845), `209743f6696b3e44ef7169c5bbb4ab45238a3528`. From repository root:

```sh
node research/cloth-screen-20261208/screen.js cloth
node research/cloth-screen-20261208/screen.js geometry
```

The [existing workflow](../../.github/workflows/cloth-screen-20261208.yml) runs independent cloth and geometry jobs on public Ubuntu 24.04 with five-minute limits, read-only credentials, exact PR head and three-day JSON receipts. Inspect actual checkout, terminal results and evidence, not just workflow presence. Human reads report; automation and agent consume the same commands, exit codes and JSON.

## Qualified increments

- Original 6×6 point-mass PBD/XPBD-style screen: 24 treatments and collision-disabled negative; separate 21-case fixed-triangle unsigned distance oracle.
- Elapsed-time damping normalization: simulation frequency no longer silently changes damping.
- Isolated constraint-residual matching and held-out loading: calibrated scalar residual is not equivalent coupled material behavior.
- Structural/shear/two-hop bending-proxy factorial: 32 treatments; two-hop distance is not a physical dihedral model.
- Signed fixed-edge single-tip hinge: 64 cases, geometric angular oracle, not a fully coupled solver.
- Four-point signed dihedral gradient: 48 signed/scale/offset/oblique cases, finite differences, invariance, net gradient/torque and small all-vertex correction step. [Terminal run 48240893041](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/48240893041) passed both jobs. [Independent evidence](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7542113490) records 48 finite-difference and 48 reversed-gradient mutant replays, four verified archives and unchanged earlier fields. In-source sign control remains weaker than the independent oracle.

TRIZ/DOE: isolate time integration, damping, stiffness and constraint-family effects before comparing solvers. Separate approximate solver and independent geometric oracle. Preserve prior negative controls and N03/N04/N06 dependencies. No solver ranking, physical material calibration, self-collision, seams, native body contact or actual garment fit claimed.

Next: mass-weighted all-point PBD/XPBD on a shared-edge strip with unequal/fixed masses, independent rest/order/mass controls and strengthened sign oracle. Donor execution and native garment/body tests require separate rights and resource admission. No merge, release or acceptance implied.
