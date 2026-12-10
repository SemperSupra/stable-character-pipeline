// R14 jointly admits two already-qualified R13 source families, preserving
// exact take/audio identity. Actor label reuse is NOT speaker/source identity.
// This is an original public synthetic test, not real vocal anatomy.
package integrationr14_test

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"testing"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/ensemble"
	"example.invalid/vocal-sourceadapter-research/scenecritic"
	"example.invalid/vocal-sourceadapter-research/sceneeventbridge"
)

func mock(id string, n, start int64, sem string, constant int16) (ensemble.Member, sceneeventbridge.Proof) {
	pcm := make([]int16, n)
	for i := range pcm {
		pcm[i] = constant
	}
	wav := scenecritic.PCM16(pcm)
	sum := sha256.Sum256(wav)
	sha := hex.EncodeToString(sum[:])
	indices := []int64{}
	for i := int64(0); i < n; i += 240 {
		indices = append(indices, i)
	}
	if sem == sourceadapter.Start {
		indices = append(indices, n)
	}
	env := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: id, SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: n, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sem, StateIndices: indices}
	item := ensemble.Member{ActorID: id, StartSample: start, Envelope: env, WAV: wav, Expected: sourceadapter.Expectation{SourceID: id, SourceVersion: "mock_v1", AudioSHA256: sha}}
	cat := map[string]string{"alpha": "human_voice", "beta": "fauna", "gamma": "alien_voice"}[id]
	return item, sceneeventbridge.Proof{ActorID: id, SourceID: id, SourceVersion: "mock_v1", WAVSHA256: sha, Category: cat}
}
func TestExactSourceNamespaceSeparationAcrossSameActorIDs(t *testing.T) {
	bExpected, bWAVs := scenecritic.Synthesize()
	if err := scenecritic.ValidateExpected(bExpected, bWAVs); err != nil {
		t.Fatal(err)
	}
	originals := []ensemble.Member{}
	proofs := []sceneeventbridge.Proof{}
	aWAVs := map[string][]byte{}
	for _, s := range []struct {
		id       string
		n, start int64
		sem      string
		v        int16
	}{{"alpha", 96000, 0, sourceadapter.End, 123}, {"beta", 144000, 4800, sourceadapter.Start, 124}, {"gamma", 48000, 24000, sourceadapter.End, 125}} {
		m, p := mock(s.id, s.n, s.start, s.sem, s.v)
		originals = append(originals, m)
		proofs = append(proofs, p)
		aWAVs[s.id] = m.WAV
	}
	source, err := ensemble.NewScene("original_synthetic_overlap", 192000, originals)
	if err != nil {
		t.Fatal(err)
	}
	timing, err := source.FrameAt(0, ensemble.Rate{Numerator: 20, Denominator: 1})
	if err != nil || timing.Actors[0].Status != sourceadapter.HoldNoInitial {
		t.Fatalf("fabricated source t=0 state %+v %v", timing, err)
	}
	receipt, err := source.Run()
	if err != nil {
		t.Fatal(err)
	}
	aManifest, aBridge, err := sceneeventbridge.Build(receipt, aWAVs, proofs, sceneeventbridge.V1, nil)
	if err != nil {
		t.Fatal(err)
	}
	if len(aManifest.Tracks) != 3 || len(aManifest.Events) != 3 || aBridge.ManifestSHA256 == "" {
		t.Fatal("A false pass")
	}
	for i, actor := range []string{"alpha", "beta", "gamma"} {
		if aManifest.Tracks[i].ID != actor || aManifest.Tracks[i].SHA256 == bExpected.Markers[i].WAVSHA256 {
			t.Fatal("actor names incorrectly confer equal source identity")
		}
	}
	// Two unrelated takes may deliberately carry same actor label, but the B
	// source-bound observer must NEVER confuse A's PCM with B's coded marker WAV.
	if err = scenecritic.ValidateExpected(bExpected, aWAVs); err == nil {
		t.Fatal("B falsely admitted A as its original source")
	}
	if _, _, err = sceneeventbridge.Build(receipt, bWAVs, proofs, sceneeventbridge.V1, nil); err == nil {
		t.Fatal("A falsely admitted B marker WAVs as its source")
	}
	cues := []sceneeventbridge.Cue{{ActorID: "gamma", TimeSample: 52000, Kind: "synthetic_midcall"}}
	if _, _, err = sceneeventbridge.Build(receipt, aWAVs, proofs, sceneeventbridge.V1, cues); err == nil {
		t.Fatal("fractional cue silently projected into v1")
	}
	v2, _, err := sceneeventbridge.Build(receipt, aWAVs, proofs, sceneeventbridge.V2, cues)
	if err != nil || len(v2.Events) != 4 || v2.Events[3].TimeSample == nil || *v2.Events[3].TimeSample != 52000 {
		t.Fatalf("v2 exact sample metadata lost %v %+v", err, v2.Events)
	}
	t.Log("PASS source ID overlap cannot bypass take SHA, initial causal HOLD preserved and v1 fractional metadata rejected")
}
func TestR13JoinCannotBypassAudioHeaderOrSourceIdentity(t *testing.T) {
	expect, assets := scenecritic.Synthesize()
	b := append([]byte(nil), assets["alpha"]...)
	binary.LittleEndian.PutUint32(b[24:28], 44100)
	copied := map[string][]byte{}
	for k, v := range assets {
		copied[k] = v
	}
	copied["alpha"] = b
	if err := scenecritic.ValidateExpected(expect, copied); err == nil {
		t.Fatal("crossworkcell audio clock forged")
	}
	wrong := expect
	wrong.Markers = append([]scenecritic.Marker(nil), expect.Markers...)
	wrong.Markers[0].ActorID = "beta"
	if err := scenecritic.ValidateExpected(wrong, assets); err == nil {
		t.Fatal("crossworkcell actor mapping reparented")
	}
}
