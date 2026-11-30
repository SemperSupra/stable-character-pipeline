# R02 — original-only multimodal facial activity evidence (research)

This is a **source-only evidence-fusion and bounded inverse-timing experiment**, **not** actual image/video/audio recognition, real-life learned behavior, anatomical performance, phonetic accuracy, user acceptance, or a trained adaptive critic. The example's `image`/`video`/`audio` events are authored **symbolic annotations** only; no media bytes or speaker models are downloaded or stored. The SHA-256 field identifies the exact original synthetic script `fictional-straw-sip-annotated-event-script-v1\n`, **not** a real media asset. Do not treat `source_annotated` as externally measured truth.

**Authority:** private [Facial Performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220); existing R033 inverse critic, public Visual-QA #150, W4 source-clock PR #132 and Audio Foundry #9 constraints. This is an additive workcell, with no new CPE, assessment, scheduler, or production CharacterPack schema. Read canonical governance and rights controls before modifying it.

**Audience interfaces:** Humans inspect the JSON fixture and reconstruction receipt; automation invokes the Go CLI (prints usage with `-h`) and verifies deterministic, fail-closed JSON; agents consume the same CLI/schema and findings. No browser UI or accessibility HIL is proven.

From this directory:

```sh
go test -race -count=1 ./...
go vet ./...
go run . -in straw_sip.synthetic.json -out /tmp/scp-facial-r02-first.json
python3 observer.py straw_sip.synthetic.json /tmp/scp-facial-r02-first.json
```

The Go inference is a **weighted-median sample-boundary estimator** with source-annotation priority, a 48 kHz integer sample clock, an open activity-phase DAG, modality epistemic limits, temporal contradiction checks, and rule-based next evidence requests. It intentionally returns `SOURCE_ONLY_UNRESOLVED` on the valid example: audio-inferred sip and swallow intervals have *not* been independently verified. Contradictory timing returns `HARD_RED`; unknown states never convert to `PASS`. No trained critic, autonomous flywheel, actual physics or oral contact solver is claimed.

**Explicit next gated phases:** Replace annotations with rights-admitted real stills/videos/original audio; run independent detectors/aligners; bind resulting measurements to source-immutable character rigs and anatomy/contact critics; render matched multiview Blender scenes; qualify held-out repair policies after adversarial controls and privacy/rights admission. Do not send private identity-bearing media/voice/product to public runners. Do not merge/release/deploy or promote CPE concepts from these tests. Exact head, failures and independent receipts belong in private #220.
