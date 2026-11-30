# Vocal multiview — independent synthetic RDTE workcell R06

Owner workcells: [Physical Vocal #143](https://github.com/SemperSupra/stable-character-pipeline/issues/143), [direct 2D/3D #527](https://github.com/SemperSupra/stable-character-pipeline/issues/527) and [Audio Foundry #9](https://github.com/SemperSupra/stable-character-pipeline/issues/9). Inherited owner-holds include no merge/release/deploy, no private voices or protected source in public CI, no physiological claims, and no unnecessary paid/private runners.

A standalone **illustrative** cross-view and actual-audio reference implementation. One deterministic sample-clocked source state drives three renderers and an offline synthetic WAV. It is not wired to the private Physical Vocal v0 generator or its protected 21 historical WAV fixtures. It implements **no inverse anatomy estimation, vocal tract acoustics solver, species-accurate anatomy, CFD, FEM, geometry pressure field, source identity, or actual speech**. The 3D surface is a generic procedural acoustic tube mesh only, not a reconstructed human/avian airway. The dual avian source is an acoustic oscillator proxy, not proven syrinx anatomy. The alien state is fictional.

## Run, view, and validate

From the repo root, with Node 18+ and Python 3:

```sh
node --test experiments/vocal-multiview/core.test.mjs
node experiments/vocal-multiview/tools/make-fixtures.mjs /tmp/vocal-multiview
python3 -m http.server 8000 --directory experiments/vocal-multiview
```

Visit `http://127.0.0.1:8000/`. Use the source selector, Play, timeline, three concurrent views, 3D yaw/pitch and Save WAV/JSON. Opening as `file://` may block ES module imports; use localhost. The page uses no external network libraries, no microphone, no saved real voices and no autoplay. EN/DE/TH control localization is implemented; independent translation, screen-reader, mobile HIL and true biomechanical accuracy are **not** verified. WebGL failure is explicitly reported. Tested audio is PCM16 mono 48 kHz 3 s, and each trace contains 601 frames at exactly 240-sample/5-ms intervals. The snapshot format is `vocal_visual_trace.v0`; it does not replace existing `scene_audio.v1` or Physical Vocal state.

Public-free-runner tests should validate exact WAV headers, sample rate, length, peak, semantic labels, fail-closed unknown modes and non-finite clock, deterministic output hashes, and each frame's positive area; then use independent Python WAV/JSON inspection as a negative-source oracle. Large WAVs remain ephemeral in CI by default (no public artifact upload). No private minutes or private character assets.

## Integration and hard unknowns

* `stateAt()` is a **projection experiment**. Reuse the established authoritative Physical Vocal frame/config when a separately admitted source adapter is approved; never invent anatomy from a generic WAV.
* Compare VTL/COVTL, CHIMERA, Pink Trombone, diffTLM, ArtiSynth and rights-cleared MRI independently, pin SHA, record exact license and tool/weight checksums. No third-party code is copied into this workcell.
* Replace proxy generators with adapters before scientific, intelligibility or species-realism acceptance. Keep input geometry uncertainty and independent truth labels for simulated vs measured flow/pressure. Normalize scene time with sample indices, never float milliseconds as authority.
* Next critical-path transaction: source admission and integrated generator/trace/critic/scene/WAV/UI test on original v0 source; do not promote this isolated visual toy as product completion.
