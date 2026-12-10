# R13-B — Independent rendered-audio timing critic

Public-original synthetic RDT&E under Stable Character Physical Vocal DLE #143, stacked on R12 #907. This is a separate observer, **not** a mixer, acoustic generator, private character-voice classifier, anatomy validator, or product release.

Three original PCM16 actor WAVs have independently frozen source SHA-256 values, distinct 480-sample constant-amplitude marker patterns, and exact 48 kHz sample clocks. Their scene track starts are 0, 100, 500 ms, yielding expected global marker starts 4800, 14400, 38400 samples. The existing immutable Go Audio Foundry scene owner at `4196d34573dcfc29b9c8a8f027f775d7239951e5` performs actual `Load/Plan/Render` in public CI; R13-B never forks its mixer.

The Go observer checks bounded standard RIFF PCM16 with optional small `LIST/JUNK` chunks, original source WAV SHA and exact marker content, native scene Plan manifest digest, 4s decoded PCM sample count, exactly three observed marker groups, source fingerprint ratios and bounded common-rendering latency (up to 480 PCM samples = 10 ms) with <=12 samples relative jitter. It records nonzero measured latency instead of claiming zero AV delay. A local FFmpeg reproduction of the donor's original filter graph measured +239 samples (~4.979 ms) for all three markers. That reproduction is **filter-only evidence**; hosted native Go evidence is a separate required gate.

First local RED: naive fixed-44-byte RIFF parser rejected a lawful FFmpeg `LIST` metadata chunk. Corrected the bounded decoder; original unit tests now exercise accepted normal chunks and malformed/oversized/duplicate chunks. A separate local edit accidentally temporarily dropped the input verifier, causing a build RED; it was restored before native testing and is unchanged in the committed candidate.

Human/automation/agent entrypoints:

```sh
go test -race -count=1 ./scenecritic
go vet ./scenecritic ./cmd/scenecritic ./cmd/scenecritic-fixtures
go build -o /tmp/vocal-critic-fixtures ./cmd/scenecritic-fixtures
go build -o /tmp/vocal-scene-critic ./cmd/scenecritic
/tmp/vocal-critic-fixtures -out <new-temp-folder>
# Render <new-temp-folder>/scene.json using the PINNED existing Go scene CLI.
/tmp/vocal-scene-critic -expected scenecritic/testdata/frozen-original-markers.json -sources <temp-folder> -wav <scene-output.wav>
```

The independent disposable Python `oracle.py` decodes actual mixed PCM with stdlib `wave`, checks source and Plan digests and measures onset without trusting the Go critic receipt. The separate `mutants.py` modifies actual rendered WAV to introduce 20ms single-actor shift, muted beta, swapped amplitude signature or phantom fourth actor; all must be rejected. Python `-O` must fail closed. No source/media or binary uploads to public Actions.

This test is limited to sparse authored markers, not continuous speech, real auditory perceptual quality, spatial acoustics, physical tissues, animal calls, lip/sip/swallow synchronization, source contact, true person identification or production acceptance. Original source and private #72/21 WAV fixtures remain protected. Draft/unmerged only; no paid/private CI or deployment.
