package ensemble

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"math"
	"math/big"
	"reflect"
	"testing"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
)

func synthetic(t *testing.T, id string, frames int64, sem string, freq float64, start int64) Member {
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
		v := int16(math.Round(6000 * math.Sin(2*math.Pi*freq*float64(i)/48000)))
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
	e := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: id, SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: frames, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sem, StateIndices: indices}
	return Member{ActorID: id, StartSample: start, Envelope: e, WAV: b, Expected: sourceadapter.Expectation{SourceID: id, SourceVersion: e.SourceVersion, AudioSHA256: sha}}
}
func scene(t *testing.T) *Scene {
	t.Helper()
	inputs := []Member{synthetic(t, "alpha", 96000, sourceadapter.End, 160, 0), synthetic(t, "beta", 144000, sourceadapter.Start, 215, 4800), synthetic(t, "gamma", 48000, sourceadapter.End, 310, 24000)}
	s, e := NewScene("original_synthetic_overlap", 192000, inputs)
	if e != nil {
		t.Fatal(e)
	}
	return s
}
func TestAllLifecycleBoundariesAt20fps(t *testing.T) {
	s := scene(t)
	cases := []struct {
		frame int64
		want  []string
	}{{0, []string{sourceadapter.HoldNoInitial, NotStarted, NotStarted}}, {2, []string{sourceadapter.Ready, sourceadapter.Ready, NotStarted}}, {10, []string{sourceadapter.Ready, sourceadapter.Ready, sourceadapter.HoldNoInitial}}, {11, []string{sourceadapter.Ready, sourceadapter.Ready, sourceadapter.Ready}}, {40, []string{Ended, sourceadapter.Ready, Ended}}, {62, []string{Ended, Ended, Ended}}, {79, []string{Ended, Ended, Ended}}}
	for _, c := range cases {
		r, err := s.FrameAt(c.frame, Rate{20, 1})
		if err != nil {
			t.Fatal(err)
		}
		var actual []string
		for _, a := range r.Actors {
			actual = append(actual, a.Status)
		}
		if !reflect.DeepEqual(actual, c.want) {
			t.Fatalf("frame %d got %v expected %v", c.frame, actual, c.want)
		}
	}
	if _, err := s.FrameAt(80, Rate{20, 1}); err == nil {
		t.Fatal("accepted frame at scene end")
	}
	r, _ := s.FrameAt(11, Rate{20, 1})
	g := r.Actors[2]
	if g.LocalStartSample == nil || *g.LocalStartSample != 2400 || g.StateSampleIndex == nil || *g.StateSampleIndex != 2160 || g.StateEffectiveSample == nil || *g.StateEffectiveSample != 2161 || g.StateAgeSamples == nil || *g.StateAgeSamples != 239 {
		t.Fatalf("causal gamma error %+v", g)
	}
}
func TestRationalCrossActorSourceTime(t *testing.T) {
	s := scene(t)
	for _, rate := range Rates {
		out, err := s.Sweep(rate)
		if err != nil {
			t.Fatal(err)
		}
		if len(out.Frames) == 0 {
			t.Fatal("no frames")
		}
		for i, f := range out.Frames {
			exact := new(big.Int).Mul(big.NewInt(int64(i)), big.NewInt(48000*rate.Denominator))
			exact.Quo(exact, big.NewInt(rate.Numerator))
			if f.GlobalSample != exact.Int64() {
				t.Fatalf("fraction wrong at %d", i)
			}
			if len(f.Actors) != 3 {
				t.Fatal("lost actor")
			}
			for _, a := range f.Actors {
				if a.Status == sourceadapter.Ready {
					if a.LocalStartSample == nil || a.StateEffectiveSample == nil || a.StateAgeSamples == nil || *a.StateEffectiveSample > *a.LocalStartSample || *a.StateAgeSamples >= 240 {
						t.Fatalf("future/stale source %+v", a)
					}
				}
			}
		}
	}
}
func TestSourceForgeryAndBoundsReject(t *testing.T) {
	a := synthetic(t, "alpha", 96000, sourceadapter.End, 160, 0)
	b := synthetic(t, "beta", 144000, sourceadapter.Start, 215, 4800)
	for _, m := range [][]Member{{a, a}, {a, {ActorID: "alpha", Envelope: b.Envelope, WAV: b.WAV, Expected: b.Expected, StartSample: b.StartSample}}} {
		if _, err := NewScene("scene", 192000, m); err == nil {
			t.Fatal("duplicate actor admitted")
		}
	}
	dupe := b
	dupe.Envelope.SourceID = "alpha"
	dupe.Expected.SourceID = "alpha"
	if _, err := NewScene("scene", 192000, []Member{a, dupe}); err == nil {
		t.Fatal("duplicate source admitted")
	}
	b.StartSample = -1
	if _, err := NewScene("scene", 192000, []Member{b}); err == nil {
		t.Fatal("negative scene offset")
	}
	b.StartSample = 60000
	if _, err := NewScene("scene", 192000, []Member{b}); err == nil {
		t.Fatal("scene overrun")
	}
	b.StartSample = 4800
	b.Expected.SourceID = "faked"
	if _, err := NewScene("scene", 192000, []Member{b}); err == nil {
		t.Fatal("forged expected ID")
	}
	b.Expected.SourceID = "beta"
	b.WAV[150] ^= 1
	if _, err := NewScene("scene", 192000, []Member{b}); err == nil {
		t.Fatal("tampered WAV")
	}
	if _, err := NewScene("scene", 0, []Member{a}); err == nil {
		t.Fatal("zero scene admitted")
	}
	if _, err := NewScene("BAD SCENE", 192000, []Member{a}); err == nil {
		t.Fatal("malformed scene ID admitted")
	}
}
func TestSceneImmutableAndDeterministic(t *testing.T) {
	a := synthetic(t, "alpha", 96000, sourceadapter.End, 160, 0)
	s, err := NewScene("scene", 192000, []Member{a})
	if err != nil {
		t.Fatal(err)
	}
	a.Envelope.StateIndices[9] = 9999
	a.WAV[55] ^= 2
	a.ActorID = "reparent"
	x, err := s.FrameAt(1, Rate{20, 1})
	if err != nil || x.Actors[0].SourceID != "alpha" || x.Actors[0].Status != sourceadapter.Ready {
		t.Fatalf("mutation changed session %+v %v", x, err)
	}
	first, err := s.Run()
	if err != nil {
		t.Fatal(err)
	}
	second, err := s.Run()
	if err != nil || !reflect.DeepEqual(first, second) {
		t.Fatal("nondeterministic ensemble receipt")
	}
}
func TestInvalidRateAndUnadmitted(t *testing.T) {
	var s *Scene
	if _, err := s.FrameAt(1, Rate{20, 1}); err == nil {
		t.Fatal("nil scene allowed")
	}
	valid := scene(t)
	for _, rate := range []Rate{{0, 1}, {20, 0}, {120001, 1}, {30000, 1002}} {
		if _, err := valid.FrameAt(1, rate); err == nil {
			t.Fatalf("invalid rate %+v accepted", rate)
		}
	}
	if _, err := valid.FrameAt(-1, Rate{20, 1}); err == nil {
		t.Fatal("negative frame admitted")
	}
	if _, err := valid.FrameAt(math.MaxInt64, Rate{20, 1}); err == nil {
		t.Fatal("overflow admitted")
	}
}
