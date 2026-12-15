# R39 · Mechanics of joining R38 flat panels

**Keep the 2D reference metric when assembling the sleeve.** Starting with a stress-free 3D shell hides preload in six fitted examples. The flat-rest and shell-rest controls start at identical 3D coordinates with identical tied seam partners.

From the R39 directory, run `python3 -B sewn/seam.py` for JSON and `python3 -B -m unittest -v sewn.test_seam` for six controls. Both use the standard library. The sole geometry source is the original [R38 net pattern and shell](../../wearable-r38-sleeve/pattern.py). No measured human data, external material constants or Blender installation are needed.

## Experiment

Each net panel supplies 2D coordinates, ordered faces, seam pairs and a correspondence for every copy. Verify every join through the final wrap and compare the assembled faces to the shell. Use cyclic symmetry to solve one panel. Pin its upper row and allow each other node to slide on a straight tangent to its original ring. Tie the two tangential unknowns that meet at each seam by equality. Releasing those equalities leaves only the top rim and the guides. The reported mismatch is the absolute separation of the two seam partners along their common guide. It may represent either overlap or opening.

For the flat-rest case, measure the 3D triangle map F from the original 2D material coordinates. For the preformed control, reconstruct each triangle's undeformed metric from 3D edge lengths. Average both diagonal triangulations of each quad. Integrate the St Venant–Kirchhoff membrane density μ‖FᵀF − I‖²/4 over rest area using a synthetic μ of 1 N/m and zero first Lamé parameter. Energies include every panel copy. They scale with the chosen modulus. The right-edge reaction is the signed energy derivative before joining degrees of freedom, measured per free seam node and excluding rim reactions.

Solve by Newton iteration with backtracking and a free force residual below 10⁻¹¹ N. Check positive Hessian pivots even before seam condensation at the tied equilibrium. Test against the exact initial simple-shear integral, finite differences of energy and gradient, opposed seam reactions, modulus scaling, axial rigid motion and corrupted joins. This establishes local constrained equilibrium only.

## Matched outcomes

| Shape | Panels | Tied flat-rest energy, µJ | Released energy, µJ | Peak tie magnitude, mN | Released mismatch, mm |
|---|---:|---:|---:|---:|---:|
| Slim | 4 | 216.46 | 186.97 | 1.818 | 2.533 |
| Slim | 8 | 50.88 | 48.73 | 0.453 | 0.389 |
| Regular | 4 | 347.69 | 292.66 | 2.490 | 3.758 |
| Regular | 8 | 82.25 | 78.08 | 0.640 | 0.609 |
| Full | 6 | 206.89 | 186.63 | 1.367 | 1.497 |
| Full | 12 | 42.02 | 41.02 | 0.280 | 0.188 |

The 8/8/12 rows use the R38 adaptive panel selection. Wider panels use half that count. All preformed controls, all three 24-panel cuts and the regular straight tube gave energy below 10⁻²⁸ J. All six fitted cases showed both reaction signs along the seam. A tension-only stitch model would need a separate treatment of compression and slack.

The guide enforces fixed height and limits radial motion to geometric drift below 0.025 mm in these runs. This fixture excludes free drape, contact, thread failure, seam allowances, interpenetration constraints on released partners, bending and physical textile calibration. Preserve both preload and the bilateral-tie assumption when comparing against a future free-drape solve.
