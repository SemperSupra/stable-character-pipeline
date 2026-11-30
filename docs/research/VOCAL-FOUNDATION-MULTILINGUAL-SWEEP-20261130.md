# Vocal Foundry R06 — global prior-art sweep and forward/inverse 2D–3D execution plan

**2026-11-30 | DISCOVER / PLAN / independent research fixture only. NOT an accepted product release.**

## Source of authority and current state

- Parent: [public Audio Foundry #9](https://github.com/SemperSupra/stable-character-pipeline/issues/9); owning Physical Vocal [#143](https://github.com/SemperSupra/stable-character-pipeline/issues/143); forward/direct interactive views [#527](https://github.com/SemperSupra/stable-character-pipeline/issues/527), existing novice UI [#526](https://github.com/SemperSupra/stable-character-pipeline/issues/526), respiration / non-speech modes [#582](https://github.com/SemperSupra/stable-character-pipeline/issues/582), critic research [#521](https://github.com/SemperSupra/stable-character-pipeline/issues/521). Private selected voices/rights [private #34](https://github.com/SemperSupra/stable-character-pipeline-private/issues/34). Governed by adopted [Way of Working](https://github.com/SemperSupra/engineering-governance-private/blob/main/WAY_OF_WORKING.md).
- Current protected physical-source draft [private #72](https://github.com/SemperSupra/stable-character-pipeline-private/pull/72) at `a22ecfa147fc26ccc3f45ff520d2de7045627a4c`: **open/draft/unmerged** 2026-11-30. Historical 21 deterministic locally qualified 48 kHz 2-s synthetic fixture WAVs; later DLE claims real 3-stem scene rendering qualification; no biologically calibrated speech. Do **not** treat these as scientifically accepted or portable public source.
- Public synthetic work spans independent branches/PRs: octave critic #573, continuous-delay #574, EN/DE/TH novice Voice Workbench #577, signed respiratory contracts and 17 synthetic previews #583/#584, public respiratory UI #634 and browser #635. Evidence recorded in original DLE, including source/head/CI and residual caveats. No single qualified integrated chain binds real private #72 to the public respiratory/critic/workbench branches.
- Public Audio Foundry R5 #775 remains independent of this vocal R06 research. Do not edit actors' owned source/PR heads. Human Audio2Face/face adaptation remains deferred on parent #9 (vocal organ geometry/educational 3D scope is distinct; do not reactivate Audio2Face).

## Owner intent recovered

Build a reusable **vocal-production system** for human, animal, fictional alien and engineered/mechanical sources, producing sound *and* an instrumented explanation of how the sound is generated. Show synchronized **2D sagittal or source-organ views, 2.5D cross-sectional/branch and pressure-area views, and actual constrained 3D organ/surface models**, with timeline/keyframes and selectable structures. Distinguish physical source, respiratory energy, articulation, acoustics, tissue biomechanics and radiated sound. Support synthesis and inverse audio-to-possible-anatomy inference as separate modes. Preserve diverse human/animal morphologies; a bird syrinx is not a human glottis, and a mechanical or fictional oscillator needs no forced human anatomy.

## Multilingual search method and outcome

Queries executed in **English** (articulatory inversion, animal syrinx, FSI), **German** (Stimmtraktmodellierung, Sprachsynthese), **French** (modélisation du conduit vocal, synthèse articulatoire), **Spanish** (síntesis articulatoria, tracto vocal), **Chinese** (声道建模, 发声器官, 三维仿真), **Japanese** (音声生成, 調音, 声道 3D), **Korean** (발성 기관, 성도 모델) and **Thai** (แบบจำลองทางเดินเสียง, การออกเสียง). Search outcome: strongest verified new reference implementations are German/English and French-linked; Argentine/Spanish birdsong literature is valuable. Other language queries supplied concepts/terminology, not independent qualified new donors. No unsupported claim of worldwide completeness or of coverage of every species/language.

## Source candidates — verified claims are **upstream claims**, not our acceptance

| Donor / source | Why important | Rights + execution posture | Risk and next falsifier |
|---|---|---|---|
| [VocalTractLab 2.4](https://vocaltractlab.de/index.php?page=vocaltractlab-download) (official release 2025-12-05) | Articulatory parametric 3D human surfaces, glottis, formant/acoustic engine, 2D control / area functions; special VTL3D 3D acoustics | **GPL**, source plus Windows GUI/API; isolate behind versioned CLI/file boundary unless counsel approves coupling | Human-specific. Compare at same vowel, sound, mesh and rate with independent oracle; no GPL-source copying into non-GPL code. |
| [Pink Trombone](https://www.w.imaginary.org/program/pink-trombone) | MIT interactive source–filter, tongue/velum/lips UI and cheap browser CPU proxy | MIT; inspect exact code/release provenance | 1D waveguide is not 3D tissue model; challenge inverse area and fricative realism. |
| [ArtiSynth vocal tract](https://www.artisynth.org/Demo/VocalTractModel) | Nonlinear glottal sources, anatomy, nasal coupling; integrated tongue/jaw/hyoid FEM demos | Research/reference; re-check component asset + source redistribution rights | Cost and parameter identifiability; test one restrained geometry, mechanics and acoustic state. |
| [COVTL](https://github.com/FBerthommier/covtl-pipeline) (v1.2.1 claimed in current README) | Multi-language phonetic input -> 400Hz `.tract` 19+11 parameters -> 44.1k WAV and sync sagittal MP4; expressive/coarticulation | GPL-3.0-or-later, third-party lexicons mixed rights | Huge direct integration value; baseline synchronization/drift, langs (de/en/es/fr/it/pt only; TH not provided), sample clocks and speech quality. |
| [tt2-vtl-pipeline](https://github.com/FBerthommier/tt2-vtl-pipeline) | Common `.tract` comparison of VTL, COVTL, TensorTract2 neural backends; reports | GPL and separate noncommercial TensorTract2 portions; source/weights/license not merged | Data leakage; independently confirm checkpoints and neural license restrictions. |
| [diffTLM](https://github.com/echen01/diffTLM), NeurIPS 2026 | GPU differentiable acoustic tube, turbulence consonants, inverse tract shape from audio, WebGPU demo | MIT code, GPU path and scientific training controls | **Inverse is nonunique.** Validate on held-out *known synthetic* shapes; compare latency, errors, out-of-domain abstention. |
| [CHIMERA](https://github.com/soundworkshop/chimera-vocal-synth-mpe) | MIT Rust/WASM engine with source models, 2D gesture controls, 3D display, singing/beatbox and bird/seal/alligator/elephant research modes | MIT code; Bun and Rust toolchain; does not imply adopting Rust in our Go deployables | Claims require exact SHA + run, independent wave/visual sync, species evidence. Candidate *adapter*, not replacement for stable Go. |
| [Browser Vocal Tract Lab](https://github.com/chiranjeevi-sagi/vocal-tract-lab) | MIT self-contained WebGL inverse 3D display with explicit measured/estimated distinction | MIT; no network for imported audio according to upstream | LPC→area and shape underdetermined, weak fricatives/noise; blind synthetic shape recovery or abstain. |
| [BirdSongs](https://github.com/saguileran/BirdSongs) and [Lyrebird](https://github.com/sha5b/Lyrebird) | Mindlin–Laje syrinx, motor gestures and bird-call comparison; source mechanics taxonomy | Exact project/media/data licenses need inspection | Species fit is not organ truth; source rights, parameter priors and reference leakage. |
| [USC Long Single-Speaker rtMRI](https://sail.usc.edu/span/single_spk/) (2026) | Time-aligned real MRI + sound; roughly hour-long single speaker | Request/gate and dataset license before download or public use | Critical anatomy accuracy oracle only if rights granted; narrow demographic domain. |
| [ArtSpeechMRIfr](https://artspeech.loria.fr/artspeechmrifr-database/) | French audio, 2D/3D vocal tract and annotated outlines | Availability/permission unclear; site describes future release | Source admission and ethical consent; do not assume data publicly usable. |
| [2025 full tract inverse reconstruction](https://www.isca-archive.org/interspeech_2025/azzouz25_interspeech.html) | Real-time MRI audio→full contours, reports test RMSE 1.65mm | Paper only, code/dataset terms require inspection | Domain transfer and uncertain inverse; use research evidence not a universal promise. |
| [2026 dynamic 3D vocal-fold MRI](https://www.sciencedirect.com/science/article/pii/S0939388926000048) | New direct 3D fold motion visualization technique | Paper available, raw measurement rights unknown | Strong future fold kinematics reference, not cheap generative engine. |

## Single-state multi-view contract (architecture proposed; source-neutral)

```
VocalActor / anatomy identity + rights, organ graph, material/DoFs
           + MotorGesture timeline (phonemes, notes, calls, nonvocal events)
           + Excitation topology (glottis | paired syrinx | artificial | multi-source)
                   |
       Canonical sample-clocked VocalSystemFrame (units + origin + confidence)
          /            |                  |              \
  excitation+duct  2D anatomy       2.5D A(x,t),       3D geometry,
  acoustics WAV    cross-section    branch/tissue      constrained rig
       |                \                |              /
   independent          all three derive from same frame-sample identity
   numeric+human critics               |          projected not measured label
       |                        animations + provenance
  scene_audio.v1 stem          A/B + trace + source/rights SHA
```

Minimal frame fields: schema/revision; `sample_rate_hz`, integer `sample_index`/duration; anatomy ID/version, topology/coordinate frames; articulator DoFs and constraints; exciter-specific phases/flow/pressure/geometry; route and cavity/branch graph, `A(s,t)` and uncertainty; source/material solver identity; `measured | physically_simulated | estimated | illustrative | unsupported` per observable, acoustic sample/source IDs and digests; EN/DE/TH/Latin labels when applicable; source rights/classification. Keep identity anatomy, transient articulation, mesh visual state, actual solver state and model claims **orthogonal**.

**Invariants:** No frame-to-audio float-ms drift; use `t = sample_index / sample_rate_hz`. Geometry and audio must reference same frame/source; verify exact onset, no interpolation across discontinuities. 2D silhouette **cannot uniquely imply** 3D area; 2.5D `A(s,t)` **cannot uniquely determine** 3D anatomical surface. An inferred/synthetic flow heatmap must never be labelled *measured* pressure. Species topology should be typed rather than forcing human joints onto syrinx, insect tymbal, frog sac, or imaginary biology. Numerical solver must obey stability, passivity/energy budget where applicable, validated branches, no invalid negative areas or self-intersection; respiratory drive distinct from local constriction pressure.

## Parallel batch plan, gates and role allocation

**Independent now — public, no protected source:**

1. **R06 multiview source-neutral synthetic fixture:** this PR's `experiments/vocal-multiview/` has same 48k sample clock, 240-sample state trace, 2D, 2.5D and real 3D procedural mesh (WebGL or CPU-projected fallback); 3 synthetic teaching modes, actual 3s PCM WAV/JSON and negative controls. It deliberately **does not** implement science, source model integration, or the real product UI. Public free-tier GHA test is scoped synthetic only. Local exact test evidence and hosted receipts must be distinct.
2. **R06 donor license/source/bakeoff:** pin source commits and third-party asset licenses before acquisition; qualify VTL vs Pink Trombone vs CHIMERA on tiny *original synthetic* controlled shapes/sound, try COVTL `.tract`/WAV/video sample clock. No pretrained weights/public human data without consent or license.
3. **R06 inverse critic:** diffTLM/Pink Trombone/VTL learn/reconstruct only original known ground-truth synthetic tract shapes first. Report error distribution, physically invalid estimates and abstentions; do not equate good audio similarity to unique anatomy.
4. **R06 species/organ ontology:** smallest typed graph covering human larynx/tract/nasal branch, avian paired syrinx, generic artificial exciter and fictional mechanisms, with provenance, no fabricated organism-level realism.

**Sequential acceptance critical path:**

A. Sovereign private actor reads #72 exact head and 21 regression fixtures, develops a narrow source adapter without exposing protected identities/source; owner/custody checks. B. Existing public typed respiratory, critic, sample-rate and scene package accepted as adapters and tested at exact parents/head. C. Integrated pinned generator→WAV+state→critics→`scene_audio.v1`→2D/2.5D/3D UI/agent JSON under same sample clock (with source/visual truth labels). D. Real human listening, accessibility EN/DE/TH, mobile/browser, perceptual/biomechanical research calibration and owner release hold. 3D tissue FEM and inverse speech-derived anatomy are **later** unless the simple tube fails the decision oracle.

**Trade-offs:** Go core and native source contract minimize deployments and preserve existing work; isolate GPL/VTL and Python/differentiable GPU donors behind process/file interchange; optionally run small MIT Rust/WASM CHIMERA in stand-alone benchmark, not as mandatory Go dependency. CPU cheap 1D/2.5D handles online previews; high-fidelity full 3D FEM + optimization require much heavier GPU/CPU and should be selectively offline, never the mandatory path. Browser rendering is a view, not a second physics authority.

## Acceptance and known unknowns

- P0.1: one owner-authorized exact-integrated **real** source input and recorded waveform + trace + scene, hashes and provenance; three audience parity and audible A/B; public source-safe runner qualifications without private assets. Currently **NOT QUALIFIED**.
- R06 isolated research proof: three distinct original audio modes; source sample-clock parity for all views; raw 2D/2.5D/3D explicit approximate semantics; deterministic state & WAV hash; headless screen can inspect 2D/2.5D and CPU 3D projection; WebGL hardware-specific behavior still must be tested; no clinical/anatomical conclusion.
- Future science: MRI/EMA calibrated geometry and organ materials/DoFs, glottal/avian source validity, flow/pressure energy, 3D shape RMSE and human auditory judgments from rights-clear data; inverse uncertainty; cross-rate sound/perceptual accuracy. **NOT QUALIFIED**.
- Blockers: protected #72 integration/source admission, multiple open stacked PRs, actual selected voice custody, downstream release authority, accurate 3D organ topology per species and donor rights, WebGL/iPhone/VoiceOver live checks. Continue disjoint source-safe research inside held boundaries; do not merge, release, deploy, use paid/private GHA, publish protected voices, or claim physiological accuracy.
