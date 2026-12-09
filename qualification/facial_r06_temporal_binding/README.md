# R06 independent source-to-video temporal custody experiment

**Authority:** [private Facial Performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220). **Parent:** [original synthetic native activity draft #880](https://github.com/SemperSupra/stable-character-pipeline/pull/880), pinned starting head `c18669bc22d7ff52d3911b6cde8b6d50273614c1`. This is a separate synthetic workcell, not an edit to the parent producer/observer, a new product schema, or MVP acceptance.

## Problem and falsifier

The parent `observe_independent.py` checks H.264, 24 fps, 48 decoded frames, 256×256, moving-frame uniqueness, PNG-view count, GLB structures, source clock trace and saved Blender readback. It does **not** link each H.264 frame to the corresponding source PNG in temporal order. A reordered 48-frame H.264 movie with identical codec, dimensions, fps and frame count could still satisfy those structural tests if sufficiently diverse. This hypothesis is source-inspected; it is **not** a claim that the original parent native movie was tampered with.

The new self-contained Go program verifies ordered PNG SHA256 custody, rejects unexpected frames/symlinks/dimension changes, re-encodes with a frozen **single-thread** `ffmpeg`/libx264 recipe and compares full MP4 SHA256 against the candidate. A matching deterministically encoded movie supports **exact ordered-source preservation on the same encoder runtime**. A mismatch is typed `HARD_RED_OR_UNKNOWN_ENVIRONMENT`, not proof of malicious modification: differing FFmpeg/libx264 versions/build options/threading or metadata can explain divergent bytes. No permissive pixel-similarity threshold is used.

Run with source-only files and an admitted equivalent encoder, e.g. from this directory:

```sh
go run . -frames /absolute/frames -video /absolute/film.mp4 -count 48 -fps 24
go test -race -count=1 -v ./...
go vet ./...
python3 observe_independent.py
```

The reproducible test fixture uses **only original invented animated gradient PNG frames**, FFmpeg, Go stdlib, and independent Python stdlib PNG generation. Two public CPU jobs challenge a valid 48-frame film against reversed chronology, two exchanged frames, incorrect source, extra/missing frames, and an independent 48-frame reversal retaining H.264/24fps/dimensions/frame count. Standard JSON receipt surfaces source timeline digest, received/re-encoded video digest, encoder version and explicit scientific limitations. This is the human, deterministic automation and agent interface; a nonzero process exit is the fail-closed signal.

## Qualification limits and transfer gate

- The parent #880 uses `libx264 -preset veryfast -crf 27 -pix_fmt yuv420p` **without explicit single-thread pinning**. This standalone experiment intentionally adds `-threads 1` for deterministic evidence, so it CANNOT be asserted equivalent to parent source/video and **must not** be run on #880 artifacts to declare tamper detection without separately reconciled producer recipe/runtime and frame-by-frame source custody.
- No native Blender source video/media was downloaded or re-encoded in this workcell. It does not validate Blender render correctness, eyes/tongue/face anatomy, actual yawning or sleep, audiovisual lip sync, real identity rights, body physics, visual quality or CPE adoption.
- Do not leak protected or real media into public GHA. Preserve all original R009 sovereign, native, rights, release and approval holds.
- TRIZ/DOE: replace a lossy perceptual similarity guess with a deterministic exact-encoder contract; challenge order with reversals and swaps **without changing structural codec metrics**; fail closed to UNKNOWN when an encoder mismatch cannot be causally classified.
- Integration frontier: record original producer FFmpeg build/version/threading flags, establish pinned equivalent transcoding with exact source PNG custody, independently test frame swaps and encoder-version variation on held-out original fictional/native scenes. Only then consider extending #880's media oracle through a separate reviewed PR; no direct product promotion.

**No full source corpus or private content is required.** Only this workcell's invented byte sequences are tested. 
