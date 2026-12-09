package rationalrdte

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"math"
	"reflect"
	"testing"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
)

func mock(t *testing.T, frames int64, sem string) (sourceadapter.Envelope, []byte, sourceadapter.Expectation) {
	t.Helper()
	b := make([]byte, 44+frames*2)
	copy(b[:4], "RIFF")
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
		binary.LittleEndian.PutUint16(b[44+2*i:46+2*i], uint16(v))
	}
	h := sha256.Sum256(b)
	sha := hex.EncodeToString(h[:])
	indices := []int64{}
	for i := int64(0); i < frames; i += 240 {
		indices = append(indices, i)
	}
	if sem == sourceadapter.Start {
		indices = append(indices, frames)
	}
	e := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: "synthetic_clock", SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: frames, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sem, StateIndices: indices}
	return e, b, sourceadapter.Expectation{SourceID: e.SourceID, SourceVersion: e.SourceVersion, AudioSHA256: sha}
}
func TestAllRatesTwoCausalSemantics(t *testing.T) {
	for _, tc := range []struct {
		frames int64
		sem    string
		want   int
	}{{96000, sourceadapter.End, 40}, {144000, sourceadapter.Start, 60}} {
		e, b, x := mock(t, tc.frames, tc.sem)
		a, err := Run(e, b, x)
		if err != nil {
			t.Fatal(err)
		}
		if a.Result != "PASS_SYNTHETIC_RATIONAL_CLOCK_ONLY" || len(a.Sweeps) != 10 {
			t.Fatal("wrong sweep")
		}
		if len(a.Sweeps[0].Frames) != tc.want {
			t.Fatal("20 fps duration miscounted")
		}
		if tc.sem == sourceadapter.End && a.Sweeps[0].Frames[0].Status != sourceadapter.HoldNoInitial {
			t.Fatal("post-state first frame must HOLD")
		}
		if tc.sem == sourceadapter.Start && a.Sweeps[0].Frames[0].Status != sourceadapter.Ready {
			t.Fatal("start-state first frame must READY")
		}
		for _, s := range a.Sweeps {
			if len(s.Frames) == 0 {
				t.Fatal("empty rational sweep")
			}
			for i, f := range s.Frames {
				if f.FrameIndex != int64(i) {
					t.Fatal("out of order")
				}
			}
		}
		b2, err := Run(e, b, x)
		if err != nil || !reflect.DeepEqual(a, b2) {
			t.Fatal("non-deterministic receipt")
		}
	}
}
func TestExactFractionalFrameCounts(t *testing.T) {
	for _, tc := range []struct {
		duration int64
		fps      Rate
		want     int64
	}{{96000, Rate{24000, 1001}, 48}, {96000, Rate{30000, 1001}, 60}, {96000, Rate{60000, 1001}, 120}, {144000, Rate{24000, 1001}, 72}, {144000, Rate{30000, 1001}, 90}, {144000, Rate{60000, 1001}, 180}} {
		got, err := FramesInDuration(tc.duration, 48000, tc.fps)
		if err != nil || got != tc.want {
			t.Fatalf("frames %d/%d -> %d %v want %d", tc.fps.Numerator, tc.fps.Denominator, got, err, tc.want)
		}
	}
}
func TestInvalidAdmissionAndBoundary(t *testing.T) {
	e, b, x := mock(t, 96000, sourceadapter.End)
	badX := x
	badX.SourceID = "spoof"
	if _, err := Run(e, b, badX); err == nil {
		t.Fatal("forged source accepted")
	}
	mut := append([]byte(nil), b...)
	mut[100] ^= 1
	if _, err := Run(e, mut, x); err == nil {
		t.Fatal("tampered WAV accepted")
	}
	e.StateSemantics = "unknown"
	if _, err := Run(e, b, x); err == nil {
		t.Fatal("unknown time semantics accepted")
	}
	for _, r := range []Rate{{0, 1}, {20, 0}, {120001, 1}, {30, 1002}} {
		if _, err := FramesInDuration(96000, 48000, r); err == nil {
			t.Fatalf("bad rate accepted %+v", r)
		}
	}
	if _, err := FramesInDuration(math.MaxInt64, 1, Rate{120000, 1}); err == nil {
		t.Fatal("unbounded frame-budget admitted")
	}
}
