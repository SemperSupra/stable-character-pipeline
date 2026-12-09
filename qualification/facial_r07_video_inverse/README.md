# R07 — real decoded H264 source-blind inverse facial activity observation

**Research-only source-original fictional footage. Not general computer vision, clinical sleep/yawn recognition, actual human facial physiology, speech/audio understanding, or a trained model.**

Authority: private [Stable Character Facial Performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220). Source-only native parents: [R06 #880](https://github.com/SemperSupra/stable-character-pipeline/pull/880) exact head `c18669bc22d7ff52d3911b6cde8b6d50273614c1`, [successful original run 48316313753](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/48316313753). The two original video artifact names are `r06-original-actor-lumen` (provider ZIP digest `6716552f63c65ba49b2d23e7eeabe5369f5eb27fdba003ad521e8cceb255d7fd`) and `r06-original-actor-morrow` (`3974bd3d07cc0198a90c75ab995adc7618b90f893ea0ae2727bcee12b33acf87`). Source original H264 file SHA256s are pinned in the workflow. No actor state changes, R009 protected assets, final voices, model weights, paid/private runners or merges.

## Genuine source separation

1. Source stager downloads only the original public synthetic artifacts from the frozen source run and rechecks the MP4 bytes. It publishes only two video-only artifacts, not `.blend`, original pose trace or per-actor morphology.
2. Two independent public standard free-tier CPU workers, one per fictional actor, receive their MP4 and run **identical, unchanged** Python-stdlib plus FFmpeg code. Complete 48×256×256 H264 RGB frames are decoded. Fixed original synthetic front-camera pixel regions classify visible blue iris pixels and red lip pixels without a source script. Output is appearance-only candidate events: red lip narrowing, iris occlusion, red lip expansion, and iris visibility recovery. No semantic wake, sleep, yawning or tissue geometry inferred from those pixels alone.
3. A separate independent third worker receives original read-only source manifests only after both source-blind observer jobs finish. It checks full-byte video and observer hash, 48 kHz sample clocks, exact source actor identity and retargeted control identity, then compares positive appearance windows with hidden authored pout/drowsy/yawn proxy controls using Pearson and frame IoU. This truth is **for scoring**, not visual inference; thresholds and camera are development-exposed and NOT a separate blinded human holdout.

## Reproducible hostile controls

Each observer runs six adversarial tests against actual decoded H264 bytes: original moving evidence; static first image with 48 distinct corner-flicker frame hashes; reversed temporal order; black occluded eye region; frozen lip region while other evidence moves; truncated frame data. False approval or unknown camera is a failure/abstention, not a PASS.

Local standard-library+FFmpeg commands from workcell directory:

    R07_ORIGINAL_VIDEO=/path/to/lumen-r06.mp4 python3 -m unittest -v test_observe.py
    python3 observe_video.py --video /path/to/lumen-r06.mp4 --out /tmp/NEW-lumen.json
    python3 score_hidden.py --root /path/to/FROZEN_TWO_SOURCE_PACKETS --out /tmp/NEW-independent.json

Three audiences share the same source, documented CLI and typed JSON; no separate interactive UI or accessibility HIL qualification. Source/clock, independent video/hidden truth, corrupt/static/occlusion first RED, exact PR head and public GHA run receipts go to private DLE #220. Short public originals in Actions artifacts only; permanent owner-private Drive copies require exact-byte verified transfer.

**Qualification ceiling:** original fixed color/material/camera source dev experiment across two deliberately different fictional source head meshes (266 vs 482 head vertices). Not general humanoid face tracking; does not determine jaw angle, action semantics, emotional state, tongue/teeth contact, physical yawn/sleep or audiovisual phoneme timing. R009 and Audio Foundry #9 product holds unchanged.
