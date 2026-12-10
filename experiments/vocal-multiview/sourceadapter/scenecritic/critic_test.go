package scenecritic

import (
	"encoding/binary"
	"testing"
)

func renderLocal(e Expectation, shifts [3]int64, amps [3]int64, muted int, extra bool) []byte {
	pcm := make([]int16, e.SceneSamples)
	for i, m := range e.Markers {
		if i == muted {
			continue
		}
		start := m.SourceStartSample + m.LocalMarkerSample + shifts[i]
		amplitude := m.Amplitude
		if amps[i] != 0 {
			amplitude = amps[i]
		}
		for j := int64(0); j < m.WidthSamples; j++ {
			p := start + j
			if p >= 0 && p < int64(len(pcm)) {
				pcm[p] = int16(amplitude)
			}
		}
	}
	if extra {
		for i := int64(150000); i < 150480; i++ {
			pcm[i] = 5500
		}
	}
	return PCM16(pcm)
}
func TestOriginalIndependentCodedMarkerObserver(t *testing.T) {
	expected, assets := Synthesize()
	for _, latency := range []int64{0, 240, 480} {
		b := renderLocal(expected, [3]int64{latency, latency, latency}, [3]int64{}, -1, false)
		r, err := Observe(expected, assets, b)
		if err != nil {
			t.Fatalf("valid pipeline delay %d rejected: %v", latency, err)
		}
		if r.CommonPipelineLatencySamples != latency || len(r.Observations) != 3 || r.RenderedWAVSHA256 != SHA(b) || r.Status != Status {
			t.Fatalf("bad receipt %+v", r)
		}
		for _, o := range r.Observations {
			if o.RelativeLatencySamples != 0 || o.ObservedWidthSamples != 480 {
				t.Fatalf("bad actor causal timing %+v", o)
			}
		}
	}
}
func TestObservedAudioCannotBeShiftedMutedOrMisattributed(t *testing.T) {
	expected, assets := Synthesize()
	cases := []struct {
		name   string
		shifts [3]int64
		amps   [3]int64
		mute   int
		extra  bool
	}{
		{"gamma_shift_20ms", [3]int64{0, 0, 960}, [3]int64{}, -1, false},
		{"beta_shift_40ms", [3]int64{0, 1920, 0}, [3]int64{}, -1, false},
		{"whole_mix_shift_20ms", [3]int64{960, 960, 960}, [3]int64{}, -1, false},
		{"beta_muted", [3]int64{}, [3]int64{}, 1, false},
		{"swapped_beta_gamma_signatures", [3]int64{}, [3]int64{0, 10000, 7000}, -1, false},
		{"phantom_fourth_actor_marker", [3]int64{}, [3]int64{}, -1, true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			b := renderLocal(expected, tc.shifts, tc.amps, tc.mute, tc.extra)
			if _, err := Observe(expected, assets, b); err == nil {
				t.Fatal("false pass")
			}
		})
	}
}
func TestFrozenSourceAndFormatHolds(t *testing.T) {
	e, assets := Synthesize()
	good := renderLocal(e, [3]int64{}, [3]int64{}, -1, false)
	if err := ValidateExpected(e, assets); err != nil {
		t.Fatal(err)
	}
	cases := []struct {
		name   string
		change func(*Expectation, map[string][]byte, []byte) []byte
	}{
		{"source_sha_forged", func(e *Expectation, _ map[string][]byte, b []byte) []byte { e.Markers[0].WAVSHA256 = "bad"; return b }},
		{"source_bytes_mutated", func(_ *Expectation, a map[string][]byte, b []byte) []byte {
			c := append([]byte(nil), a["alpha"]...)
			c[5000] ^= 1
			a["alpha"] = c
			return b
		}},
		{"wrong_scene_identity", func(e *Expectation, _ map[string][]byte, b []byte) []byte { e.SceneID = "different_scene"; return b }},
		{"wrong_source_start", func(e *Expectation, _ map[string][]byte, b []byte) []byte {
			e.Markers[2].SourceStartSample += 1
			return b
		}},
		{"missing_one_pcm_sample", func(_ *Expectation, _ map[string][]byte, b []byte) []byte { return b[:len(b)-2] }},
		{"wrong_pcm_rate", func(_ *Expectation, _ map[string][]byte, b []byte) []byte {
			c := append([]byte(nil), b...)
			binary.LittleEndian.PutUint32(c[24:28], 44100)
			return c
		}},
		{"extra_WAV_data", func(_ *Expectation, _ map[string][]byte, b []byte) []byte {
			return append(append([]byte(nil), b...), 0, 0)
		}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			copyE := e
			copyE.Markers = append([]Marker(nil), e.Markers...)
			copyA := map[string][]byte{}
			for k, v := range assets {
				copyA[k] = v
			}
			m := tc.change(&copyE, copyA, good)
			if _, err := Observe(copyE, copyA, m); err == nil {
				t.Fatal("false pass")
			}
		})
	}
}
func TestFixtureEmissionExclusive(t *testing.T) {
	out := t.TempDir() + "/fixture"
	if err := Emit(out); err != nil {
		t.Fatal(err)
	}
	if err := Emit(out); err == nil {
		t.Fatal("overwrote prior original source fixtures")
	}
}

// First local RED: native FFmpeg WAV includes a bounded LIST/INFO metadata
// chunk, so 44-byte fixed-header-only decoder wrongly rejected valid PCM.
// This regression admits ordinary RIFF chunking while rejecting malformed,
// duplicate, oversized and missing data chunks, without accepting arbitrary RIFF.
func TestNativeFFmpegAncillaryRIFFButFailClosed(t *testing.T) {
	expected, assets := Synthesize()
	clean := renderLocal(expected, [3]int64{239, 239, 239}, [3]int64{}, -1, false)
	listChunk := []byte{'L', 'I', 'S', 'T', 4, 0, 0, 0, 'I', 'N', 'F', 'O'}
	native := make([]byte, 0, len(clean)+len(listChunk))
	native = append(native, clean[:36]...)
	native = append(native, listChunk...)
	native = append(native, clean[36:]...)
	binary.LittleEndian.PutUint32(native[4:8], uint32(len(native)-8))
	if _, err := Observe(expected, assets, native); err != nil {
		t.Fatalf("valid native FFmpeg LIST chunk rejected: %v", err)
	}
	tests := []struct {
		name string
		bad  func([]byte) []byte
	}{
		{"bad_RIFF_total_length", func(b []byte) []byte { binary.LittleEndian.PutUint32(b[4:8], 9); return b }},
		{"LIST_inflated_chunk_size", func(b []byte) []byte { binary.LittleEndian.PutUint32(b[40:44], 4000); return b }},
		{"LIST_unknown_tag", func(b []byte) []byte { copy(b[36:40], "ZZZZ"); return b }},
		{"duplicate_data_chunk", func(b []byte) []byte {
			b = append(b, []byte{'d', 'a', 't', 'a', 0, 0, 0, 0}...)
			binary.LittleEndian.PutUint32(b[4:8], uint32(len(b)-8))
			return b
		}},
		{"missing_data_chunk", func(b []byte) []byte { copy(b[48:52], "ZZZZ"); return b }},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			b := append([]byte(nil), native...)
			b = tc.bad(b)
			if _, err := Observe(expected, assets, b); err == nil {
				t.Fatal("malformed native RIFF passed")
			}
		})
	}
}
