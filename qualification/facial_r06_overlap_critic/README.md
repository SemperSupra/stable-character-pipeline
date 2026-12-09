# R06 — concurrent activity and epistemic contradiction critic

**Draft, original synthetic only.** This is a deterministic activity-script/observation critic, not real face biomechanics, trained learning, actual image/video/audio perception, a medical model, or a new concept authority.

Authority: private [Facial Performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220). Complementary to original R02 #783, native R03 #784/#867 and R04/R05 audio-video. Do not edit or promote those existing workcells. Existing R009 private two-character MVP, Audio Foundry #9 deferral, license/privacy/paid CI and release holds apply.

## Contract

The local research packet scp.r06.activity_observations.v0 uses arbitrary author-named action types, intervals in integer 48,000-Hz sample ticks, explicit intent/source_annotated/inferred origins and image/video/audio/text evidence IDs. It does NOT equate text with observed movement, still images with onset/offset events, or synthetic phonation/swallow event labels with medical physiology.

Relationships are **owner-script constraints per activity**, not universal assertions about what people must do. mutex forbids overlapping script regions; before enforces explicit temporal sequencing; direct_support outputs UNKNOWN until independently qualified physical evidence exists. Without a prohibition, simultaneous facial/whole-body activity is allowed. The synthetic fixture deliberately overlaps stretch and pout, while another source-authored conflict violates breath_hold/exhale and swallow/speech rules. Such rules must not be inferred automatically from emotion or labels.

The Go stdlib analyst emits typed original HARD_RED findings plus candidate minimum time shifts, **never automatically applying them or accepting the counterfactual**. The second fixture is independently authored source modification and may remove temporal conflicts but remains SOURCE_ONLY_UNRESOLVED for hidden mouth physiology. Fail-closed duplicate keys, unknown fields, wrong modality/origin, invalid source rights, wrong audio clock, 1MiB input and JSON depth bounds.

## Operation

Run go test -race -count=1 ./... and go vet ./... from the workcell directory. Run go run . -in source_original_conflicted.json -out /tmp/face-r06-first.json, and repeat with source_original_counterfactual.json /tmp/face-r06-second.json. Finally python3 observe_independent.py source_original_conflicted.json /tmp/face-r06-first.json source_original_counterfactual.json /tmp/face-r06-second.json.

Human reads source/JSON findings; automation runs Go/independent Python and checks exact hashes/codes; agent uses the same typed operations and cause-labeled objections. No separate browser UI or mobile/AT acceptance.

Public free-tier GitHub Actions uses two disjoint jobs: Go race/vet and separate Go CLI+Python independent oracle, 2-day short synthetic JSON receipts. **No private assets, real persons, weight downloads, paid CI, merges, releases, deployments or CPE promotion.** Keep first failures, exact PR heads, observed hosted receipts and new workcell next steps in private DLE #220.
