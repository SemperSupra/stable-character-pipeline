# Vocal Foundry R10 — source-neutral sample-clock adapter

**Status: original public-safe research; NOT REAL PHYSICAL VOCAL ENGINE ADMISSION, NOT SCIENTIFIC ANATOMY.** This is an add-on to the existing Audio Foundry and R09 `vocal_crossworkcell_admission.v0`, **not** a new generator, control plane, scheduler, model store, or renderer.

## Why it exists

Two original synthetic research families use different temporal semantics:

- A *sample-start* source represents state before sample `i` is processed, so its physical effective time is `i/sampleRate`; the 3s R06 toy timeline can include a terminal visualization-only state at sample 144000.
- A *sample-end* source represents state **after** sample `i` is processed, so its physical effective time is `(i+1)/sampleRate`; a 2s 48 kHz source sampled every 240 samples has **400 state observations** at indices 0..95760. This does **not** prove a t=0 state. At 20 fps, frame 0 must HOLD, while frame 1 at PCM sample 2400 uses the last admitted state at index 2160, effective sample 2161 (age=239).

The adapter explicitly refuses to invent an initial physical state, interpolate beyond the available evidence, turn an after-sample observation into a start-sample observation, or coerce a two-second source into a three-second scene. A future private source-owned integration may have a separate physically justified initial-state witness and may then admit frame 0; that is not present here.

## Authority and privacy

The public source contains **only original synthetic fixtures and a generic interface**. It does not import the protected Physical Vocal v0 Go engine, its source archive, 21 private regression WAVs, voice identities, private character settings, any anatomical mesh or recordings. This workcell does not authorize public runner access to private output. A private implementation must independently pin its source/21 SHA manifest and run all private data inside an admitted private/sovereign worker.

## Three audience operation

A human can read the receipt status and explanatory hold reason. Automation can run `go test -race -count=1 ./...` and `go vet ./...` from this folder. Agent/developer can run `go run ./cmd/vocal-clock-adapter -h`; the CLI takes `-manifest`, `-wav`, `-expected-source-id`, `-expected-version`, `-expected-sha256`, `-frame`, `-fps-num`, `-fps-den`. It reads bounded local-only bytes, rejects duplicate or unknown manifest fields and emits a typed JSON receipt or fails closed with status 3. No network, non-stdlib Go dependencies or secrets.

**Interface limits:** source IDs and SHA must come from an independent authority, not the untrusted envelope; only exact single RIFF PCM16 mono WAV 48 kHz with 44-byte header is admitted. A more general WAV donor may be added after independent rights/format qualification. Current science status always unqualified. The `Admitted` object is an immutable copy and has the only exported frame-resolution method; callers cannot obtain a READY projection before evidence validation.

## Critical-path handoff

1. Public GHA: validate original 2s synthetic sample-end fixtures and 3s sample-start fixtures, all hostile controls, offline Go race/vet, and CLI negative checks. Do not copy private source into CI.
2. Private authorized actor: from exact protected Physical Vocal source and owner DLE, map actual output into this **private** envelope, compare the original 21 SHA fixtures, check origin/terminal state semantics and first-frame HOLD, and validate real scene audio/visual receipts. Do not assume a `source_id` string proves speaker identity.
3. Independent critics then inspect actual waveform vs state + visibly changing geometry; physics and human acceptance are separate gates. Merge/release/deploy remains held.

## R04/R10 same-event binding seam (draft, source-only)

`BindObservedTake` (see `take.go`) consumes a typed take descriptor whose JSON-marshaled SHA256 is supplied independently by the source-owned event producer, the full typed R10 envelope and actual WAV/video bytes, and exact R04 observation bytes with an independently supplied observer SHA256. The descriptor identifies scene/take/entity/region/event, source revision, exact audio envelope and video hash. Use the existing R10 `Admit` and `FrameAt` gates; never equate 48k rate/duration with a common event. This seam currently admits only the R04 two-second, 24fps, 48-frame profile. Frame zero for sample-end remains HOLD, not invented state. Actor/region mapping is source-declared, not independently recognized. No new CLI or renderer; Go callers can consume the typed receipt. `go test -race -count=1 ./...` runs the new test families, using existing synthetic PCM fixtures and deliberately fabricated video/observer bytes to test the binding boundary, not media validity. Actual same-event generation, independent observer pin issuance, source-owned scene/event and R09 manifest correspondence, actual decoded media and anatomical/physical/perceptual qualification remain separate next gates. Never compute the expected take or observer pin from the supplied untrusted inputs in production; tests generate their own pins solely as test authorities. No private assets or source allowed here.
