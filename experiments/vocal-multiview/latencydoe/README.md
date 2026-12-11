# Vocal Foundry R15-B — causal limiter delay DOE

**Purpose.** Identify whether a previously observed 239-sample local delay was from the mixer source, version, or limiter mode. Use an immutable existing Go `scene_audio.v2` research donor, not a bespoke scene engine. The same Ubuntu runner and exact FFmpeg executable mix one authored two-pulse 48k mono WAV three ways: unmodified native Go Render, the identical `scene.Filter()` command run directly with latency compensation, and a single-parameter negative control removing only `:latency=1`.

**Oracle.** Decode actual PCM16 independently, measure two distinct support intervals, prove Go and direct compensated samples match, quantify uncompensated delay and terminal truncation, and reject muted/shifted/phantom controls. The old filter is an intentionally unsafe *experiment*, not a replacement for the scene owner. HIL, phonation, character identity and perceptual acceptance are excluded. Both original WAV and native mixed media are ephemeral on the public free-tier runner, no publication. Use `python3 -O` only as a **negative** refusal test.

**Pinned sources.** Original Go Audio Foundry PR #811 `4196d34573dcfc29b9c8a8f027f775d7239951e5`, original integrated Vocal R14 #967 `1eb85bf03b2637c51693006296754123ae25ddeb`. No donor modification. Parent DLE #143.

**Humans:** read `witness.json` (status, observed lag, SHA, support). **Automation:** `make_fixture.py`, `donor_filter.go`, `oracle.py`. **Agents:** follow `.github/workflows/vocal-r15-limiter-doe.yml` with strict `contents:read`, bounded 5-minute public runner, no credentials. Keep this PR draft/unmerged.
