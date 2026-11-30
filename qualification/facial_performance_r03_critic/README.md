# R03 — independent synthetic contact and automated-reasoning critic

**Research source-only, not anatomically valid tissue, tongue, lips, physics, computer vision, TTS, or real ingestion of food/liquid.** This is an independent sibling to the native original Blender [R03 producer](https://github.com/SemperSupra/stable-character-pipeline/pull/784), not a dependency on its private or transient artifacts.

Authority: [private facial performance DLE #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220); preserve R009 MVP #23, R033 inverse critic #168, public VisualQA #150 and Audio #9 holds. No private asset, identity, model checkpoint, network donor, token, or paid runner.

A source-original analytic **signed sphere-gap approximation** at rational 48 kHz event samples tests typed distinct activity examples (straw/lip gap, shaving contact, tongue–teeth clearance, kissing). These cases use *invented* geometry and tolerance values, not anatomy measurements. A hard-RED lip/straw separation produces a single bounded candidate movement (0.015 m in original synthetic coordinates) whose counterfactual can be independently evaluated. The original RED stays RED, the source is immutable, other contacts are untested, and the correction remains **NOT_ACCEPTED_OTHER_CONTACTS_UNCHECKED**. Unresolvable normals and over-budget movements abstain rather than invent contact.

**Run for humans, automation, agents:**

```sh
go test -race -count=1 ./...
go vet ./...
go run . -in contact.original.json -out /tmp/r03-contact-new.json
python3 observer.py contact.original.json /tmp/r03-contact-new.json
```

GHA executes two public CPU jobs: Go race/vet negatives and independently authored Python numerical oracle with actual Go CLI result; both can run without Blender or GPU. The source descriptor SHA refers to literal `fictional-r03-contact-analytic-fixture-v1\n`, **not source media or a measured human**. This is an extensible input activity/region graph; activity labels do not imply a fixed closed catalog.

Next: actual native Blender mesh and multi-object signed distance or SDF reference, visually grounded contact and bitemporal observation with occlusion UNKNOWN, reasoner intervention controlled by real geometry, then heldout source/morphology/prop and independent second model. Do not merge/release/promote from source-only synthetic success.
