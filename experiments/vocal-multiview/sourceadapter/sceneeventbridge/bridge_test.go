package sceneeventbridge

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"math"
	"testing"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/ensemble"
)

func syntheticActor(t *testing.T, id string, length, start int64, sem string, hz float64) (ensemble.Member, Proof) {
	t.Helper()
	b := make([]byte, 44+length*2)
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
	binary.LittleEndian.PutUint32(b[40:44], uint32(length*2))
	for i := int64(0); i < length; i++ {
		v := int16(math.Round(6000 * math.Sin(2*math.Pi*hz*float64(i)/48000)))
		binary.LittleEndian.PutUint16(b[44+2*i:46+2*i], uint16(v))
	}
	sum := sha256.Sum256(b)
	sha := hex.EncodeToString(sum[:])
	indices := []int64{}
	for i := int64(0); i < length; i += 240 {
		indices = append(indices, i)
	}
	if sem == sourceadapter.Start {
		indices = append(indices, length)
	}
	env := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: Public, ScienceStatus: HoldNoPhysics, SourceID: id, SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: length, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sem, StateIndices: indices}
	item := ensemble.Member{ActorID: id, StartSample: start, Envelope: env, WAV: b, Expected: sourceadapter.Expectation{SourceID: id, SourceVersion: "mock_v1", AudioSHA256: sha}}
	category := map[string]string{"alpha": "human_voice", "beta": "fauna", "gamma": "alien_voice"}[id]
	return item, Proof{ActorID: id, SourceID: id, SourceVersion: "mock_v1", WAVSHA256: sha, Category: category}
}
func sceneFixture(t *testing.T) (ensemble.Receipt, map[string][]byte, []Proof) {
	t.Helper()
	items := []ensemble.Member{}
	proofs := []Proof{}
	assets := map[string][]byte{}
	for _, s := range []struct {
		id            string
		length, start int64
		sem           string
		hz            float64
	}{{"alpha", 96000, 0, sourceadapter.End, 160}, {"beta", 144000, 4800, sourceadapter.Start, 215}, {"gamma", 48000, 24000, sourceadapter.End, 310}} {
		item, p := syntheticActor(t, s.id, s.length, s.start, s.sem, s.hz)
		items = append(items, item)
		proofs = append(proofs, p)
		assets[s.id] = item.WAV
	}
	sc, err := ensemble.NewScene("original_synthetic_overlap", 192000, items)
	if err != nil {
		t.Fatal(err)
	}
	receipt, err := sc.Run()
	if err != nil {
		t.Fatal(err)
	}
	return receipt, assets, proofs
}
func TestExistingGoSceneCompatibleV1AndSampleExactV2(t *testing.T) {
	r, assets, proofs := sceneFixture(t)
	for _, version := range []string{V1, V2} {
		cues := []Cue{}
		if version == V2 {
			cues = append(cues, Cue{ActorID: "gamma", TimeSample: 52000, Kind: "synthetic_midcall"}, Cue{ActorID: "beta", TimeSample: 70000, Kind: "synthetic_midcall"})
		}
		m, receipt, err := Build(r, assets, proofs, version, cues)
		if err != nil {
			t.Fatal(err)
		}
		if len(m.Tracks) != 3 || len(m.Events) != 3+len(cues) || m.DurationMS != 4000 || receipt.SourceCount != 3 || receipt.ManifestSHA256 == "" {
			t.Fatalf("invalid %s bridge %+v %+v", version, m, receipt)
		}
		if m.Tracks[0].StartMS != 0 || m.Tracks[1].StartMS != 100 || m.Tracks[2].StartMS != 500 {
			t.Fatalf("clock drift %+v", m.Tracks)
		}
		if m.Tracks[0].DurationMS != 2000 || m.Tracks[1].DurationMS != 3000 || m.Tracks[2].DurationMS != 1000 {
			t.Fatal("durations drift")
		}
		if version == V1 {
			if m.Events[0].TimeSample != nil {
				t.Fatal("v1 event contains v2 sample")
			}
		} else {
			if m.Events[3].TimeMS != 1083 || *m.Events[3].TimeSample != 52000 || m.Events[4].TimeMS != 1458 || *m.Events[4].TimeSample != 70000 {
				t.Fatalf("v2 exact sample projection %+v", m.Events)
			}
		}
		data, err := json.Marshal(m)
		if err != nil {
			t.Fatal(err)
		}
		d := sha256.Sum256(data)
		if receipt.ManifestSHA256 != hex.EncodeToString(d[:]) {
			t.Fatal("canonical scene hash disagreement")
		}
		t.Logf("PASS %s 3 original source hashes, exact 100/500ms track starts, %d events, source manifest SHA %s", version, len(m.Events), receipt.ManifestSHA256)
	}
}
func TestFailClosedProvenanceClockAndSourceMutations(t *testing.T) {
	r, assets, proofs := sceneFixture(t)
	tests := []struct {
		name   string
		change func(*ensemble.Receipt, map[string][]byte, []Proof)
	}{
		{"unknown_classification", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) {
			r.Classification = "PRIVATE_FINAL_CHARACTER_VOICE"
		}},
		{"unknown_science", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.ScientificStatus = "measured_anatomy" }},
		{"rate_44100", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.SampleRateHz = 44100 }},
		{"fractional_scene_duration", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.DurationSamples++ }},
		{"fractional_track_start", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.Sources[1].SourceStartSample++ }},
		{"fractional_track_duration", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.Sources[1].SourceDurationSamples++ }},
		{"same_rate_wrong_wav", func(_ *ensemble.Receipt, a map[string][]byte, _ []Proof) { a["beta"] = a["alpha"] }},
		{"valid_format_byte_tamper", func(_ *ensemble.Receipt, a map[string][]byte, _ []Proof) {
			c := append([]byte(nil), a["beta"]...)
			c[58] ^= 9
			a["beta"] = c
		}},
		{"spoofed_source", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.Sources[0].SourceID = "other_voice" }},
		{"spoofed_proof", func(_ *ensemble.Receipt, _ map[string][]byte, p []Proof) { p[0].SourceVersion = "other_version" }},
		{"duplicate_actor", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.Sources[1].ActorID = "alpha" }},
		{"unknown_category", func(_ *ensemble.Receipt, _ map[string][]byte, p []Proof) { p[1].Category = "untrusted_private" }},
		{"false_state_origin", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) {
			r.Sources[0].StateSemantics = "future_state"
		}},
		{"wrong_cadence", func(r *ensemble.Receipt, _ map[string][]byte, _ []Proof) { r.Sources[0].StateCadenceSamples = 239 }},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			changed := r
			changed.Sources = append([]ensemble.BoundSource(nil), r.Sources...)
			a := map[string][]byte{}
			for k, v := range assets {
				a[k] = v
			}
			p := append([]Proof(nil), proofs...)
			tc.change(&changed, a, p)
			if _, _, err := Build(changed, a, p, V1, nil); err == nil {
				t.Fatal("accepted mutation")
			}
		})
	}
}
func TestExactV2CueAndNoLossyV1Projection(t *testing.T) {
	r, a, p := sceneFixture(t)
	cases := []struct {
		name, version string
		cue           Cue
		good          bool
	}{
		{"v1_52000_holds", V1, Cue{"gamma", 52000, "synthetic_cue"}, false},
		{"v1_exact_48000_passes", V1, Cue{"gamma", 48000, "synthetic_cue"}, true},
		{"v2_52000_exact_passes", V2, Cue{"gamma", 52000, "synthetic_cue"}, true},
		{"v2_outside_actor", V2, Cue{"gamma", 73000, "synthetic_cue"}, false},
		{"unknown_actor", V2, Cue{"delta", 52000, "synthetic_cue"}, false},
		{"invalid_cue_kind", V2, Cue{"gamma", 52000, "Invalid Kind"}, false},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, _, err := Build(r, a, p, tc.version, []Cue{tc.cue})
			if (err == nil) != tc.good {
				t.Fatalf("unexpected result %v", err)
			}
		})
	}
}
