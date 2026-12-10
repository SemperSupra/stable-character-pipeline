# Vocal Foundry R13-A — Existing Go scene owner interoperation

**Status:** original public synthetic research, NOT private Physical Vocal, not human or animal anatomical evidence, not merged/product-qualified. Owned by SCP public Physical Vocal DLE #143 and R12 draft #907. The existing Go Audio Foundry scene owner is pinned to source SHA `4196d34573dcfc29b9c8a8f027f775d7239951e5` (the unmerged v2 metadata candidate); its original v1 implementation must be used without forking. No runtime network, speaker training, private assets, real audio reference, licensed external code or model weights.

This thin Go adapter consumes the exact original R11-B `vocal_ensemble_timeline.v0` receipt and **three real original synthetic mono PCM16 WAV files**. It compares each actor/source name, source version, WAV digest, 48 kHz duration, allowed mechanism and time origin to a separately frozen proof file. It **does not trust an ensemble receipt's SHA as its own authority**. `scene_audio.v1` starts at 0/100/500 ms and has three tracks and three events. Its generated JSON field ordering matches the existing original Go donor, whose real `Load` / `Plan` / `Render` is independently run on the public CPU runner and whose source SHA manifests must agree with the adapter SHA. No alternative mixer was created.

The `scene_audio.v2` **research candidate, not an adopted schema**, supports exact fractional-millisecond event **metadata** (52000 and 70000 PCM sample positions): `time_sample` is exact; `time_ms` is the floor projection. Audio tracks still use whole-millisecond start/duration. Any start/duration requiring sub-millisecond placement is explicitly **REJECTED in both v1 and v2**; no implicit shift/resampling or invented source frame allowed. v1 with fractional-ms cue is rejected, not rounded. v1 and v2 identical source tracks must produce byte-identical mixed WAVs; extra cue metadata alone cannot alter audio.

## Human, automation, and agent entrypoint

From the R12+R13 test source Go module:

```sh
go test -race -count=1 ./sceneeventbridge
go vet ./sceneeventbridge ./cmd/sceneeventbridge
go build -o /tmp/vocal-scene-bridge ./cmd/sceneeventbridge
/tmp/vocal-scene-bridge -wavs <directory-with-alpha-beta-gamma-WAV> \
  -ensemble <ensemble-json-receipt> -proof sceneeventbridge/testdata/frozen-original-sources.json \
  -schema scene_audio.v1 -out <new-output-directory>
```

The deterministic `-proof` is a frozen **public mock only**, not a protected-source identity issuer or signed authority. CLI emits a `vocal_sceneevent_bridge.v0` JSON receipt, output `manifest.json` and `receipt.json`, always to a newly created private-permission destination, fails with nonzero exit on invalid input and never edits sources. Existing scene CLI handles `plan` and `render`; independent Python `oracle.py` checks the cross-language digest equality, actual 4s mono 48k PCM and in-range event metadata. All media and receipts are ephemeral on public CI; no Actions artifacts uploaded.

## Acceptance boundaries

Test supported: exact source bit identity, actor/source-to-track/event attribution, v1/v2 event sample clock, existing Go native mix, deliberate bad SHA, source/actor substitution, v1 fractional-ms loss hold, duplicate proof, and original 21+ WAV generality **not claimed**. No real anatomy, real Physical Vocal private #72, actual human speech, voice identity, 3D geometry/contact, perceptual critic, spatial sound, device accessibility, production release, network endpoint or human listening acceptance. All draft/unmerged; never copy protected assets to public runners. Subsequent real-source adapter requires separate private authorizer and original 21 SHA custody verification.
