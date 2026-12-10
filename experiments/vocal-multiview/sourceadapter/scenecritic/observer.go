// Actor-labelled sparse original PCM marker observer; no actual source model.
package scenecritic

import (
	"fmt"
	"math"
	"sort"
)

func abs16(x int16) int64 {
	if x < 0 {
		return -int64(x)
	}
	return int64(x)
}
func pulses(pcm []int16) []group {
	found := []group{}
	in := false
	var current group
	for i, v := range pcm {
		a := abs16(v)
		if a >= 3000 {
			if !in {
				current = group{start: int64(i)}
				in = true
			}
			current.end = int64(i) + 1
			if a > current.peak {
				current.peak = a
			}
		} else if in {
			if int64(i)-current.end > 8 {
				if current.end-current.start >= 420 {
					found = append(found, current)
				}
				in = false
			}
		}
	}
	if in && current.end-current.start >= 420 {
		found = append(found, current)
	}
	return found
}
func Observe(s Expectation, assets map[string][]byte, mixed []byte) (Receipt, error) {
	if err := ValidateExpected(s, assets); err != nil {
		return Receipt{}, err
	}
	pcm, err := PCM(mixed, s.SceneSamples)
	if err != nil {
		return Receipt{}, err
	}
	found := pulses(pcm)
	if len(found) != 3 {
		return Receipt{}, fmt.Errorf("expected three audible marker groups, got %d", len(found))
	}
	observations := make([]Observation, 0, 3)
	latencies := make([]int64, 0, 3)
	for i, m := range s.Markers {
		f := found[i]
		want := m.SourceStartSample + m.LocalMarkerSample
		actualWidth := f.end - f.start
		if actualWidth < m.WidthSamples-20 || actualWidth > m.WidthSamples+20 {
			return Receipt{}, fmt.Errorf("actor %s pulse width %d violates native decoding", m.ActorID, actualWidth)
		}
		latencies = append(latencies, f.start-want)
		observations = append(observations, Observation{ActorID: m.ActorID, ExpectedStartSample: want, ObservedStartSample: f.start, ObservedPeak: f.peak, ObservedWidthSamples: actualWidth, RelativeLatencySamples: f.start - want})
	}
	sorted := append([]int64(nil), latencies...)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i] < sorted[j] })
	common := sorted[1]
	if common < 0 || common > s.MaxCommonLatencySamples {
		return Receipt{}, fmt.Errorf("unbounded pipeline marker latency %d samples", common)
	}
	for i, delta := range latencies {
		if int64(math.Abs(float64(delta-common))) > s.MaxRelativeJitterSamples {
			return Receipt{}, fmt.Errorf("actor %s marker is not phase-aligned to common pipeline clock", s.Markers[i].ActorID)
		}
	}
	// The native mixer may apply a common auto-level gain, but cannot swap actor
	// amplitude signatures. Compare ratios so a shared gain does not spoof ID.
	for i := 1; i < 3; i++ {
		got := float64(found[i].peak) / float64(found[0].peak)
		want := float64(s.Markers[i].Amplitude) / float64(s.Markers[0].Amplitude)
		if math.Abs(got/want-1) > 0.12 {
			return Receipt{}, fmt.Errorf("actor %s audio signature was swapped/attenuated", s.Markers[i].ActorID)
		}
	}
	for i := range observations {
		observations[i].RelativeLatencySamples -= common
	}
	return Receipt{Schema: Schema, Classification: Classification, Status: Status, SceneID: s.SceneID, RenderedWAVSHA256: SHA(mixed), SampleRateHz: 48000, SceneSamples: s.SceneSamples, CommonPipelineLatencySamples: common, Observations: observations, ScientificStatus: NoScience, AudibleQuality: "NOT_MEASURED"}, nil
}
