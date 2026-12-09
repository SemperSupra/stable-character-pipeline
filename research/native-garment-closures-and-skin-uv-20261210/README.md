# Native original garment closure and skin-pigment RDT&E

Subordinate to private wardrobe DLE [#113](https://github.com/SemperSupra/stable-character-pipeline-private/issues/113) and public numerical [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650). All source/procedural fixture objects are generated in memory on a clean Blender scene using public free GHA and pinned Blender `4.0.2+dfsg-1ubuntu8`; no owner identity meshes, costumes, private assets, weights, images, approvals or releases.

Two separate native Blender jobs, independent of analytical public #934:
- **Cloth static closure subset:** same original two panels pinned at outer borders, compare zero, endpoints-only, half-boundary and all-boundary sewing on n=5 and n=8 grids, forces 10/30, 36 frames each. Report independent mean boundary gap, peak *structural* edge strain and pin drift. Disconnected/duplicate/off-boundary negative controls. This is a closure-coverage surrogate: **NOT** discrete buttons, zipper tape/teeth, sliding zipper animation, breakaway, magnet fields, pressure on an actual body or material calibration.
- **Skin-conforming pigment:** original procedurally generated image + UV-mapped quad, native Blender shape-key deformation across 72 frames; validate topology and UV loop identity, sample barycentric surface point, fail closed on hypothetical remesh; no film physics or rendered tattoo quality. Body paint/tattoo is represented by skin appearance, *not* an independent cloth body suit.

Reuse prior native Blender #893/#911 principles but introduce no new engine. Receipt JSON is printed between unique markers, with exact head and pinned source in same GitHub Actions log. Geometry/simulation is exploratory; even native PASS is not a physically calibrated, visually reviewed, source-specific fit/pressure or protected human release.

The next frontier is to connect material calibration and fastener local strain to actual garment shell, true body contact over animation, and measured material properties, with independent surface/strain and visual critics and all rights/owner holds intact.
