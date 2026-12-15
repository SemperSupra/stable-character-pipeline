# R40 · Radial contact reference

From the R40 directory run the following with Python 3.12 and the standard library.
The report is standalone. The tests also compare all 1,584 station and frame pairs
with the R39 mesh and moving body in the adjacent research directories.

```sh
python3 -B contact/membrane.py
python3 -B -m unittest contact.test_membrane
```

## Model and scope

Reuse the [R39 geometry](../../wearable-r39-refinement/grid.py) at
`56023008fb06f85803cd52590ccac29df6ace6ca`. Subtract each neutral shell
edge midpoint radius from the body radius and interpolate along the axis.
This gives a lower bound g for outward radial displacement u. Ring 4 is
96 mm from the free end. Its two sinusoid-squared expansion peaks are 6 and
8 mm against 6 mm regular or 7.15 mm adaptive clearance.

For each pose independently, minimize ½ ∫ (T u′² + K u²) dz over 0 ≤ z ≤ L,
subject to u ≥ g, u′(0) = 0 and u(L) = 0. Use L = 240 mm, integrated tension
T = 1 N and distributed restoring coefficient K = 400 N/m². Both coefficients
are synthetic. This scalar, zero-thickness obstacle model omits gravity,
dynamics, friction, rotation, bending and collision margins. Reactions are
generalized radial forces. The model cannot estimate measured pressure,
establish garment fit or diagnose a Blender failure.

## Independent checks

Write a = 96 mm, d = max(0, g(a)), q = √(K/T). The point solution to
T u″ = K u on each free interval is d cosh(qz)/cosh(qa) left of a and
d sinh(q(L−z))/sinh(q(L−a)) on the right. The slope jump gives the contact
reaction Tqd [tanh(qa) + coth(q(L−a))]. Convexity on each side and the
checked adjacent obstacle slopes ensure feasibility between knots. The
formula rejects additional positive knots.

Separately, a tridiagonal active-set solve finds the contact nodes. Exact
free-interval stiffness preserves the point solution under 1×, 2× and 3×
axial subdivision. A conventional linear finite element gives a separate
convergence check. Its peak force error decreases from 1.016% at 1× to
0.0071% at 12×. Tests also differentiate stored energy, independently
integrate the distributed load and exercise a two-contact obstacle.

| Case | Loaded frames | Disabled gap at frame 55 | Contact load | Hoop restoring load | Rim load |
|---|---|---:|---:|---:|---:|
| regular-profile | 50–60 | −2.00 mm | 78.570 mN | 74.065 mN | 4.505 mN |
| full-adaptive | 52–58 | −0.85 mm | 33.392 mN | 31.477 mN | 1.915 mN |

All loads in the table are for frame 55 with contact enabled. Across
432 solutions the maximum force error and global imbalance were each below
1e−15 N. A load above 1e−12 N defines a loaded frame. Keep gap and reaction
as separate observables. The regular case just touches at frame 19 with zero
load. Both cases are unloaded at frame 61. Compare approach, release and
post-release in a dynamic replay before attributing a transient to contact.
