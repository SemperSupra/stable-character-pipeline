# Garment Foundry R2 — independent first-RED engineering checks (2026-12-10)

**DLE owner:** [private wardrobe #113](https://github.com/SemperSupra/stable-character-pipeline-private/issues/113), with subordinate [public numerical #650](https://github.com/SemperSupra/stable-character-pipeline/issues/650). Do not create a second wardrobe, material engine, or character controller. This is a deliberately bounded **source-original analytic research** workcell, not an accepted garment or safety/fit evaluation. No protected character source, media, rights-limited garment, private runner, secrets or trained weights.

Four *independent* stdlib Go test packages, each executed in a separate standard **free public** `ubuntu-24.04` Actions job:

| Lane | Micro-oracle and negative control | Unproven frontier |
|---|---|---|
| `fasteners` | Zipper progressive engagement, buttons, snaps, magnets (illustrative distance attenuation), hook-and-loop and adhesive category admission, point load/capacity, negative/reversed/disengaged controls; 64 cells | Real zipper tape/teeth, buttonhole anisotropy, directional snap peel, actual magnet field, rivet mass, dynamic failure, localized real shell stresses |
| `fit` | Cylindrical negative-ease engineering strain, nonlinear membrane tension and `T/r` pressure proxy, material sensitivity, 72 morphology/material cells, explicit *synthetic* design limits | Character contact pressure/skin compliance, fit comfort/safety (not asserted), body shape/contact, real elastic recovery and measured textiles |
| `materials` | Warp/weft nonlinear directional tension, shear, positive density/thickness/friction metadata, 36 crossed parameter cells, malformed/missing constitutive field rejection | Calibrated SI laws, measured elastic constants, biaxial/cyclic hysteresis, bending/twist, compression, viscoelasticity, failure, native mesh integration |
| `surfaces` | Stable skin-bound barycentric position+UV through 72 synthetic animation frames, film-versus-pigment type separation, topology-revision and invalid-source fail closed | Mesh UV seams, full body rig/skin, thin film adhesion/delamination, skin soft tissue, texture maps, independent geometric/body contact |

## Concept crosswalk

- **Garment mechanics:** cloth or membrane as a separate simulated mesh, with patterns, seams, fasteners, thickness and layered collision. An exact-source character fit additionally requires approved body morphology/rights, per-region signed contact pressure and first-RED over motion. Negative ease is an input to test, not permission to violate deformation, pressure, physiology or source gates.
- **Material model:** physical properties are typed inputs in SI where possible (direction-dependent force/length, thickness, mass/area, bending, shear, friction, rate, recovery, damage). A brand/fabric name is an optional *measured, source-pinned profile* and must not invent coefficients. CLO-specific digital fabric parameters are not automatically interchangeable SI measured values. Treat temperature/humidity/wetness as provenance-controlled additional inputs.
- **Fasteners:** reusable attachment constraints on two independent surfaces, not just 3D decoration. Zippers have changing connected length, buttons/snaps isolated points, hook-loop/adhesives distributed peel/shear, magnets gap/orientation-force curves. Hardware may create local strain, friction, discontinuities and tear/release. Current scalar toy models deliberately do **not** solve those.
- **Skin-conforming appearances:** stable identity/body morphology stays separate from time-indexed paint/tattoo/temporary cosmetics. A pigment/tattoo can be UV texture/material mapping directly on the deforming skin; a painted *physical coating/adhesive film* has thickness/elastic adhesion and may need a distinct surface-deform/peel solver; tight latex/spandex garments need true collision/cloth/skin contact. No second identity or 3D floating shell for a zero-thickness tattoo.

## RDT&E reference intake (research leads, not dependency/asset admission)

- [CLO zipper animation](https://support.clo3d.com/hc/en-us/articles/64036247693593-Zipper-Animation) and [CLO fastener types](https://support.clo3d.com/hc/en-us/articles/115000374247-Object-Browser): selective attachment is existing industry practice.
- [ISO 13934-1 strip tensile](https://www.iso.org/standard/60676.html), [ASTM D2594 low-power knit stretch/growth](https://store.astm.org/d2594_d2594m-21.html): independent measurement candidates; standards are not reproduced here.
- [Blender UV Texture Paint](https://docs.blender.org/manual/en/latest/sculpt_paint/texture_paint/introduction.html), [Surface Deform](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/surface_deform.html), and [OpenUSD GeomSubset](https://openusd.org/dev/user_guides/schemas/usdGeom/overview.html) for surface graphics, region materials and bound deformations.

## Reproduce / stop conditions

`cd research/garment-fasteners-stretch-surface-20261210 && go test -count=1 -v ./... && go vet ./...`. The four Action jobs use exact PR head checkout, no added packages, upload or restricted data. Each PASS is **analytic fixture PASS_NARROW only**; an unknown/no-run stays UNKNOWN. All real hardware materials/size limits, licensed assets, anatomy, 72-frame native collision/strain, measured pressure and release remain held by their existing owners (#113/#23/#650).
