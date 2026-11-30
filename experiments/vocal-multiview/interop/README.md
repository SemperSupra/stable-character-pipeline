# R08-A: independent external Go acoustic observer — adopt before building

Public source-only cross-branch qualification. The **actual code** calculating PCM metrics and pitch is the already existing Go 
`research/audio-critic-cpu` in [SemperSupra/stable-character-pipeline PR #573](https://github.com/SemperSupra/stable-character-pipeline/pull/573),
exact source revision `2bd16b09aa3acd9e66827e44ecaf732a8f4c4d00` (itself stacked on audio critic #548). No fork, copied Go files, duplicate measurement algorithm, downloaded models or CLI changes.

On a public GitHub Actions CPU runner, use 2 independent checkouts (this R06 child and immutable exact Go donor SHA), build the Go binaries offline using standard Go toolchain, and run the actual independent critic against the *three real R06-generated WAVs*. This workcell validates typed measured rate/duration/peak/RMS/clipping and finds real pitch candidates or **abstains**. It also runs known 160 Hz independent coherent oscillator control and noise/silence/clipping/corrupt-header/timebase/SHA negative controls. All WAVs remain ephemeral within the runner and never get uploaded.

Qualified output is **source-independent signal measurement**, not speaker pitch identity, species verification, calibrated glottal acoustics, authentic speech, mouth morphology, perceptual quality, or clinical inference. The 640Hz avian excitation control exceeds the donor's 70–600Hz search domain; the alien two-oscillator mode does not support a single source F0. Both are forced to ABSTAIN regardless of the heuristic numeric estimate. Human 160Hz mode may be modulation-distorted; any retained F0 is a diagnostic candidate, not an accepted truth.

To run the orchestrator after building the two Go CLI binaries:

```
node experiments/vocal-multiview/tools/make-fixtures.mjs /tmp/vocal-r08-wavs
node experiments/vocal-multiview/interop/verify.mjs /tmp/vocal-r08-wavs /path/to/wavcheck /path/to/pitch-audit
node --test experiments/vocal-multiview/interop/contract.test.mjs
```

Go donor licensing, protected final voice identities, native anatomical model and broader critic/preference proposal #521 are **not** changed. This is bounded synthetic observational RDTE under Physical Vocal DLE #143; downstream private source and acceptance decisions remain held. No GHA private minutes, external models, merge, deployment or release.
