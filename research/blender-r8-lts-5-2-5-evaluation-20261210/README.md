# R8 — Blender 5.2.5 LTS evaluation for Stable Character Pipeline

**Scope and authority:** This original-only, public free-tier RDT&E child of garment R7 [draft #946](https://github.com/SemperSupra/stable-character-pipeline/pull/946) is subordinate to the **existing version-policy authority [public #669](https://github.com/SemperSupra/stable-character-pipeline/issues/669)**, public numerical #650, private wardrobe #113, and protected human acceptance in private #23. It is not a blanket default upgrade, build installation on sovereign machines, production feature admission or new registry. No merging, private media or paid/private Actions.

## Current release facts (verified 2026-12-10)

- **Latest maintained LTS:** Blender **5.2.5**, released Nov 24, 2026; Blender 5.2 LTS supported until July 2028. Blender 4.5.17 LTS also supported through July 2027, but is not the recommended new foundation.
- **Newer non-LTS:** Blender **5.3.1** corrective release announced Dec 8, 2026 with 67 fixes; official distribution/build hash admission and feature-specific bakeoff required before our 5.3 challenger is promoted. Historical published 5.3.0 source remains a separate reproducibility baseline.
- Existing native garment R6 old physics and rendering used distro Blender4.0.2 with SHA. R7 actual GLB/USD used officially SHA-pinned **5.2.4**. 4.0 must be a **reference-only** legacy runtime for new work; 5.2.4 remains a frozen R7 reproduction pin, not the latest maintenance version.
- Version-dependent issues observed in actual R7: Ubuntu 4.0.2 lacks NumPy for bundled glTF addon, has no USD operator; Blender5.2.4 GLB exporter can emit alpha0 as MASK, requiring explicit normalization before continuously animating alpha0→partial; glTF exports triangles from quads, and object names may be importer-dependent. Do not equate upgrading with a fix for these format/physics issues.
- **5.2 experimental features worth qualifying:** new Geometry Nodes Cloth/Hair Dynamics based on XPBD, pinning/stretch/bending/tearing, custom forces/effector bundles; **NOT** yet production-qualified and missing advanced self-collision, high-fidelity bending and material/fastener pressure validation. Geometry Bundles can carry typed simulation metadata between objects. Thin Wall BSDF, sculpt attribute-preserving voxel remesh and hosted asset libraries are relevant.
- **5.3 feature challenger:** improved transmissive material rendering with dispersion/anisotropic roughness for visors; EEVEE Material Lighting, multi-effect compositor stacks for fictional cloaks, Gaussian Splatting for reference/scenes, enhanced asset handling. Do not confuse these with cloth/soft-body physics acceptance.

## Two independent public-hosted native workcells on official SHA-verified 5.2.5

1. **API/source inventory:** actual Blender5.2.5 headless binary, USD/glTF operators, Geometry Nodes tree, relevant XPBD RNA symbols, shader alpha/Thin Wall sockets and legacy cloth/collision modifier availability. Inventory is not dynamic XPBD, tear/self-collision or rendering acceptance; missing experimental symbols are reported, not silently counted as success.
2. **Exact R7 original fixture regression:** execute existing source-original R7 five-material GLB export/normalize/reimport, USD four GeomSubset material bindings/reimport, and n5 visible/hidden/collider-on/off legacy cloth actual simulation on **5.2.5**. All files remain in the base branch unchanged; preserves all R7 first-RED behavior and exact producer code. This is format and coarse geometry parity, NOT pixel exactness, cross-version pressure or production material claims.

The GHA workflow fetches the official 5.2.5 Linux tar and official same-version SHA-256 manifest, checks source archive hash **before execution**, and prints the derived hash into the log as a candidate pin. An *independent owner/CI receipt* must then freeze that value into source/registry before making it the default. Network 403 is an infrastructure first-RED, never converted into native success. A file/URL published under a commercial mirror is not an allowed source substitute unless independently approved and hash-checked.

## Recommendation

- **Default candidate:** update from 5.2.4 to **5.2.5 LTS after successful precise native regression**, and prove equal material/per-region/identity/clock/rig results with source and hashes.
- **Reference/rollback:** preserve Blender 5.2.4 LTS previous source-pinned run, Blender 4.5.16 LTS original rig work, and 4.0.2 native analytical controls without mutating their branches.
- **Experimental:** use Blender 5.3.1 only when source distribution is pinned and specific features (Cycles dispersion, compositor effects, asset libraries) pass their own independent tests.
- **XPBD challenger:** evaluate against legacy cloth on identical original meshes, isolated flags, fastener closure, negative ease, 72-frame source-safe motion, material/strain/damage and contact/failure first REDs; no blanket replacement. No experimental XPBD outputs qualify independent full-body body-soft-tissue fit.
