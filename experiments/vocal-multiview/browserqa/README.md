# R08-B actual browser pixels and sample-clocked view response

Original public-only Chrom(e|ium) DevTools Protocol test adapted in scope from the existing respiratory-native browser qualification in PR #635. This is **not** an alternate player, scene renderer or physical vocal engine.

Run from any working directory with Node >=22 and installed Chrome/Chromium (managed local browsers sometimes block loopback, see below):

```sh
CHROME_BIN=chromium VOCAL_BROWSER_SCREENSHOT=/tmp/vocal-demo.png node experiments/vocal-multiview/browserqa/qualify.mjs
```

This starts a temporary **loopback-only** static server, anonymous Chrome profile, actual DOM/WebGL or declared 3D CPU wireframe fallback, and uses native Node WebSocket to drive Chrome CDP. It verifies real pixel differences and deterministic pixel return for an exact audio sample; 3D view yaw isolation; source mode changes; non-autoplay; Thai/German UI; Chrome accessibility-tree **structural** labels; and 320/375px viewport fit. Only source-controlled **public synthetic** signals; no microphone, remote web resources, models, private voices or tracking. The screenshot remains ephemeral on the runner; no upload.

A successful receipt says **actual Chrome raster observed**, not actual GPU/HIL, scientific 3D anatomy, audio physiology, iPhone Safari/VoiceOver acceptance, independent audible-perceptual quality or correct physics. Every negative check fails closed. Public GHA must run the real browser, not substitute DOM mocks or screenshots as sound evidence. No changes to R06 generator/trace, existing R07, or private source.

For *local-only* managed browsers whose policy blocks even 127.0.0.1, set
`VOCAL_BROWSER_INLINE=1`. That exercises original HTML and same `core.mjs`
statements injected into a Chrome blank document, with explicit
`source_route=INLINED_FOR_MANAGED_BROWSER_POLICY_NOT_SERVED_MODULE`; **it
does not qualify the original static HTTP/ESM route**. The hosted Linux
workflow never uses this fallback and fails unless actual HTTP/ESM passes.

The R08-B change to R06 `index.html` is a **CSS-only source correction**
for 320px viewport overflow from the intrinsic minimum width of the
long source selector, first observed as a RED in the local Chrome check.
No changes to the source sound, 21 protected WAVs, sample clock, or render math.
