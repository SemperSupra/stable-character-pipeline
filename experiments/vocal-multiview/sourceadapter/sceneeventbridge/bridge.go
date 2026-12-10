// Package sceneeventbridge composes the already-qualified synthetic ensemble
// with the existing scene_audio.v1/v2 Go owner. It does NOT mix sound or
// synthesize/validate anatomy. v2 metadata is a DRAFT candidate, not adoption.
package sceneeventbridge

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/ensemble"
)

const Public = sourceadapter.Classification
const V1 = "scene_audio.v1"
const V2 = "scene_audio.v2"
const ReceiptSchema = "vocal_sceneevent_bridge.v0"
const HoldNoPhysics = "SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE"

var id = regexp.MustCompile(`^[a-z][a-z0-9_-]{0,63}$`)
var categories = map[string]bool{"human_voice": true, "fauna": true, "alien_voice": true, "robot_voice": true, "mechanical": true, "effects": true}
var kind = regexp.MustCompile(`^[a-z][a-z0-9_]{0,63}$`)

type Proof struct {
	ActorID       string `json:"actor_id"`
	SourceID      string `json:"source_id"`
	SourceVersion string `json:"source_version"`
	WAVSHA256     string `json:"wav_sha256"`
	Category      string `json:"category"`
}
type Cue struct {
	ActorID    string `json:"actor_id"`
	TimeSample int64  `json:"time_sample"`
	Kind       string `json:"kind"`
}

// Deliberately mirror the existing Go scene Manifest field sequence and types.
// This lets a separate native donor Plan independently cross-check the exact
// JSON SHA256, rather than trusting our self-reported receipt.
type Track struct {
	ID         string  `json:"id"`
	Category   string  `json:"category"`
	Asset      string  `json:"asset"`
	SHA256     string  `json:"sha256"`
	StartMS    int     `json:"start_ms"`
	OffsetMS   int     `json:"offset_ms"`
	DurationMS int     `json:"duration_ms"`
	GainDB     float64 `json:"gain_db"`
	FadeInMS   int     `json:"fade_in_ms"`
	FadeOutMS  int     `json:"fade_out_ms"`
}
type Event struct {
	ID         string     `json:"id"`
	TrackID    string     `json:"track_id"`
	EntityID   string     `json:"entity_id"`
	Kind       string     `json:"kind"`
	TimeMS     int        `json:"time_ms"`
	TimeSample *int64     `json:"time_sample,omitempty"`
	PositionM  [3]float64 `json:"position_m"`
}
type Manifest struct {
	Schema         string  `json:"schema"`
	ID             string  `json:"id"`
	Classification string  `json:"classification"`
	DurationMS     int     `json:"duration_ms"`
	SampleRateHz   int     `json:"sample_rate_hz"`
	Channels       int     `json:"channels"`
	Tracks         []Track `json:"tracks"`
	Events         []Event `json:"events"`
}
type Receipt struct {
	Schema         string `json:"schema"`
	Classification string `json:"classification"`
	SceneID        string `json:"scene_id"`
	SceneVersion   string `json:"scene_version"`
	ManifestSHA256 string `json:"manifest_sha256"`
	SourceCount    int    `json:"source_count"`
	EventCount     int    `json:"event_count"`
	SourcePCMRate  int    `json:"source_pcm_rate"`
	ClockStatus    string `json:"clock_status"`
	ScienceStatus  string `json:"scientific_status"`
}

