# R9.3 — Blender 5.3.1 stable forward challenger (not default)

Version authority: public Blender DLE #669, numerical #650 and private wardrobe #113. Owner-approved baseline remains independently qualified **Blender 5.2.5 LTS**, official tar SHA256 `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`. This is a separate forward feature branch based on R8 #947 (no merge into R9 native XPBD/legacy branch). No new controller/governance or host installation.

**Blender 5.3.1** was announced **2026-12-08** as a corrective stable update with 67 fixes. The primary release mirror may lag behind the corrective release, but the official [builder.blender.org stable builds](https://builder.blender.org/download/daily/) provide Linux x64 build for source commit `6dba84d904e6`; the official build has a companion SHA256 file. This workcell uses only the exact official stable build URL and SHA sidecar, no untrusted mirror and no floating "latest". First terminal source hash, if obtainable, will be frozen into workflow before any admission.

Two independent source-safe standard-public GitHub Actions jobs:

- **api:** actual 5.3.1 native Principled shader Dispersion Scale, Thin Wall and transmission parameters, anisotropy sockets, XPBD node registration, Geometry Bundles and glTF/USD capabilities. This is only capability inventory; no claim that dispersion works on actual wearables/soft bodies.
- **render:** original synthetic 64×64 Cycles checkerboard behind a transmissive visor-like plane; compare dispersion scale zero versus high at same source/version, print pixel averages, PNG SHA and whether any difference is actually observed. Preserve original mesh and COLLISION metadata. If effect is weak/absent, report it as such; no invented color or optical guarantee, no automatic promotion.

This is research-only. No protected Naomi/Alison identities, third-party textile assets, real medical/spaceflight/armor specifications, paid/private Actions, credentials or releases. No automatic broad LTS version replacement. 5.3 special features remain in separate opt-in mode unless source-hashed, actual native and independent visual/performance results qualify them; preserve owner/asset/rights/material/strain/R009/R014 holds.
