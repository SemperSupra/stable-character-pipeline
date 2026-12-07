package sourceadapter

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"math"
	"testing"
)

func synthetic(t *testing.T, frames int64, semantics string) (Envelope, []byte, Expectation) {
	t.Helper()
	b := make([]byte, 44+frames*2)
	copy(b[0:4], "RIFF")
	copy(b[8:12], "WAVE")
	copy(b[12:16], "fmt ")
	copy(b[36:40], "data")
	binary.LittleEndian.PutUint32(b[4:8], uint32(len(b)-8))
	binary.LittleEndian.PutUint32(b[16:20], 16)
	binary.LittleEndian.PutUint16(b[20:22], 1)
	binary.LittleEndian.PutUint16(b[22:24], 1)
	binary.LittleEndian.PutUint32(b[24:28], 48000)
	binary.LittleEndian.PutUint32(b[28:32], 96000)
	binary.LittleEndian.PutUint16(b[32:34], 2)
	binary.LittleEndian.PutUint16(b[34:36], 16)
	binary.LittleEndian.PutUint32(b[40:44], uint32(frames*2))
	for i := int64(0); i < frames; i++ {
		v := int16(math.Round(6000 * math.Sin(2*math.Pi*160*float64(i)/48000)))
		binary.LittleEndian.PutUint16(b[44+i*2:46+i*2], uint16(v))
	}
	sum := sha256.Sum256(b)
	h := hex.EncodeToString(sum[:])
	indices := []int64{}
	for i := int64(0); i < frames; i += 240 {
		indices = append(indices, i)
	}
	e := Envelope{Schema: Schema, Classification: Classification, ScienceStatus: Unqualified, SourceID: "synthetic_actor_one", SourceVersion: "mock_v1", AudioSHA256: h, SampleRateHz: 48000, AudioSamples: frames, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: semantics, StateIndices: indices}
	return e, b, Expectation{SourceID: e.SourceID, SourceVersion: e.SourceVersion, AudioSHA256: h}
}
func admitted(t *testing.T, e Envelope, b []byte, x Expectation) *Admitted {
	t.Helper()
	a, err := Admit(e, b, x)
	if err != nil {
		t.Fatal(err)
	}
	return a
}

