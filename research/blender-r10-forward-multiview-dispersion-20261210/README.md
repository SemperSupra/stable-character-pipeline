# R10 forward — Blender 5.3.1 multiview dispersion and render-repeat controls

**Authority:** canonical WoW plus version [#669](https://github.com/SemperSupra/stable-character-pipeline/issues/669), numerical #650, private wardrobe #113. Child of independently source-pinned forward R9 [draft #949](https://github.com/SemperSupra/stable-character-pipeline/pull/949), exact base `78f2afb2e7018cc94b3fa6889e4bbc7f7e9817d0`. Keep **5.2.5 LTS** as the new source-safe default; **5.3.1** remains a *separate opt-in rendering challenger* and is NOT accepted as production or physically accurate visor material.

R9's original zero-thickness plane produced no center-pixel difference with Dispersion Scale enabled, despite separate image hashes. A solid refractive sphere with high IOR/low Abbe and full 64×64 RGB evaluation then produced normalized RGB RMS 0.06280 and 2971 individual channel changes >0.01. The bounded R10 next gate tests **observer viewpoint dependence** and separates optical effect from native stochastic rendering noise.

Three independent public free-tier original-only Blender 5.3.1 CPU jobs at orthographic camera shifts **-0.35, 0, +0.35 m**; each renders 64x64 Cycles with:
- original procedural checkerboard **without** the refractive sphere (background control);
- original refractive sphere **with Dispersion Scale=0**;
- identical same-state Dispersion Scale=0 repeat to measure native per-render baseline noise;
- same source with Dispersion Scale=1, no other shader change.

Each case computes full-frame RGB RMS between off/on, same-state RMS, and count of channels that change >0.01, plus SHA-256 of all four ephemeral original PNGs; fail-closed if optical change is not distinguishable from same-state noise or if mechanical mesh/collider disappears. Higher-sample rendering helps characterize wavelength sampling noise; still **not** physically measured spectra, camera/sensor cloaking, articulated visor, actual garment or certified protection.

Source executable: `blender -b -t 2 --python-exit-code 12 --python research/blender-r10-forward-multiview-dispersion-20261210/native_multiview.py -- --view=0.35`. The R9 forward module is loaded only as an exact source-pinned reusable producer, without modifying its code; checkout pins original R9 glTF/visor script git blob SHA. Official stable Blender5.3.1 build source commit `6dba84d904e6`, SHA256 `6ba1278e239482c1e0898fff2d6ab668dadbeb0fcd853b2da141fed3839e4d4d` checked against official buildbot same-build sidecar. Workflows cannot use untrusted mirrors or private Actions minutes; a CDN 403 is an execution/environment first-RED, not a feature result.

**STOP/HOLD:** Real optical dispersion measurement, reflection/shadows/viewpoint-dependent concealment, radiation/IR, finite film/visors, soft-body/contact, protected identities, wearable garment material, source rights, production versions, 3-audience APIs, CPE, release and merge. A PASS only warrants original Blender5.3.1 multiview visible-rendering qualification.
