package morphstate

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"math"
	"strings"
	"testing"
)

func tetra(scale, shift float64) Mesh {
	return Mesh{ComponentID: "fictional_cavity_a", MaterialStatus: "UNMEASURED", Vertices: []Vec3{{shift, 0, 0}, {shift + 0.02*scale, 0, 0}, {shift, 0.02, 0}, {shift, 0, 0.02}}, Triangles: []Triangle{{0, 2, 1}, {0, 1, 3}, {0, 3, 2}, {1, 2, 3}}}
}
func synthetic() (Evidence, sourceadapter.Envelope, []byte, sourceadapter.Expectation) {
	n := int64(96000)
	wav := make([]byte, 44+2*n)
	copy(wav[:4], "RIFF")
	copy(wav[8:12], "WAVE")
	copy(wav[12:16], "fmt ")
	copy(wav[36:40], "data")
	binary.LittleEndian.PutUint32(wav[4:8], uint32(len(wav)-8))
	binary.LittleEndian.PutUint32(wav[16:20], 16)
	binary.LittleEndian.PutUint16(wav[20:22], 1)
	binary.LittleEndian.PutUint16(wav[22:24], 1)
	binary.LittleEndian.PutUint32(wav[24:28], 48000)
	binary.LittleEndian.PutUint32(wav[28:32], 96000)
	binary.LittleEndian.PutUint16(wav[32:34], 2)
	binary.LittleEndian.PutUint16(wav[34:36], 16)
	binary.LittleEndian.PutUint32(wav[40:44], uint32(2*n))
	for i := int64(0); i < n; i++ {
		binary.LittleEndian.PutUint16(wav[44+2*i:46+2*i], uint16(int16(1234)))
	}
	sum := sha256.Sum256(wav)
	sha := hex.EncodeToString(sum[:])
	indices := []int64{}
	for i := int64(0); i < n; i += 240 {
		indices = append(indices, i)
	}
	env := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: "synthetic_post", SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: n, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sourceadapter.End, StateIndices: indices}
	ob := []Observation{{0, tetra(1, 0)}, {1, tetra(1, 0.01)}, {2400, tetra(1, 0.02)}, {4800, tetra(.8, 0.02)}, {9600, tetra(1, 0.08)}}
	m := Evidence{Schema: Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: env.SourceID, SourceVersion: env.SourceVersion, AudioSHA256: sha, SampleRateHz: 48000, TimeOriginSample: 0, StateSemantics: sourceadapter.End, GeometricKind: Kind, AcousticBoundaryEvidence: "UNMEASURED", Observations: ob}
	return m, env, wav, sourceadapter.Expectation{SourceID: env.SourceID, SourceVersion: env.SourceVersion, AudioSHA256: sha}
}
func TestActualCausalMorphStateAndVolumeEvidence(t *testing.T) {
	m, e, w, x := synthetic()
	b, err := Admit(m, e, w, x)
	if err != nil {
		t.Fatal(err)
	}
	r, err := b.Run([]int64{0, 1, 1200, 2400, 4800, 9600})
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Frames) != 6 || r.Frames[0].Status != sourceadapter.HoldNoInitial || r.Frames[0].SignedVolumeM3 != nil || r.Frames[2].Status != HoldNoMesh {
		t.Fatalf("causal mesh admission false: %+v", r.Frames)
	}
	if r.Frames[1].Status != sourceadapter.Ready || *r.Frames[1].SourceStateEffectiveSample != 1 || *r.Frames[1].SourceStateAgeSamples != 0 {
		t.Fatalf("wrong 1-sample causal state %+v", r.Frames[1])
	}
	if r.Frames[3].Status != sourceadapter.Ready || *r.Frames[3].SourceStateEffectiveSample != 2161 || *r.Frames[3].SourceStateAgeSamples != 239 {
		t.Fatalf("wrong 2400-sample causal state %+v", r.Frames[3])
	}
	if r.Frames[4].GeometryStatus != StatusChange || math.Abs(*r.Frames[4].RelativeVolumeDeviationPct+20) > 1e-8 {
		t.Fatalf("volume shrink undisclosed %+v", r.Frames[4])
	}
	if r.Frames[5].GeometryStatus != StatusStable || math.Abs(*r.Frames[5].RelativeVolumeDeviationPct) > 1e-8 {
		t.Fatalf("rigid translation volume changed %+v", r.Frames[5])
	}
	if _, err = b.FrameAtSample(96000); err == nil {
		t.Fatal("end of sound admitted")
	}
	t.Logf("PASS source post-sample t0 HOLD, sample2400 causal effective2161, invented closed mesh: rigid volume invariant, squeezed volume -20 percent; material physics UNQUALIFIED")
}
func TestRejectFalseTopologicalAndSourceClaims(t *testing.T) {
	m, e, w, x := synthetic()
	cases := map[string]func(*Evidence){
		"false_physiology": func(a *Evidence) { a.ScienceStatus = "ANATOMICAL_CALIBRATED" },
		"false_pressure":   func(a *Evidence) { a.AcousticBoundaryEvidence = "MEASURED_1ATM" },
		"wrong_source":     func(a *Evidence) { a.SourceID = "other" },
		"wrong_digest":     func(a *Evidence) { a.AudioSHA256 = strings.Repeat("0", 64) },
		"wrong_clock":      func(a *Evidence) { a.SampleRateHz = 44100 },
		"time_origin":      func(a *Evidence) { a.TimeOriginSample = 1 },
		"wrong_semantics":  func(a *Evidence) { a.StateSemantics = "sample_start" },
		"duplicate_frame":  func(a *Evidence) { a.Observations[1].SampleIndex = 0 },
		"missing_close":    func(a *Evidence) { a.Observations[1].Mesh.Triangles = a.Observations[1].Mesh.Triangles[:3] },
		"winding":          func(a *Evidence) { a.Observations[1].Mesh.Triangles[0] = Triangle{0, 1, 2} },
		"negative_volume": func(a *Evidence) {
			a.Observations[1].Mesh.Triangles = []Triangle{{0, 1, 2}, {0, 3, 1}, {0, 2, 3}, {1, 3, 2}}
		},
		"nonfinite":     func(a *Evidence) { a.Observations[1].Mesh.Vertices[0][0] = math.NaN() },
		"bad_material":  func(a *Evidence) { a.Observations[1].Mesh.MaterialStatus = "TRUE_TISSUE" },
		"bad_component": func(a *Evidence) { a.Observations[1].Mesh.ComponentID = "validated_vocal_fold" },
	}
	for name, change := range cases {
		t.Run(name, func(t *testing.T) {
			u := m
			u.Observations = append([]Observation(nil), m.Observations...)
			for i := range u.Observations {
				mm := u.Observations[i].Mesh
				mm.Vertices = append([]Vec3(nil), mm.Vertices...)
				mm.Triangles = append([]Triangle(nil), mm.Triangles...)
				u.Observations[i].Mesh = mm
			}
			change(&u)
			if _, err := Admit(u, e, w, x); err == nil {
				t.Fatal("admitted hostile metric or source")
			}
		})
	}
	bad := append([]byte(nil), w...)
	bad[44] ^= 1
	if _, err := Admit(m, e, bad, x); err == nil {
		t.Fatal("wav corruption admitted")
	}
	b, err := Admit(m, e, w, x)
	if err != nil {
		t.Fatal(err)
	}
	m.Observations[1].Mesh.Vertices[1][0] = 99 // caller cannot alter sealed topology
	if f, err := b.FrameAtSample(1); err != nil || f.Status != sourceadapter.Ready {
		t.Fatalf("admitted session mutated %+v %v", f, err)
	}
	if _, err = b.Run([]int64{1, 1}); err == nil {
		t.Fatal("duplicate query accepted")
	}
}