func TestAfterSampleTwoSecondsSourceUnmodified(t *testing.T) {
	e, b, expected := synthetic(t, 96000, End)
	a := admitted(t, e, b, expected)
	if len(e.StateIndices) != 400 || e.StateIndices[len(e.StateIndices)-1] != 95760 {
		t.Fatal("wrong native checkpoint shape")
	}
	first, err := a.FrameAt(0, 20, 1)
	if err != nil || first.Status != HoldNoInitial || first.StateSampleIndex != nil {
		t.Fatalf("initial frame fabricated: %+v %v", first, err)
	}
	second, err := a.FrameAt(1, 20, 1)
	if err != nil || second.Status != Ready || *second.StateSampleIndex != 2160 || *second.StateEffectiveSample != 2161 || *second.StateAgeSamples != 239 || second.FrameStartSample != 2400 {
		t.Fatalf("off-by-one error %+v %v", second, err)
	}
	last, err := a.FrameAt(39, 20, 1)
	if err != nil || last.Status != Ready || last.FrameStartSample != 93600 {
		t.Fatalf("last frame %+v %v", last, err)
	}
	if _, err := a.FrameAt(40, 20, 1); err == nil {
		t.Fatal("admitted frame past 2 second source")
	}
}
func TestStartSampleThreeSecondsOriginalVisualSemantics(t *testing.T) {
	e, b, x := synthetic(t, 144000, Start)
	e.StateIndices = append(e.StateIndices, 144000) // R06 final visual-only endpoint at 3.000s
	a := admitted(t, e, b, x)
	frame, err := a.FrameAt(0, 20, 1)
	if err != nil || frame.Status != Ready || *frame.StateSampleIndex != 0 || *frame.StateAgeSamples != 0 {
		t.Fatalf("unexpected first frame %+v %v", frame, err)
	}
	last, err := a.FrameAt(59, 20, 1)
	if err != nil || last.FrameStartSample != 141600 || *last.StateSampleIndex != 141600 || *last.StateAgeSamples != 0 {
		t.Fatalf("last frame %+v %v", last, err)
	}
	if len(e.StateIndices) != 601 || e.StateIndices[len(e.StateIndices)-1] != 144000 {
		t.Fatal("R06 terminal visual endpoint lost")
	}
	if _, err := a.FrameAt(60, 20, 1); err == nil {
		t.Fatal("terminal 3s endpoint used as video frame")
	}
}
func TestDifferentStartEndCannotBeSilentlyConflated(t *testing.T) {
	e, b, x := synthetic(t, 96000, End)
	post := admitted(t, e, b, x)
	a, err := post.FrameAt(1, 20, 1)
	if err != nil {
		t.Fatal(err)
	}
	e.StateSemantics = Start
	pre := admitted(t, e, b, x)
	c, err := pre.FrameAt(1, 20, 1)
	if err != nil {
		t.Fatal(err)
	}
	if a.StateSampleIndex == nil || c.StateSampleIndex == nil || *a.StateSampleIndex == *c.StateSampleIndex {
		t.Fatal("silently equated post-processed and pre-processed states")
	}
}
func TestRejectIdentityForgeryAndWaveformMutation(t *testing.T) {
	e, b, x := synthetic(t, 96000, End)
	cases := []struct {
		name   string
		change func(*Envelope)
	}{
		{"source", func(a *Envelope) { a.SourceID = "another_actor" }},
		{"revision", func(a *Envelope) { a.SourceVersion = "other_version" }},
		{"public-private", func(a *Envelope) { a.Classification = "PRIVATE_FINAL_CHARACTER_VOICE" }},
		{"scientific", func(a *Envelope) { a.ScienceStatus = "calibrated_anatomy" }},
		{"clock", func(a *Envelope) { a.SampleRateHz = 44100 }},
		{"duration", func(a *Envelope) { a.AudioSamples = 144000 }},
		{"origin", func(a *Envelope) { a.TimeOriginSample = 1 }},
		{"semantics", func(a *Envelope) { a.StateSemantics = "interpolated_biomechanics" }},
		{"cadence", func(a *Envelope) { a.StateIntervalSamples = 241 }},
		{"missing", func(a *Envelope) { a.StateIndices = a.StateIndices[:len(a.StateIndices)-1] }},
		{"future", func(a *Envelope) { a.StateIndices[1] = 241 }},
		{"duplicate", func(a *Envelope) { a.StateIndices[1] = 0 }},
		{"hash", func(a *Envelope) { a.AudioSHA256 = "bad" }},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			clone := e
			clone.StateIndices = append([]int64(nil), e.StateIndices...)
			c.change(&clone)
			if Validate(clone, b, x) == nil {
				t.Fatal("admitted invalid envelope")
			}
		})
	}
	modified := append([]byte(nil), b...)
	modified[400] ^= 1
	if Validate(e, modified, x) == nil {
		t.Fatal("admitted bytewise wav spoof")
	}
	wrong := x
	wrong.SourceID = "unrelated_actor"
	if Validate(e, b, wrong) == nil {
		t.Fatal("accepted self-asserted identity")
	}
}
func TestRejectMalformedPCMAndOutOfBoundsFrame(t *testing.T) {
	e, b, x := synthetic(t, 96000, End)
	a := admitted(t, e, b, x)
	for _, offset := range []int{0, 4, 20, 24, 28, 40} {
		changed := append([]byte(nil), b...)
		changed[offset] ^= 0x40
		if Validate(e, changed, x) == nil {
			t.Errorf("admitted malformed WAV byte offset %d", offset)
		}
	}
	changed := append([]byte(nil), b...)
	changed = append(changed, 0)
	if Validate(e, changed, x) == nil {
		t.Fatal("accepted trailing waveform data")
	}
	for _, frame := range []int64{-1, 40, math.MaxInt64} {
		if _, err := a.FrameAt(frame, 20, 1); err == nil {
			t.Errorf("accepted frame %d", frame)
		}
	}
	if _, err := a.FrameAt(1, 0, 1); err == nil {
		t.Fatal("accepted zero fps")
	}
	if _, err := a.FrameAt(1, 20, 0); err == nil {
		t.Fatal("accepted zero denominator")
	}
}
func TestBeforeSampleDoesNotBorrowFuture(t *testing.T) {
	e, b, x := synthetic(t, 96000, Start)
	e.StateIndices = e.StateIndices[:9]
	if _, err := Admit(e, b, x); err == nil {
		t.Fatal("accepted truncated source history")
	}
}
func TestSessionCannotBeBypassedOrMutated(t *testing.T) {
	e, b, x := synthetic(t, 96000, End)
	var unadmitted *Admitted
	if _, err := unadmitted.FrameAt(1, 20, 1); err == nil {
		t.Fatal("unadmitted frame access")
	}
	a := admitted(t, e, b, x)
	e.StateIndices[9] = 0 // caller mutation cannot change sealed verified copy
	if frame, err := a.FrameAt(1, 20, 1); err != nil || frame.Status != Ready {
		t.Fatalf("admitted session corrupted: %+v %v", frame, err)
	}
}
