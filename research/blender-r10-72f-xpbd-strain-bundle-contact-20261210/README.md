# R10 — 72-frame native XPBD / legacy material-strain and bundle-contact holdouts

**Owners:** canonical WoW from `SemperSupra/engineering-governance-private`, Blender version [#669](https://github.com/SemperSupra/stable-character-pipeline/issues/669), garment numerical [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650), private wardrobe [#113](https://github.com/SemperSupra/stable-character-pipeline-private/issues/113). This is an additive independent child of [R9 #948](https://github.com/SemperSupra/stable-character-pipeline/pull/948), not a new controller/solver, no protected identities or commercial textiles.

R9 actually executed an original 12-pin, 12x12 cloth grid for 32 frames with Blender 5.2.5 LTS legacy CLOTH and experimental Geometry Nodes XPBD. The native solver actually moved the mesh and reacted to a source-original collider; XPBD max pinned drift was **0.542945 mm**, legacy essentially zero. This does **not** make either solver superior, due to different model/parameter defaults.

Five deliberately independent $0 public Ubuntu Blender5.2.5 CPU workcells:
1. `xpbd-n12-pin1`: 72 frames on the same grid at hard pin weight=1 and physical spherical collider ON/OFF, source-frozen derived script. Full-frame edge strain, pin drift, sphere-vertex clearance, per-frame extreme metrics and complete trace SHA.
2. `legacy-n12-pin1`: same geometry/clock, legacy cloth reference, separate physics and output.
3. `xpbd-n16-pin1`: heldout 16x16 spatial resolution to falsify mesh-independent conclusions.
4. `xpbd-n12-pin05`: heldout pin weight 0.5. Official Blender manual specifically says lower than 1 permits soft pinning; this challenges whether pin semantics are actually carried by the source asset.
5. `bundle-contact`: original Geometry Bundle float value changes an **evaluated** support plane's height, then native Blender CLOTH drops on the support. Four treatments: signal0 visible+collider, signal1 visible+collider, signal1 invisible+collider, signal1 invisible+NO collider. Tests physical geometric response and the difference between design visibility and active mechanical collision, **not** physical strength/stress of an armor plate.

### Source, versions, executable reproduction

No direct editing of parent R9 sources. Instead, `framewise_challenger.py` opens exactly the parent file `research/blender-r9-xpbd-hybrid-materials-20261210/native_cloth.py`, verifies its immutable git blob, and performs an explicit audited in-memory rewrite of only **pin weight, mesh density, frame count, cache end and frame sample list**. The resulting source is compiled in memory; no claims of byte-identical physical configurations beyond those changed controls. Original high-level XPBD asset remains official bundled. `bundle_contact.py` imports the exact parent `geometry_bundles.py` and uses its same generated typed bundle node graph.

Run from repository root with exact official pinned Blender **5.2.5 LTS**, official tar SHA256 `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`, using:

```bash
blender -b -t 2 --python-exit-code 12 --python research/blender-r10-72f-xpbd-strain-bundle-contact-20261210/framewise_challenger.py -- --solver xpbd --density 12 --pin-weight 1.0
blender -b -t 2 --python-exit-code 12 --python research/blender-r10-72f-xpbd-strain-bundle-contact-20261210/bundle_contact.py
```

All jobs execute via standard GitHub Actions public `ubuntu-24.04`, read-only source checkout, exact head. Source SHA and official archive hash verified before execution. Logs include machine-readable receipts. No private GHA minutes, protected identities, model weights, media, payloads, confidential keys or paid cloud.

### Qualification contract / explicit holds

A mathematical PASS means only the original fixture executed its bounded negative controls: actual evaluated 72-frame positions, finite source-rest edge strain, pin drift and physical collider ON/OFF contrast, or actual bundle geometry-to-collision influence. **Important:** even when result meets its minimal anti-fake thresholds, physically meaningful strain/contact tolerance may FAIL. Inspect time series and report material/pinning holds independent of the job conclusion; don't promote from an arbitrary clamp. Remaining: full 3D human body/skin soft tissue, self-/continuous contact, validated XPBD residual error (manual says <=1 desirable), tearing/rehealing, mixed fasteners, non-linear material calibration, designer visual parity, 3-audience APIs, CPE, release, actual armor/suit safety. Existing #912 >100% strain and R3 #940 mesh non-convergence still HOLD. Blender5.3.1 forward optical experiments independently owned and not this branch.
