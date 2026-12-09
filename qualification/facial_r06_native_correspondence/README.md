# R06 actual-native temporal correspondence — independent evidence workcell

**Owner:** [private Facial Performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220). **Parent:** [source-only deterministic custody #896](https://github.com/SemperSupra/stable-character-pipeline/pull/896), exact head `79dc5a28e0f3352aa89b8e5542b72011c760b86c`. **Original source:** two fictional head archives produced by [R06 native #880](https://github.com/SemperSupra/stable-character-pipeline/pull/880), exact head `c18669bc22d7ff52d3911b6cde8b6d50273614c1`, [public run #48316313753](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/48316313753).

## Why this differs from #896 and the established Visual QA work

#896 verifies *synthetic* exact ordered PNG→H264 custody on one fixed encoder runtime. Native #880 generated an actual original fictional Blender/GLB/48-frame H264 movie without #896's single-thread encoder flag. Exact re-encoded MP4 bytes consequently cannot be treated as an equivalent cross-runtime native oracle. [Visual QA #154](https://github.com/SemperSupra/stable-character-pipeline/pull/154) measures actual video/joint temporal evidence; [R07 #895](https://github.com/SemperSupra/stable-character-pipeline/pull/895) learns appearance events from source-blind actual H264. Neither owns this exact-original-PNG→H264 epistemic correspondence and duplicate-source-frame ambiguity.

This new workcell independently **downloads the two exact original public GHA artifacts**, verifies every source file's path, size and SHA through a frozen 61-entry canonical inventory digest, checks original movie SHA, 48kHz→24fps 2,000-sample step, rights, native readback and H264 structure, then decodes both actual original PNG timeline and hosted H264 into 64×64 grayscale under the same decoding runtime. A separately implemented Python observer and Go observer compute all 2,304 source/movie frame-pair sum-absolute-difference scores per actor. They compare the correct order, full reversal, a predeclared 12↔36 swap and a pair of decoded-RGB-identical source frames. Both must show reversal and moving-frame swap distinguishable, but identical-source visual swap **unidentifiable**. No arbitrary pixel tolerance, no perceptual quality or anatomy promotion.

**Important source fact:** each actor's 48 original PNG *files* are all byte-distinct, yet only 21 **decoded RGB images** are distinct. Fourteen decoded RGB classes are singletons; 34 frame slots belong to repeated classes; 23 adjacent frame pairs decode to identical RGB pixels. H264 inter-frame compression produces 36/40 unique grayscale decoded frames for Lumen/Morrow. A frame's PNG byte hash is not a visual uniqueness certificate. An exact-source archive can cryptographically bind all file positions, but the video pixel stream cannot uniquely prove the order of identical inputs. Never manufacture a 48/48 unique frame identity claim.

## Frozen public source custody

| Actor | Source artifact ID | Provider original ZIP SHA256 | Canonical 61-path/size/entry-SHA digest |
|---|---:|---|---|
| Lumen | `16292015566` | `6716552f63c65ba49b2d23e7eeabe5369f5eb27fdba003ad521e8cceb255d7fd` | `f5abda5853c9d0a837f87a5c95091ab18e943bb80709ff872963e21b2c5f5fd6` |
| Morrow | `16291985680` | `3974bd3d07cc0198a90c75ab995adc7618b90f893ea0ae2727bcee12b33acf87` | `bcc0c200060dbcd143f3e48b8e3c6025c5b2906277e0d8ff4ca6dd910cc50985` |

Canonical inventory algorithm: for each extracted artifact file in relative POSIX-path lexical order, SHA256-update UTF-8 bytes of `relative_path TAB decimal_length TAB sha256(file bytes) NEWLINE`. Reject extra/missing entries or any nonexact digest. The provider ZIP hashes were also independently downloaded and checked locally, with all ZIP CRCs valid. The public GHA download action itself checks source availability; **when its two-day artifacts expire, the workflow must fail** rather than substitute an unpinned corpus.

## Three audience interfaces

Human: this README and owning DLE. Automation: [bounded, read-only public workflow](../../.github/workflows/facial-r06-native-correspondence.yml) triggers two independent Ubuntu 24.04 jobs downloading the existing original public archives only, not rerendering/releasing media. Agent: refer to AGENTS/WoW and pinned parent/source above, inspect current PR heads and terminal CI receipts.

After retrieval of the two exact original public artifacts into `/ABS/native/lumen` and `/ABS/native/morrow`:

```sh
python3 qualification/facial_r06_native_correspondence/observe_native.py --root /ABS/native
go run qualification/facial_r06_native_correspondence/observe_independent.go -root /ABS/native
```

All inputs are publicly self-authored fictional images; no private Naomi/Alison content, live voices, human training images or credentials on public CI. Output is structured non-sensitive metrics. Both codepaths explicitly reject wrong ZIP entry inventory, missing/wrong video SHA or actor clock and hostile modified media/source files, and preserve an *unidentifiable source pixels* negative control. Local isolated Python 3 and Go stdlib execution over actual archived bytes both agreed before PR submission; actual hosted exact-head qualification is a separate gate.

## RDT&E disposition and remaining edges

This is **narrow research evidence about observed native fictional frame ordering**. A higher summed absolute-difference cost for reversal/swap than canonical source is evidence for those two frozen adversarial cases, not a proof of every frame-to-pixel correspondence, generalized adversarial robustness, codec independence, source safety, facial anatomy, lip/tongue/eye biomechanical correctness, speech sync, identity accuracy or release admission. Exact source pixel identity remains ambiguous for repeated inputs regardless of the critic; an independent source ledger/counter and explicit frame PTS provenance are required for unique temporal trace claims.

Do not mutate #880/#896 owner branches, public main or private repositories. No merge/closure/force-push, release/publication/approval, private/paid Actions, protected assets or acceptance promotion. Preserve R009 #23 and foundation/native rights holds. Next: if scientifically justified, add encoder process provenance and source-instance sequence IDs in a separate reviewed native producer, then independently qualify actual video content/PTS across fixed and alternative encoders without conflating identical visual frames.
