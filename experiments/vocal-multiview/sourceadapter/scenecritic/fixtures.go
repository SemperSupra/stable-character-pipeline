package scenecritic

import (
	"encoding/binary"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
)

// Original public toy fixtures. No real voice, identity or anatomical source.
var FixtureMarkers = []Marker{
	{ActorID: "alpha", SourceStartSample: 0, LocalMarkerSample: 4800, SourceDurationSamples: 96000, Amplitude: 5500, WidthSamples: 480},
	{ActorID: "beta", SourceStartSample: 4800, LocalMarkerSample: 9600, SourceDurationSamples: 144000, Amplitude: 7000, WidthSamples: 480},
	{ActorID: "gamma", SourceStartSample: 24000, LocalMarkerSample: 14400, SourceDurationSamples: 48000, Amplitude: 10000, WidthSamples: 480},
}

func PCM16(pcm []int16) []byte {
	b := make([]byte, 44+2*len(pcm))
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
	binary.LittleEndian.PutUint32(b[40:44], uint32(len(pcm)*2))
	for i, v := range pcm {
		binary.LittleEndian.PutUint16(b[44+2*i:46+2*i], uint16(v))
	}
	return b
}
func Synthesize() (Expectation, map[string][]byte) {
	e := Expectation{Schema: Schema, Classification: Classification, SceneID: "original_synthetic_overlap", SampleRateHz: 48000, SceneSamples: 192000, MaxCommonLatencySamples: 480, MaxRelativeJitterSamples: 12}
	assets := make(map[string][]byte, 3)
	for _, m := range FixtureMarkers {
		b := make([]int16, m.SourceDurationSamples)
		for i := m.LocalMarkerSample; i < m.LocalMarkerSample+m.WidthSamples; i++ {
			b[i] = int16(m.Amplitude)
		}
		raw := PCM16(b)
		m.WAVSHA256 = SHA(raw)
		assets[m.ActorID] = raw
		e.Markers = append(e.Markers, m)
	}
	return e, assets
}

// Freeze source and expected metadata for an independent inspector. This does
// NOT use any mixer: the real scene audio goes through the pinned owner CLI.
func Emit(dir string) error {
	if err := os.Mkdir(dir, 0700); err != nil {
		return err
	}
	good := false
	defer func() {
		if !good {
			_ = os.RemoveAll(dir)
		}
	}()
	expectation, assets := Synthesize()
	for _, m := range expectation.Markers {
		if err := os.WriteFile(filepath.Join(dir, m.ActorID+".wav"), assets[m.ActorID], 0600); err != nil {
			return err
		}
	}
	frozen, err := json.MarshalIndent(expectation, "", "  ")
	if err != nil {
		return err
	}
	if err = os.WriteFile(filepath.Join(dir, "expected-generated.json"), append(frozen, '\n'), 0600); err != nil {
		return err
	}
	type track struct {
		ID         string `json:"id"`
		Category   string `json:"category"`
		Asset      string `json:"asset"`
		SHA256     string `json:"sha256"`
		StartMS    int64  `json:"start_ms"`
		OffsetMS   int64  `json:"offset_ms"`
		DurationMS int64  `json:"duration_ms"`
		GainDB     int64  `json:"gain_db"`
		FadeInMS   int64  `json:"fade_in_ms"`
		FadeOutMS  int64  `json:"fade_out_ms"`
	}
	type event struct {
		ID        string `json:"id"`
		TrackID   string `json:"track_id"`
		EntityID  string `json:"entity_id"`
		Kind      string `json:"kind"`
		TimeMS    int64  `json:"time_ms"`
		PositionM [3]int `json:"position_m"`
	}
	type scene struct {
		Schema         string  `json:"schema"`
		ID             string  `json:"id"`
		Classification string  `json:"classification"`
		DurationMS     int64   `json:"duration_ms"`
		SampleRateHz   int64   `json:"sample_rate_hz"`
		Channels       int64   `json:"channels"`
		Tracks         []track `json:"tracks"`
		Events         []event `json:"events"`
	}
	sc := scene{Schema: "scene_audio.v1", ID: expectation.SceneID, Classification: Classification, DurationMS: 4000, SampleRateHz: 48000, Channels: 1}
	for i, m := range expectation.Markers {
		categories := []string{"human_voice", "fauna", "alien_voice"}
		sc.Tracks = append(sc.Tracks, track{ID: m.ActorID, Category: categories[i], Asset: m.ActorID + ".wav", SHA256: m.WAVSHA256, StartMS: m.SourceStartSample / 48, DurationMS: m.SourceDurationSamples / 48})
		sc.Events = append(sc.Events, event{ID: "start_" + m.ActorID, TrackID: m.ActorID, EntityID: m.ActorID, Kind: "synthetic_vocalization", TimeMS: m.SourceStartSample / 48})
	}
	if len(sc.Tracks) != 3 {
		return errors.New("not original 3 source fixture")
	}
	serialized, err := json.MarshalIndent(sc, "", "  ")
	if err != nil {
		return err
	}
	if err = os.WriteFile(filepath.Join(dir, "scene.json"), append(serialized, '\n'), 0600); err != nil {
		return err
	}
	good = true
	return nil
}
