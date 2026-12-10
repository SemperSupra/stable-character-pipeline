# R5: Speculative / smart garment-material RDT&E

**Authority:** private wardrobe [#113](https://github.com/SemperSupra/stable-character-pipeline-private/issues/113); source-safe public numerical [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650); R014 soft-tissue physics remains independent. This is a bounded *research reference* using original synthetic values, NOT a new wardrobe controller, production material database, 3D shader, native Blender cloth qualification, commercial fabric/specimen admission, or a revision to R4's anatomical state.

## Architecture / design decision

A material has **orthogonal property families**: deforming mesh/constitutive mechanics, optical/spectral BSDF, surface/coating states, distributed sensors/actuators/energy and resources, damage/healing/topology, world effects, provenance, source/model and time. Its display or fictional capabilities cannot silently modify its physics, or vice versa.

Reality levels are **grounded** (measured and bounded; no unverified numbers), **extrapolative** (plausible mechanism/hypothesis with unqualified parameters), **fictional** (explicit art-directed exceptions outside physical laws). A material can mix levels by property (e.g. mechanically calibrated elastic cloth + fictional optical cloak). Use capability-local reality tags, not only one global material flag. No fictional override may be advertised as measured physics. Canonical wearer identity remains unchanged by scene rendering or material phase.

The same garment can move through states: damaged→healing→repaired, transparent↔opaque, active camouflage ON/OFF, visible/thermal cloaking with separately authored states. Different wavelength, viewing angle, polarization, time or regions may produce seemingly contradictory properties *without* contradiction. "Transparent" and "invisible" are different: transparent fabric lets light through but may remain reflective/refractive and cast shadows, while the fictional cloak may replace/redirect photons and alter selected sensor/occlusion channels.

## Four independent Go stdlib DOE workcells

- `healing`: Original damage/heal with explicit energy/reagent ledger, stimulus, rate and fatigue, cycle/time tests, intrinsic and extrinsic/capsule policies. A fictional instant reconstitution bypass is **explicitly** tagged `fictional`. No topology restoration/texture/structural strength or chemical proof.
- `spectral`: Explicit finite multi-band transmission/reflection/absorption with energy balance, angle-dependent simple reference, reversible switching requiring an energy budget, several 72-frame state cycles and adversarial impossible optical parameters. Not real electrochromic/material optics, polarization, scattering or native path tracing.
- `cloaking`: Single-camera finite-energy active background camouflage versus multi-camera parallax/hidden thermal+shadow negative controls, and expressly fictional `all-sensor` override with separate property flags. No universal cloaking claim from alpha=0, no emitted photon model, optics solver, actual native render or technical recipe.
- `contracts`: Capability-local reality/provenance and world/mesh effects. Rejects same-view/same-band/same-time opaque+transparent grounded contradictions and zero-mass finite-stiffness claims; allows different bands/views/time and explicit world overrides only if `fictional` with declared exception. No second DLE/ontology/engine; only a test-local validator for the observed failure.

## Research-derived candidate mechanisms (not execution dependencies)

- Self-healing coatings/polymers: [2025/26 mechanisms review](https://pmc.ncbi.nlm.nih.gov/articles/PMC13394266/), [2026 natural-fiber composites](https://www.tandfonline.com/doi/10.1080/15440478.2026.2699941) (capsules finite-use; reversible bonds may need stimulus).
- Smart optics: [stretchable self-healing electrochromics](https://www.sciencedirect.com/science/article/pii/S1385894724045959), [mechanically switchable-opacity elastomers](https://pubs.acs.org/doi/10.1021/acspolymersau.6c00032), [visible-opaque IR-modulating fabric](https://pubs.acs.org/doi/10.1021/acsomega.5c10457).
- Bounded optical cloak literature: [intelligent metamaterial cloaking limits](https://onlinelibrary.wiley.com/doi/10.1002/adom.202502356). No claim that these demonstrate unrestricted 3D wearable visible invisibility.

## Execution

Run `cd research/garment-r5-speculative-materials-20261210 && go test -count=1 -v ./... && go vet ./...`. Four independent exact-head `ubuntu-24.04` source-safe public GHA jobs, read-only checkout, no new package dependencies, no private paid Actions, identity meshes/media, passwords, licensed source copies, or training data. Preserve first-RED, actual job-log evidence and revisions in existing #650/#113.

**Physical holds:** named material parameters measured + rights, real nanofabric topology and volume healing, energy sources/thermodynamics, renderer multi-view spectral/parallax tests, texture/UV continuity, shadow/refraction/interreflection, thermal/radar channel coupling, human/body-fit and soft-tissue interaction, future model/training, independent critic, CPE, release and source protections. A PASS_NARROW for mathematical synthetic fixtures MUST NOT be promoted as physically possible nanotechnology or actual invisibility.
