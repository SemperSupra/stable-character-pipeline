# Garment R7 — Native per-face material export and hidden mechanical supports

Authority: private wardrobe issue #113 and public numerical issue #650. This is a separate, additive child of original R6 native PR #945 at exact source head 5e8b10fc69e517e3c9fa2b341987f037845a852c. No new wardrobe controller, changes to prior source, protected identities or commercial materials.

Three independent native test types, four standard free public GitHub Actions CPU jobs (Blender 4.0.2 pinned by apt version and executable SHA):

1. **GLB**: original five material regions in one mesh with distinct alpha coverage 0, .25, .5, .75, 1, plus an invisible support mesh flagged mechanically active. Inspect actual exported GLB JSON material alphaMode and baseColorFactor, glTF custom extras, Blender import material/face count and source data. Alpha BLEND is not physically calibrated optical transmission. glTF extras are descriptive only; Blender's COLLISION modifier and the physics engine are not automatically portable through glTF.
2. **USD**: original four face regions and four material bindings, exported native ASCII USD and reimported into Blender. Check GeomSubset / material:binding in actual source file, actual face/material census on import, and original material names. Physical simulation, exact optics and hidden-visibility export acceptance are separate gates.
3. **Hidden load-bearing support**: native Blender 42-frame falling cloth on visible+collider, hidden+collider and hidden+no-collider plane, independently for five- and eight-point grids. Compare real evaluated mesh coordinates and negative collision control. Merely storing a COLLISION modifier is not enough; simulation must show the force response even when the object is hidden from rendering.

All fixtures are source-original synthetic meshes, no human likeness. Each job prints marker-delimited JSON receipts. No code download outside bounded apt Blender runtime; no private/premium CI, secrets, third-party model assets, owner release, merge, or destructive housekeeping.

Tests are PASS_NARROW only after exact-head terminal logs, not proof of any calibrated fabric, fitted human, true armor, pressure vessel, flight life support, realistic optical transmission, native skinning, full 72-frame garment or GLB/USD physics interchange. The already identified R3 high structural strain, incomplete convergence, asset rights and R009/R014 soft-tissue gates remain held. First REDs must be preserved and corrections performed on this workcell only.
