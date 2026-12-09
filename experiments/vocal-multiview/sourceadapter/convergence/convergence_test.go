// R12 independent cross-workcell admission: real R10 FrameAt, R11-A rational
// clock and R11-B overlapping-actor scene on original synthetic PCM16 only.
// This does not qualify tissue mechanics, speech, speakers or physical sources.
package convergence_test

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"math"
	"reflect"
	"testing"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/ensemble"
	"example.invalid/vocal-sourceadapter-research/rationalrdte"
)

func mockSource(id string, frames int64, semantics string, sample int16) (sourceadapter.Envelope, []byte, sourceadapter.Expectation) {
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
		binary.LittleEndian.PutUint16(b[44+i*2:46+i*2], uint16(sample))
	}
	digest := sha256.Sum256(b)
	hash := hex.EncodeToString(digest[:])
	indices := make([]int64, 0, (frames+239)/240)
	for i := int64(0); i < frames; i += 240 {
		indices = append(indices, i)
	}
	e := sourceadapter.Envelope{
		Schema: sourceadapter.Schema, Classification: sourceadapter.Classification,
		ScienceStatus: sourceadapter.Unqualified, SourceID: id, SourceVersion: "mock_v1",
		AudioSHA256: hash, SampleRateHz: 48000, AudioSamples: frames,
		TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: semantics,
		StateIndices: indices,
	}
	expected := sourceadapter.Expectation{SourceID: id, SourceVersion: "mock_v1", AudioSHA256: hash}
	return e, b, expected
}

func sameClockState(t *testing.T, item ensemble.Observation, source sourceadapter.FrameReceipt) {
	t.Helper()
	if item.Status != source.Status || !reflect.DeepEqual(item.StateSampleIndex, source.StateSampleIndex) ||
		!reflect.DeepEqual(item.StateEffectiveSample, source.StateEffectiveSample) ||
		!reflect.DeepEqual(item.StateAgeSamples, source.StateAgeSamples) {
		t.Fatalf("R11-A/B source clock or availability disagreement: A=%+v B=%+v", source, item)
	}
}

func TestOriginalR11AandR11BonSameFrozenSourceTree(t *testing.T) {
	a, aw, ax := mockSource("alpha", 96000, sourceadapter.End, 123)
	b, bw, bx := mockSource("beta", 144000, sourceadapter.Start, 124)
	c, cw, cx := mockSource("gamma", 48000, sourceadapter.End, 125)
	scene, err := ensemble.NewScene("original_synthetic_overlap", 192000, []ensemble.Member{
		{ActorID: "alpha", StartSample: 0, Envelope: a, WAV: aw, Expected: ax},
		{ActorID: "beta", StartSample: 4800, Envelope: b, WAV: bw, Expected: bx},
		{ActorID: "gamma", StartSample: 24000, Envelope: c, WAV: cw, Expected: cx},
	})
	if err != nil {
		t.Fatal(err)
	}
	rational, err := rationalrdte.Run(a, aw, ax)
	if err != nil {
		t.Fatal(err)
	}
	if len(rational.Sweeps) != 10 {
		t.Fatal("unexpected prespecified rate cells")
	}
	comparisonCells := 0
	for _, cell := range rational.Sweeps {
		rate := cell.Rate
		if !((rate.Numerator == 20 && rate.Denominator == 1) ||
			(rate.Numerator == 30000 && rate.Denominator == 1001) ||
			(rate.Numerator == 60000 && rate.Denominator == 1001)) {
			continue
		}
		combined, err := scene.Sweep(ensemble.Rate{Numerator: rate.Numerator, Denominator: rate.Denominator})
		if err != nil {
			t.Fatal(err)
		}
		if len(combined.Frames) <= len(cell.Frames) {
			t.Fatalf("scene/source duration collision %v", rate)
		}
		for i, sourceFrame := range cell.Frames {
			joined := combined.Frames[i]
			if joined.FrameIndex != sourceFrame.FrameIndex || joined.GlobalSample != sourceFrame.FrameStartSample {
				t.Fatalf("R11-A/B rational sample clock divergence rate %v frame %d: %+v %+v", rate, i, sourceFrame, joined)
			}
			if len(joined.Actors) != 3 {
				t.Fatalf("actor cardinality changed")
			}
			sameClockState(t, joined.Actors[0], sourceFrame)
			if joined.Actors[0].LocalStartSample == nil || *joined.Actors[0].LocalStartSample != joined.GlobalSample {
				t.Fatalf("source offset mismatch %+v", joined)
			}
			comparisonCells++
		}
		if combined.Frames[len(cell.Frames)].Actors[0].Status != ensemble.Ended {
			t.Fatalf("source terminal not identified rate %+v", rate)
		}
	}
	if comparisonCells != 220 {
		t.Fatalf("expected 40+60+120 independent source-frame comparisons, got %d", comparisonCells)
	}
	sweep, err := scene.Sweep(ensemble.Rate{Numerator: 20, Denominator: 1})
	if err != nil || len(sweep.Frames) != 80 {
		t.Fatalf("four-second 20fps scene rejected %d %v", len(sweep.Frames), err)
	}
	positions := []struct {
		index              int64
		alpha, beta, gamma string
	}{
		{0, sourceadapter.HoldNoInitial, ensemble.NotStarted, ensemble.NotStarted},
		{2, sourceadapter.Ready, sourceadapter.Ready, ensemble.NotStarted},
		{10, sourceadapter.Ready, sourceadapter.Ready, sourceadapter.HoldNoInitial},
		{11, sourceadapter.Ready, sourceadapter.Ready, sourceadapter.Ready},
		{30, sourceadapter.Ready, sourceadapter.Ready, ensemble.Ended},
		{40, ensemble.Ended, sourceadapter.Ready, ensemble.Ended},
		{62, ensemble.Ended, ensemble.Ended, ensemble.Ended},
	}
	for _, p := range positions {
		actors := sweep.Frames[p.index].Actors
		if actors[0].Status != p.alpha || actors[1].Status != p.beta || actors[2].Status != p.gamma {
			t.Fatalf("incorrect overlap/causality status at frame %d: %+v", p.index, actors)
		}
	}
	if _, err = scene.FrameAt(80, ensemble.Rate{Numerator: 20, Denominator: 1}); err == nil {
		t.Fatal("extra end frame admitted")
	}
	t.Logf("PASS original independent R11-A/B convergence: %d same-source observations, 7 staggered actor boundaries, 3 exact rates", comparisonCells)
}

