# R05 — actual 48k PCM WAV to source-blind acoustic event observations

**Original synthetic-only research, not human speech, TTS, phonetics, respiration, sucking or swallowing physiology, anatomical animation, ML or a real-person model.**

Authority: private Stable Character Facial Performance DLE #220. Preserve Audio Foundry public #9 and R009 private #23 holds; no final character voices, real audio, identity recordings, gated weights, paid/private GitHub Actions, release, merge, deployment or CPE promotion.

Purpose: prove a three-stage free-tier process using actual audible original WAV bytes, separate from the existing source-annotation and actual H264 video studies. Go 1.23 stdlib builds a deterministic 96,000-sample 48,000-Hz mono PCM16 WAV with three invented acoustic tone/envelope events and writes source event labels/timing in a separate truth manifest. Event names are semantic AUTHOR INTENT, not information present in wave amplitudes.

Stage 1 produces original audio-only and hidden truth as separate two-day public GHA artifacts. Stage 2 reads ONLY the audio-only artifact and uses independent Python stdlib wave and 120-sample energy windows to detect onset/offsets, each event carrying semantic_label=UNKNOWN. No source manifest enters this observer job. Stage 3 independently reads the wave, observations and producer truth, checks rights and exact SHA256, and measures errors in sample clock. The consumer repository source code is visible, so do not call this a cryptographically blind human holdout.

Human interface: WAV + JSON event list + receipt. Automation: Go CLI / Python CLI / exit codes. Agent: same typed contract and results with explicit unknown flags. Native playback/mobile accessibility untested.

Local source-safe commands from this folder:
    go test -race -count=1 ./...
    go vet ./...
    go run . -out FRESH_DIR
    python3 -m unittest -v test_observer.py
    python3 observe_audio.py --wav FRESH_DIR/fictional_events.wav --out NEW_OBSERVATIONS.json
    python3 evaluate_audio.py --wav FRESH_DIR/fictional_events.wav --observations NEW_OBSERVATIONS.json --truth FRESH_DIR/source_truth.json --out NEW_CRITIC.json

All source/audio/artifact rights and host receipts must be reconciled to GitHub private DLE #220; public synthetic short-lived output does not establish actual real speaker event recognition or character-product acceptance.
