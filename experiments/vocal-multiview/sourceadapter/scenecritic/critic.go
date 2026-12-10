// Package scenecritic is an independent original-synthetic PCM witness of
// rendered scene audio: three sparse, actor-coded pulses at known local sample
// indices. It does NOT mix audio, identify real speakers or certify physiology.
package scenecritic

import (
	"errors"
)

const Schema = "vocal_rendered_pcm_cue_critic.v0"
const Classification = "PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL"
const Status = "PASS_ORIGINAL_SYNTHETIC_ACTOR_MARKERS_ONLY"
const NoScience = "NOT_QUALIFIED"

type Marker struct {
	ActorID               string `json:"actor_id"`
	SourceStartSample     int64  `json:"source_start_sample"`
	LocalMarkerSample     int64  `json:"local_marker_sample"`
	SourceDurationSamples int64  `json:"source_duration_samples"`
	Amplitude             int64  `json:"amplitude"`
	WidthSamples          int64  `json:"width_samples"`
	WAVSHA256             string `json:"wav_sha256"`
}
type Expectation struct {
	Schema                   string   `json:"schema"`
	Classification           string   `json:"classification"`
	SceneID                  string   `json:"scene_id"`
	SampleRateHz             int64    `json:"sample_rate_hz"`
	SceneSamples             int64    `json:"scene_samples"`
	MaxCommonLatencySamples  int64    `json:"max_common_latency_samples"`
	MaxRelativeJitterSamples int64    `json:"max_relative_jitter_samples"`
	Markers                  []Marker `json:"markers"`
}
type Observation struct {
	ActorID                string `json:"actor_id"`
	ExpectedStartSample    int64  `json:"expected_start_sample"`
	ObservedStartSample    int64  `json:"observed_start_sample"`
	ObservedPeak           int64  `json:"observed_peak_abs_pcm"`
	ObservedWidthSamples   int64  `json:"observed_width_samples"`
	RelativeLatencySamples int64  `json:"relative_latency_samples"`
}
type Receipt struct {
	Schema                       string        `json:"schema"`
	Classification               string        `json:"classification"`
	Status                       string        `json:"status"`
	SceneID                      string        `json:"scene_id"`
	RenderedWAVSHA256            string        `json:"rendered_wav_sha256"`
	SampleRateHz                 int64         `json:"sample_rate_hz"`
	SceneSamples                 int64         `json:"scene_samples"`
	CommonPipelineLatencySamples int64         `json:"common_pipeline_latency_samples"`
	Observations                 []Observation `json:"observations"`
	ScientificStatus             string        `json:"scientific_status"`
	AudibleQuality               string        `json:"audible_quality"`
}
type group struct {
	start, end int64
	peak       int64
}

func ValidateExpected(s Expectation, assets map[string][]byte) error {
	if s.Schema != Schema || s.Classification != Classification || s.SceneID != "original_synthetic_overlap" || s.SampleRateHz != 48000 || s.SceneSamples != 192000 || s.MaxCommonLatencySamples < 0 || s.MaxCommonLatencySamples > 960 || s.MaxRelativeJitterSamples < 0 || s.MaxRelativeJitterSamples > 48 || len(s.Markers) != 3 || len(assets) != 3 {
		return errors.New("unadmitted critic scope/clock")
	}
	expectedIDs := []string{"alpha", "beta", "gamma"}
	seen := map[string]bool{}
	for i, m := range s.Markers {
		if m.ActorID != expectedIDs[i] || seen[m.ActorID] || m.SourceStartSample < 0 || m.SourceStartSample%48 != 0 || m.SourceDurationSamples < 480 || m.SourceStartSample+m.SourceDurationSamples > s.SceneSamples || m.LocalMarkerSample < 0 || m.LocalMarkerSample+m.WidthSamples > m.SourceDurationSamples || m.WidthSamples != 480 || m.Amplitude < 3500 || m.Amplitude > 14000 {
			return errors.New("invalid original synthetic actor marker")
		}
		seen[m.ActorID] = true
		input, ok := assets[m.ActorID]
		if !ok {
			return errors.New("missing source asset")
		}
		if SHA(input) != m.WAVSHA256 {
			return errors.New("source asset digest differs from frozen expectation")
		}
		pcm, err := PCM(input, m.SourceDurationSamples)
		if err != nil {
			return err
		}
		for j, v := range pcm {
			want := int16(0)
			if int64(j) >= m.LocalMarkerSample && int64(j) < m.LocalMarkerSample+m.WidthSamples {
				want = int16(m.Amplitude)
			}
			if v != want {
				return errors.New("source marker fingerprint mismatch")
			}
		}
	}
	return nil
}