func TestConvergenceMutationAndCausalHolds(t *testing.T) {
	a, aw, ax := mockSource("alpha", 96000, sourceadapter.End, 123)
	b, bw, bx := mockSource("beta", 144000, sourceadapter.Start, 124)
	c, cw, cx := mockSource("gamma", 48000, sourceadapter.End, 125)
	original := []ensemble.Member{{ActorID: "alpha", StartSample: 0, Envelope: a, WAV: aw, Expected: ax}, {ActorID: "beta", StartSample: 4800, Envelope: b, WAV: bw, Expected: bx}, {ActorID: "gamma", StartSample: 24000, Envelope: c, WAV: cw, Expected: cx}}
	tamper := []struct {
		name   string
		mutate func([]ensemble.Member)
	}{
		{"duplicate_actor", func(x []ensemble.Member) { x[1].ActorID = "alpha" }},
		{"duplicate_source", func(x []ensemble.Member) { x[1].Envelope.SourceID = "alpha"; x[1].Expected.SourceID = "alpha" }},
		{"wrong_wav", func(x []ensemble.Member) { x[1].WAV = aw }},
		{"wrong_expected_id", func(x []ensemble.Member) { x[1].Expected.SourceID = "alien" }},
		{"future_scene_exit", func(x []ensemble.Member) { x[2].StartSample = 180000 }},
		{"out_of_scene_start", func(x []ensemble.Member) { x[2].StartSample = 192000 }},
		{"source_clock_spoof", func(x []ensemble.Member) { x[0].Envelope.StateSemantics = "fictional_future_state" }},
	}
	for _, tc := range tamper {
		t.Run(tc.name, func(t *testing.T) {
			m := append([]ensemble.Member(nil), original...)
			tc.mutate(m)
			if _, err := ensemble.NewScene("original_synthetic_overlap", 192000, m); err == nil {
				t.Fatal("false pass")
			}
		})
	}
	if _, err := ensemble.GlobalSampleAtFrame(math.MaxInt64, ensemble.Rate{Numerator: 20, Denominator: 1}); err == nil {
		t.Fatal("global frame overflow was accepted")
	}
	if _, err := rationalrdte.Run(a, aw, sourceadapter.Expectation{SourceID: "reparented", SourceVersion: "mock_v1", AudioSHA256: a.AudioSHA256}); err == nil {
		t.Fatal("forged source identity accepted by A")
	}
	if _, err := ensemble.NewScene("original_synthetic_overlap", 192000, original); err != nil {
		t.Fatalf("baseline changed: %v", err)
	}
}
