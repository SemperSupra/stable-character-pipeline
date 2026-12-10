# Vocal Foundry R14 — Exact R13-A/B source separation on one tree

Public-original-synthetic source-only integration, not source-physical adoption. This workcell reuses the *exact Git blobs* from independently qualified R13-A source/Go-scene bridge and R13-B PCM observer (both on immutable R12 #907), without rewriting either component.

The Go joint regression verifies that a common actor label (`alpha`,`beta`,`gamma`) cannot impersonate a source's actual take WAV: the R13-A original-synthetic continuous-source WAV and R13-B sparse-marker WAV are unrelated source hashes even though they have the same audience-level actor labels. A rejects B's payload against independently frozen A source proofs; B rejects A's payload against the frozen marker provenance. It also checks the initial post-sample `HOLD` is not converted into physical state just because a `scene_audio.v1` start event exists at zero, and that submillisecond metadata is held from v1 unless explicitly represented in unadopted v2.

Public CI must verify every imported A/B blob SHA on the exact GitHub PR test merge and run the complete original Go sourceadapter race/vet suite. The native A/B workflows' path-scoped triggers independently test native Go Audio Foundry `scene.Load/Plan/Render` and the rendered-audio PCM marker observer on the same candidate tree. They do not prove that B's authored pulse critic can observe real human speech or A's continuous sine directly, and do not imply real anatomical or source identity evidence. All outputs ephemeral; no private data, merge/release/paid CI.

Entrypoint from the Go module root:

```sh
go test -race -count=1 ./integrationr14
go vet ./integrationr14
```
