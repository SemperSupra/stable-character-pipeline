# R39 · Match an articulated shank and a sleeve by time

This adapter uses the original synthetic [12 fps gait source](https://github.com/SemperSupra/stable-character-pipeline/blob/79d53b6da538380dba35ca89004d1db109da7963/qualification/shadow_park/produce.py) and the [R38 native archive index](../../wearable-r38-sleeve/evidence/index.json). It places the captured cuff from the full, shifted, corrected two-motion cut on two shanks for each of two original figures. Reuse of that one cuff across four paths is a coordinate test. It adds no new cloth simulation or human motion evidence.

Both records have 72 frames. The source begins at frame 0, the sleeve at frame 1. Their rates differ by a factor of two. At sleeve frame 72 the elapsed time is 71/24 s. The corresponding source index is 35.5. We evaluate the authored motion at each sleeve time and verify all 36 common timestamps per track. The shank frame uses the ankle as origin and the knee as the positive local Z direction. The cuff target follows the observed support material directions, preserving the initial radial offset. An independent angular construction projects the target into world space.

| Placement | Frames missing 10 µm per 72-frame track | Worst cuff discrepancy |
|---|---:|---:|
| Same ordinal index | 71 | 1.27836 m |
| Linear interpolation of bone endpoints | 36 | 18.606 mm |
| Evaluate motion at physical time | 0 | 0.544 µm |
| Swap the side of the leg | 72 | 352.0 mm |
| Displace one marker by 12 mm at frame 41 | 1 | 12.0 mm |

The 10 µm limit is the R38 numerical check. A rigid transform preserves local error and does not model gravity changing in the leg frame, inertial loads, skinning or contact. For a sampled-only source, an independently verified interpolation rule or additional samples would be needed. Equal endpoint times alone cannot establish intermediate motion.

## Replay

From the R39 directory, use Python 3.12 and the intact `match-full.zip` from the R38 evidence bundle. If the public #253 source commit is absent, obtain it via the normal public project remote. The script checks SHA-256 on both supplied byte streams before evaluating the pinned original motion source.

```sh
python3 -B -m unittest motion.test_bridge
git show 79d53b6da538380dba35ca89004d1db109da7963:qualification/shadow_park/produce.py |
  python3 -B motion/bridge.py - /path/to/match-full.zip
```

The measured [replay](replay.json) was byte-identical under normal and optimized Python. The process returns nonzero on any unexpected comparison. The four control tests can run without either external source.
