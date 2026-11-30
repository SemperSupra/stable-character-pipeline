# Source-bound audio/trace witness (R07-B)

This independently testable, additive R06 workcell audits the actual synthetic 48 kHz PCM16 waveform against the versioned original renderer and every 5ms sample-indexed trace frame. It rejects truncation, corruption, silence, clipping, mismatched mode, wrong rate, falsified physical status, drift and forged visual-clock claims. It returns typed hashes and diagnostic receipts for humans, automation and agents.

**Run:** `node --test experiments/vocal-multiview/witness/audit.test.mjs` and `node experiments/vocal-multiview/witness/run.mjs`.

**Important truth labels:** Exact-byte agreement with the **same** source generator is a determinism/integrity witness, not an independent physical, anatomical, perceptual or voice-quality critic. Browser view observability is **NOT_OBSERVED** unless a sampled view-clock receipt is explicitly supplied; even then the report says only **DECLARED_CLOCK_MATCH_ONLY_NOT_BROWSER_HIL**, never verified rendered pixels. The next independent workcell should compare audio to externally calibrated references, and actual browser-rendered frames to a separately captured sample clock. No private character data or source, external downloads, new model artifacts or hosted GPU required.
