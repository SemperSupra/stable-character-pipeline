# Vocal Foundry R12 — joined causal-clock qualification (synthetic only)

**Source authority:** Public Physical Vocal [DLE #143](https://github.com/SemperSupra/stable-character-pipeline/issues/143); parent R10 [PR #795](https://github.com/SemperSupra/stable-character-pipeline/pull/795); independently qualified R11-A [#891](https://github.com/SemperSupra/stable-character-pipeline/pull/891) and R11-B [#892](https://github.com/SemperSupra/stable-character-pipeline/pull/892); evidence-gated corrective children [#902](https://github.com/SemperSupra/stable-character-pipeline/pull/902) and [#903](https://github.com/SemperSupra/stable-character-pipeline/pull/903). This R12 workcell preserves **exact** original corrected source blobs, adding one read-only cross-workcell test and one scoped public GitHub Actions workflow. No alternative clock solver, output mixer, scene authority, or generator is introduced.

## Human, automation, and agent interfaces

Run from the module directory `experiments/vocal-multiview/sourceadapter`, without assuming a starting CWD, using standard Go 1.23 and Python 3 stdlib:

```bash
GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -race -count=1 ./...
GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go vet ./...
```

The scoped public read-only CI executes two independent jobs: native Go tests on **one exact source tree** and a separate original Go WAV/JSON fixture plus Python exact-Fraction oracle replay. The browser and Go scene mixer source are not reimplemented in this workcell. No media or identity artifacts are uploaded.

## Actual falsifiers and meaning

`convergence_test.go` imports and uses *actual* R10 source admission, R11-A rational frame sweeps, and R11-B overlapping-actor scene APIs on three original, nonzero, bounded PCM16 WAVs (123/124/125 sample amplitudes; 48kHz; no voices). It compares all 220 common rational-rate source-local observations between A and B on one 4s scene, and checks seven specific global staggered actor source transitions. It rejects duplicate actor/source IDs, swapped audio, fake source expectations, source beyond scene end, noncausal state semantics, arithmetic overflow and fabricated terminal video frames.

Independent Python exact-Fraction/PCM oracles separately assess the original 2s/3s R11-A receipt (2,565 frame positions) and 3-actor R11-B receipt (440 scene frames), with missing-rate, bool/float and optimized-Python negatives preserved. These checks test *software timing and provenance*, not 3D anatomy, human/animal/alien biological phonation, actual semantic/linguistic performance, or independently measurable acoustic truth.

## HOLD

No protected `physical_vocal.v0` source [private PR #72](https://github.com/SemperSupra/stable-character-pipeline-private/pull/72), private character voice, selected media or 21 historical WAV fixture may enter this public workflow. The private source's 2s after-sample state semantics require a separate admitted private test. No merge, release, deploy, paid/private Actions, public character publication, or product/physiology acceptance. The git SHA and [DLE #143](https://github.com/SemperSupra/stable-character-pipeline/issues/143) are the sole actor baton.

## Corrective strict-admission child (2026-12-09)

The original R12 donor join is historical evidence, not a claim that its permissive JSON decoder or hash-only PCM validation is sufficient. This isolated child preserves eleven of the fourteen original pinned donor paths unchanged, replaces the rational oracle with the exact qualified [#916](https://github.com/SemperSupra/stable-character-pipeline/pull/916) blob `c44d68398f9a6adae48dbf8ea1ae718e072d8daa`, and changes only the rational contract driver and rational workflow among the fourteen pins. The joined workflow checks all fourteen **current** identities explicitly. The Go producer, ensemble code/oracle, and original cross-workcell Go test are unchanged.

Both rational Python entrypoints now strictly decode raw UTF-8 JSON, reject duplicate keys and nonfinite numbers, independently validate canonical synthetic PCM layout, and execute explicit normal/optimized-Python controls. The contract test retains all 90 pairwise missing-rate and 15 numeric-type negative controls and adds CLI-level duplicate source, duplicate receipt, and rebound malformed PCM rejection through both entrypoints. Both R11-A and R12 workflows compare normal and optimized outputs; the unchanged R11-B oracle retains its prior fail-closed optimized-Python policy. This is intentionally a rational-lane corrective integration, not complete strict schema admission for R11-B, real source authentication, or an acoustic/biological qualification.

## Ensemble strict-admission child

The B oracle now loads the exact qualified A parser and PCM helper from the module-relative source path, requires closed keys for all six ensemble receipt object levels, and independently admits the canonical three PCM fixtures before its historical Python wave and exact-clock checks. Both B entrypoints reject ambiguous JSON before evidence verification. The existing assertion-based B oracle and its contract test continue to refuse optimized Python at import; A retains explicit normal/-O parity. The 14-pin R12 gate preserves eight original #907 donor paths and records six corrected paths. All Go code and A source remain unchanged from #918. New controls cover malformed and duplicate JSON, exact receipt shapes, rehashed malformed WAV per source, changed valid payloads, and both actual CLI entrypoints. These checks cover only original synthetic canonical PCM and the exact declared ensemble receipt version, not arbitrary audio files, speaker/source authentication or physical acceptance.
