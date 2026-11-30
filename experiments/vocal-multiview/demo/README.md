# R08-C: playable 3-second human / avian / fictional-alien educational previews

This **research-only** workcell uses the existing R08-B Chrome/CDP browser driver to capture **actual canvas pixel frames** for the same original R06 source state that generates three original 48k PCM WAV tracks. It does **not** substitute screenshots for actual sound; the MP4 has independently verified H.264 video **and** AAC audio streams. The shared clock is precisely 48,000 samples/s; output video is 20 frames/s, so each video frame uses exactly 2,400 audio samples and a 5ms-multiple sample-index display. Geometry is **illustrative synthetic tube/schematic**. The avian image and audio are not a species-calibrated syrinx; the alien is imaginary; no real anatomical/biological interpretation is supported.

Source ancestry: R06 multiview #780 and R08-B actual browser pixel harness #786. Local Chromium policy may block HTTP loopback; `VOCAL_BROWSER_INLINE=1` supports *local* pixel capture with explicit `source_route=INLINED_FOR_MANAGED_BROWSER_POLICY_NOT_SERVED_MODULE`. **Hosted public workflow must use actual HTTP_ESM original source.** This branch only adds an optional **off-by-default** native browser capture path and a dedicated limited public CPU workflow. No modification to R06 audio generator, R07 contracts, R08 source critic, source 21 protected WAVs or private character identities.

Local original synthetic source preview (only on an admitted Node22 + Chromium + FFmpeg host):

```sh
node experiments/vocal-multiview/tools/make-fixtures.mjs /tmp/r08-wavs
VOCAL_CAPTURE_DIR=/tmp/r08-frames VOCAL_CAPTURE_MODES=human,avian,alien \
 CHROME_BIN=chromium node experiments/vocal-multiview/browserqa/qualify.mjs > /tmp/r08-capture-receipt.json
for mode in human avian alien; do
  ffmpeg -nostdin -hide_banner -loglevel error -y -framerate 20 -i "/tmp/r08-frames/$mode/frame-%04d.png" \
    -i "/tmp/r08-wavs/$mode.wav" -map 0:v:0 -map 1:a:0 -c:v libx264 -preset veryfast -crf 25 \
    -pix_fmt yuv420p -c:a aac -b:a 96k -t 3 -movflags +faststart -shortest "/tmp/$mode.mp4"
done
```

Dedicated `vocal-video-r08.yml` runs the **actual** Chrome/FFmpeg pipelines on public standard GitHub Actions CPU, verifies 60 H.264 frames at 20fps and AAC 48k across all three outputs, validates A/V duration and start alignment, and preserves exact sample rate and original WAV source hashes. It never uploads preview video/audio binaries to public artifacts or releases. Actual iPhone/Safari playback, real native GPU/3D biomechanical validity, lip-sync of speech phonemes and perceptual quality remain unqualified. Video is useful for **visual review of source-state synchronization**, not scientific acceptance.

## First hosted RED (retained, not silently overwritten)

Public test-merge `6e63b8934edec816045ac42c3d30e254945ba716`
[run 46361974873](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/46361974873)
exited in initial setup before creating any frames. Shell `set -e` and silent
`command -v ffmpeg` meant the missing media binary was not separately
identified; Chromium had been certified on this runner family earlier. The
corrective workflow now prints FFmpeg/ffprobe version and uses standard free
Ubuntu `apt` only if the binary is missing. Neither image/audio/mux acceptance
or any license/privacy gate has been relaxed. Hosted GREEN remains unclaimed
until a corrected exact-head run has been independently inspected.
