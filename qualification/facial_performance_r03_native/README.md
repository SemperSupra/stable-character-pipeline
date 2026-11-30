# R03 — real native Blender, 2D / 3D facial activity demonstration (research)

**Not anatomical realism, real image/video/audio perception, actual sipping/swallowing, TTS, physical contact, learned behavior, FEM or release-ready animation.**

This additive original-fictional workcell independently consumes the **exact pinned R02 public source-only source-annotation fixture** at PR #783 HEAD `97a508959999624367a14162834d3ab8773c701a` and produces real editable Blender `.blend`, animated GLB, 48 PNG frames, actual H.264 MP4 and front/oblique stills. It retains the source's 48 kHz integer samples and 24fps frame clock. Facial components are stylized proxies with an actual skinned jaw armature, keyed lip `Purse` shape key, eye/eyelid/brow motion, illustrative tongue and cup/straw contact approximation. No final character, likeness, gated dataset, network speech generation or external media used.

**Authority:** private [Facial Performance Foundry #220](https://github.com/SemperSupra/stable-character-pipeline-private/issues/220). Other authoritative products and research: R009 #23 HOLD, R033 inverse critics #168, R011 soft tissue #30, Audio #9, public VisualQA #150. Do not write to these existing workcells or treat this experiment as cross-actor physiological proof.

**Build (isolated public CPU, Blender 5.2.4 LTS exact official tar SHA):**

1. `blender -b -t 2 --python-exit-code 12 --python build_blender.py -- --fixture <pinned-R02-fixture.json> --out <out-dir>`
2. `ffmpeg -framerate 24 -start_number 1 -i <out-dir>/frames/frame_%03d.png -frames:v 48 -c:v libx264 -pix_fmt yuv420p <out-dir>/face_proxy_48f.mp4`
3. **Fresh process** `blender -b <out-dir>/synthetic_face_r03.blend -t 2 --python-exit-code 12 --python readback_blender.py -- --out <out-dir>`
4. **Independent observer** `python3 observe_media.py <out-dir> <pinned-R02-fixture.json>`; it independently decodes all 48 RGB frames, validates glTF skin and animation channels, fixture SHA, time samples and image pixel diversity. The source remains source-only, and findings never issue a biological PASS.

The public GHA producer and separate independent consumer are exact-source checked, 2-day transient artifacts. Publish no real person, private character, audio recording, passwords, model weights, or protected imagery on public runners. Large media are public synthetic *experimental evidence* in short-retention runner artifacts only, not a character product or release; private permanent custody requires an authenticated hash/readback handoff.

Human: view stills and video; automation: validate receipt and exit code; agent: consume same typed source/evidence and action states. UI parity, iOS and screen readers remain UNTESTED. Future: replace synthetic annotation with rights-admitted image/video/audio detector outputs; add real anatomy/contact and physical methods, hold-out activity/morph tests, then bounded critic repair.
