# Garment Foundry R4 — Appearance, bonded coatings, elastic materials and two-way soft tissue

Authority remains **private wardrobe [#113](https://github.com/SemperSupra/stable-character-pipeline-private/issues/113)** and **public numerical [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650)**, with generic soft-tissue system owned by private R014 [#138](https://github.com/SemperSupra/stable-character-pipeline-private/issues/138). This is an *original synthetic-only, reduced-order and source-safe* experimental branch, not an accepted model, new wardrobe controller, identity editor, or authorizer for protected body/medical data. Human, automation, and agent consumers find the same model/test truth in source, Go test output and CI logs.

## Architectural partition — shared body/asset contract; different physics

1. **Appearance:** tattoos, conventional cosmetics and thin pigment/body paint. Skin-bound UV/region/appearance layers, optional multilayer scattering in a future shader. Time-indexed application/removal, region provenance, optical order. Normal nonraised pigment **does not exert cloth forces**; tattoos can be semi-permanent appearance changes, not canonical anatomy. Eyelashes/nails/3D prosthetic makeup may require actual geometry, not only a shader.
2. **Adhered finite coatings:** liquid latex applied to the skin, adhesive prosthetics, thick body paint and films. Explicit thickness, skin-following deformation, normal/shear traction, cohesive peel, cracks, irreversible delamination and possible reattachment only by a new operation. These are **not free-moving cloth** and cannot silently be treated as zero-thickness makeup.
3. **Independent stretch garments:** worn spandex/elastane, latex catsuits, shapewear, compression textiles. Preserve separate pattern, shell, seam/fastener and materials. Simulate negative ease, anisotropic nonlinear tension, pressure and sliding/contact.
4. **Morphology-changing compression:** two-way material–skin–tissue–skeleton coupling. Persistent anatomical identity and underlying canonical body remain immutable across simulation; visible compressed tissue/skin is a **temporary physical state**, subject to recovery. For incompressible volume transport, 3D soft tissue must displace elsewhere, not disappear. No blanket safe pressure/comfort threshold may be inferred from this R&D.

**Classification is by mechanical interaction and thickness, not the name of the substance.** 'Latex' can be a painted/adhered coating or a manufactured independent garment.

## Four independent $0 public CPU RDT&E workcells

- `appearance`: source-bound original linear-light optical compositing, time-dependent makeup overlay and tattoo, noncommutative layer order and fail-closed physical-film/independent-cloth type controls. 72 original appearance frames, no actual 3D render, no measured spectral scattering.
- `coating`: original cohesive-zone film/skin adhesion with scalar mixed-mode peel/shear, monotonically increasing irreversible damage, complete delamination, crack condition, non-healing on unload and analytic fracture energy. NOT a validated adhesive material, finite shell or skin mechanics.
- `compression`: original static 1D bisection equilibrium of nonlinear circumferential garment tension and radial elastic tissue pressure, fixed inner core and explicit volume-preserving *axial compensation proxy*. Independent closed-form linear oracle, 96 morphology/ease/tissue/material combinations, 72 time-indexed canonical-versus-visible body samples, impossible-core and invalid-source fail closed. **Neither actual local skin contact pressure nor 3D morphological realism.**
- `materials`: orthotropic coupled membrane strain-energy/forces with reciprocity/SPD, independent ideal linear 3-treatment inverse and heldout, 36 parameter combinations, nonlinear heldout red-team. Source-specific named fabric preset requires measured data with SHA256/method/unit; this experiment uses synthetic numbers only, **not approved spandex, latex or medical-grade fabric data**.

## Scientific reference/context (not a third-party asset admission)

- [Computational Design of Skintight Clothing](https://users.encs.concordia.ca/~stpopa/res/img/publications_info/2020/Skintightclothing/Runway_SIGGRAPH2020_New.pdf) proposes coupled clothing/body mechanics, rather than a rigid collision body.
- [Calibrated 3D clothing pressure from mesh deformation (2026)](https://www.mdpi.com/2673-7248/6/3/91) distinguishes model forces, projected skin-normal loading and actual physical-pressure calibration. Do not equate Blender radial clearance with body pressure.
- [Hybrid FEM compression stocking study (2026)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12920784/) highlights garment material, fabric architecture and anisotropy.
- [Practical Appearance Model for Foundation Cosmetics (2024)](https://doi.org/10.1111/cgf.15148) motivates specialized multilayer optical treatment rather than cloth FEM for makeup.

## Execution and gates

`cd research/garment-r4-coupled-skin-20261210 && go test -count=1 -v ./... && go vet ./...`. Independently run each lane by its import path. CI executes exactly **four nonoverlapping jobs** on standard free public GitHub Actions `ubuntu-24.04`, exact PR head with read-only checkout. No downloaded data, secrets, private media, private Actions minutes, artifacts or dependencies beyond Go stdlib. Declared outcome: source-original **PASS_NARROW** only after actual hosted job logs and independent source review, never production physiology/fabric acceptance.

**STOP/HOLD:** Native soft-tissue FEM, MHR/MPFB body rig+volume preservation, actual 3D contact and pressure field, realistic stretch recovery, coating/wet chemistry/adhesion calibration, named material/specimen rights and data, facial cosmetics BSDF, tattoo UV binding onto privately protected identities, three-audience runtime, owner/independent acceptance, any CPE identity promotion and release. Keep parent #940 mesh non-convergence and #912 >100% high-strain failures visible.