// Build checks externally frozen IDs, source versions, PCM digests and exact
// v1-ms track representability. It NEVER reads an untrusted audio receipt as its
// own source authority and never converts an unrepresentable sample start.
func Build(input ensemble.Receipt, assets map[string][]byte, proofs []Proof, version string, cues []Cue) (Manifest, Receipt, error) {
	var empty Manifest
	var no Receipt
	if version != V1 && version != V2 {
		return empty, no, errors.New("unsupported scene contract")
	}
	if input.Schema != ensemble.Schema || input.Classification != Public || input.Result != "PASS_SYNTHETIC_CAUSAL_ENSEMBLE_ONLY" || input.ScientificStatus != HoldNoPhysics || input.SampleRateHz != 48000 || !id.MatchString(input.SceneID) {
		return empty, no, errors.New("unadmitted source ensemble")
	}
	if input.DurationSamples <= 0 || input.DurationSamples > 480000 || input.DurationSamples%48 != 0 {
		return empty, no, errors.New("scene length is not an exact millisecond track duration")
	}
	if len(input.Sources) < 1 || len(input.Sources) > 4 || len(input.Sources) != len(proofs) || len(input.Sources) != len(assets) {
		return empty, no, errors.New("source/proof/asset cardinality mismatch")
	}
	provided := make(map[string]Proof, len(proofs))
	for _, p := range proofs {
		if !id.MatchString(p.ActorID) || !id.MatchString(p.SourceID) || !id.MatchString(p.SourceVersion) || !categories[p.Category] {
			return empty, no, errors.New("invalid independent proof classification")
		}
		if _, exists := provided[p.ActorID]; exists {
			return empty, no, errors.New("duplicate independent actor proof")
		}
		provided[p.ActorID] = p
	}
	m := Manifest{Schema: version, ID: input.SceneID, Classification: Public, DurationMS: int(input.DurationSamples / 48), SampleRateHz: 48000, Channels: 1, Tracks: make([]Track, 0, len(input.Sources)), Events: make([]Event, 0, len(input.Sources)+len(cues))}
	sources := make(map[string]ensemble.BoundSource, len(input.Sources))
	seenSource := make(map[string]bool, len(input.Sources))
	for _, s := range input.Sources {
		p, ok := provided[s.ActorID]
		if !ok || !id.MatchString(s.ActorID) || !id.MatchString(s.SourceID) || !id.MatchString(s.SourceVersion) || s.ActorID != p.ActorID || s.SourceID != p.SourceID || s.SourceVersion != p.SourceVersion || seenSource[s.SourceID] {
			return empty, no, errors.New("source/actor/independent identity mismatch")
		}
		if s.SourceStartSample < 0 || s.SourceDurationSamples <= 0 || s.SourceDurationSamples > input.DurationSamples-s.SourceStartSample || s.SourceStartSample%48 != 0 || s.SourceDurationSamples%48 != 0 {
			return empty, no, errors.New("v1/v2 track start/duration cannot represent exact PCM sample")
		}
		if s.StateSemantics != sourceadapter.Start && s.StateSemantics != sourceadapter.End || s.StateCadenceSamples != 240 {
			return empty, no, errors.New("unsupported source state temporal contract")
		}
		wav, exists := assets[s.ActorID]
		if !exists {
			return empty, no, errors.New("missing WAV source")
		}
		digest, err := sourceadapter.ValidateWAV(wav, 48000, s.SourceDurationSamples)
		if err != nil {
			return empty, no, fmt.Errorf("invalid source WAV %s: %w", s.ActorID, err)
		}
		if digest != s.WAVSHA256 || digest != p.WAVSHA256 {
			return empty, no, errors.New("WAV digest differs from independent source proof")
		}
		seenSource[s.SourceID] = true
		sources[s.ActorID] = s
		m.Tracks = append(m.Tracks, Track{ID: s.ActorID, Category: p.Category, Asset: s.ActorID + ".wav", SHA256: digest, StartMS: int(s.SourceStartSample / 48), DurationMS: int(s.SourceDurationSamples / 48)})
		event := Event{ID: "start_" + s.ActorID, TrackID: s.ActorID, EntityID: s.ActorID, Kind: "synthetic_vocalization", TimeMS: int(s.SourceStartSample / 48)}
		if version == V2 {
			value := s.SourceStartSample
			event.TimeSample = &value
		}
		m.Events = append(m.Events, event)
	}
	if len(cues) > 32 {
		return empty, no, errors.New("cue budget exceeded")
	}
	for i, c := range cues {
		s, ok := sources[c.ActorID]
		if !ok || !kind.MatchString(c.Kind) || c.TimeSample < s.SourceStartSample || c.TimeSample >= s.SourceStartSample+s.SourceDurationSamples || c.TimeSample >= input.DurationSamples {
			return empty, no, errors.New("unbound/outside cue timestamp")
		}
		if version == V1 && c.TimeSample%48 != 0 {
			return empty, no, errors.New("v1 cannot silently round fractional-ms cue; requires explicit v2 candidate")
		}
		e := Event{ID: fmt.Sprintf("cue_%s_%d", c.ActorID, i), TrackID: c.ActorID, EntityID: c.ActorID, Kind: c.Kind, TimeMS: int(c.TimeSample / 48)}
		if version == V2 {
			value := c.TimeSample
			e.TimeSample = &value
		}
		m.Events = append(m.Events, e)
	}
	raw, err := json.Marshal(m)
	if err != nil {
		return empty, no, err
	}
	sum := sha256.Sum256(raw)
	receipt := Receipt{Schema: ReceiptSchema, Classification: Public, SceneID: m.ID, SceneVersion: version, ManifestSHA256: hex.EncodeToString(sum[:]), SourceCount: len(m.Tracks), EventCount: len(m.Events), SourcePCMRate: 48000, ClockStatus: "EXACT_INTEGER_PCM_AND_MS_TRACKS", ScienceStatus: HoldNoPhysics}
	return m, receipt, nil
}
