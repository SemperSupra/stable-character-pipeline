// Package ensemble joins independently admitted original synthetic vocal source
// clocks onto one global PCM timeline, without mixing audio or inferring anatomy.
// A source's initial state is never fabricated; all frame observations are causal.
package ensemble

import (
	"errors"
	"fmt"
	"math/big"
	"regexp"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
)

const Schema = "vocal_ensemble_timeline.v0"
const NotStarted = "NOT_STARTED"
const Ended = "ENDED"

var idPattern = regexp.MustCompile(`^[a-z][a-z0-9_-]{0,63}$`)

type Rate struct {
	Numerator   int64 `json:"fps_num"`
	Denominator int64 `json:"fps_den"`
}

type Member struct {
	ActorID     string
	StartSample int64
	Envelope    sourceadapter.Envelope
	WAV         []byte
	Expected    sourceadapter.Expectation
}

type BoundSource struct {
	ActorID               string `json:"actor_id"`
	SourceID              string `json:"source_id"`
	SourceVersion         string `json:"source_version"`
	WAVSHA256             string `json:"wav_sha256"`
	SourceStartSample     int64  `json:"source_start_sample"`
	SourceDurationSamples int64  `json:"source_duration_samples"`
	StateSemantics        string `json:"state_semantics"`
	StateCadenceSamples   int64  `json:"state_cadence_samples"`
}

type Observation struct {
	ActorID              string `json:"actor_id"`
	SourceID             string `json:"source_id"`
	Status               string `json:"status"`
	LocalStartSample     *int64 `json:"local_start_sample"`
	StateSampleIndex     *int64 `json:"state_sample_index"`
	StateEffectiveSample *int64 `json:"state_effective_sample"`
	StateAgeSamples      *int64 `json:"state_age_samples"`
	ScientificStatus     string `json:"scientific_status"`
}

type Frame struct {
	FrameIndex   int64         `json:"frame_index"`
	GlobalSample int64         `json:"global_sample"`
	Actors       []Observation `json:"actors"`
}

type Sweep struct {
	Rate   Rate    `json:"rate"`
	Frames []Frame `json:"frames"`
}

type Receipt struct {
	Schema           string        `json:"schema"`
	Classification   string        `json:"classification"`
	SceneID          string        `json:"scene_id"`
	SampleRateHz     int64         `json:"sample_rate_hz"`
	DurationSamples  int64         `json:"duration_samples"`
	ScientificStatus string        `json:"scientific_status"`
	Result           string        `json:"result"`
	Sources          []BoundSource `json:"sources"`
	Sweeps           []Sweep       `json:"sweeps"`
}

type bound struct {
	desc   BoundSource
	source *sourceadapter.Admitted
}

type Scene struct {
	id       string
	duration int64
	members  []bound
}

// NewScene binds sources by independent expected identity + actual WAV bytes.
// No source may run past the scene's end; overdubbing is explicit via startSample.
func NewScene(sceneID string, duration int64, items []Member) (*Scene, error) {
	if !idPattern.MatchString(sceneID) || duration <= 0 || duration > 480000 || len(items) < 1 || len(items) > 4 {
		return nil, errors.New("invalid scene or resource budget")
	}
	result := &Scene{id: sceneID, duration: duration, members: make([]bound, 0, len(items))}
	seenActors := map[string]bool{}
	seenSources := map[string]bool{}
	for _, item := range items {
		if !idPattern.MatchString(item.ActorID) || seenActors[item.ActorID] {
			return nil, errors.New("invalid or duplicate actor")
		}
		if seenSources[item.Envelope.SourceID] {
			return nil, errors.New("duplicate source identity")
		}
		if item.StartSample < 0 || item.StartSample >= duration || item.Envelope.AudioSamples > duration-item.StartSample {
			return nil, errors.New("source outside scene bounds")
		}
		admitted, err := sourceadapter.Admit(item.Envelope, item.WAV, item.Expected)
		if err != nil {
			return nil, fmt.Errorf("source admission %s: %w", item.ActorID, err)
		}
		seenActors[item.ActorID] = true
		seenSources[item.Envelope.SourceID] = true
		result.members = append(result.members, bound{
			desc: BoundSource{ActorID: item.ActorID, SourceID: item.Envelope.SourceID, SourceVersion: item.Envelope.SourceVersion, WAVSHA256: item.Envelope.AudioSHA256, SourceStartSample: item.StartSample, SourceDurationSamples: item.Envelope.AudioSamples, StateSemantics: item.Envelope.StateSemantics, StateCadenceSamples: item.Envelope.StateIntervalSamples}, source: admitted,
		})
	}
	return result, nil
}

// GlobalSampleAtFrame is exact floor(frame*48000*fpsDen/fpsNum).
// Big integers avoid silent overflow; the actual source frame resolver is R10.
func GlobalSampleAtFrame(frameIndex int64, rate Rate) (int64, error) {
	if frameIndex < 0 || rate.Numerator <= 0 || rate.Denominator <= 0 || rate.Numerator > 120000 || rate.Denominator > 1001 {
		return 0, errors.New("invalid rational frame request")
	}
	product := new(big.Int).Mul(big.NewInt(frameIndex), big.NewInt(48000))
	product.Mul(product, big.NewInt(rate.Denominator))
	product.Quo(product, big.NewInt(rate.Numerator))
	if !product.IsInt64() {
		return 0, errors.New("global clock overflow")
	}
	return product.Int64(), nil
}

func (s *Scene) FrameAt(frameIndex int64, fps Rate) (Frame, error) {
	if s == nil {
		return Frame{}, errors.New("unadmitted ensemble")
	}
	sample, err := GlobalSampleAtFrame(frameIndex, fps)
	if err != nil {
		return Frame{}, err
	}
	if sample >= s.duration {
		return Frame{}, errors.New("frame beyond scene duration")
	}
	out := Frame{FrameIndex: frameIndex, GlobalSample: sample, Actors: make([]Observation, 0, len(s.members))}
	for _, m := range s.members {
		item := Observation{ActorID: m.desc.ActorID, SourceID: m.desc.SourceID, ScientificStatus: sourceadapter.Unqualified}
		local := sample - m.desc.SourceStartSample
		switch {
		case local < 0:
			item.Status = NotStarted
		case local >= m.desc.SourceDurationSamples:
			item.Status = Ended
		default:
			item.LocalStartSample = &local
			// Reuse the admitted R10 causal frame resolver by representing each PCM
			// sample as a video frame at 48000/1 fps. Never reimplement causality.
			frame, err := m.source.FrameAt(local, 48000, 1)
			if err != nil {
				return Frame{}, fmt.Errorf("source %s at sample %d: %w", m.desc.SourceID, local, err)
			}
			if frame.FrameStartSample != local {
				return Frame{}, errors.New("source/scene clock disagreement")
			}
			item.Status = frame.Status
			item.StateSampleIndex = frame.StateSampleIndex
			item.StateEffectiveSample = frame.StateEffectiveSample
			item.StateAgeSamples = frame.StateAgeSamples
		}
		out.Actors = append(out.Actors, item)
	}
	return out, nil
}

// Sweep checks all emitted frame samples and rejects any spurious terminal frame.
func (s *Scene) Sweep(fps Rate) (Sweep, error) {
	if s == nil {
		return Sweep{}, errors.New("scene is nil")
	}
	top := new(big.Int).Mul(big.NewInt(s.duration), big.NewInt(fps.Numerator))
	bottom := new(big.Int).Mul(big.NewInt(48000), big.NewInt(fps.Denominator))
	if fps.Numerator <= 0 || fps.Denominator <= 0 || fps.Numerator > 120000 || fps.Denominator > 1001 {
		return Sweep{}, errors.New("bad fps")
	}
	count, mod := new(big.Int).QuoRem(top, bottom, new(big.Int))
	if mod.Sign() != 0 {
		count.Add(count, big.NewInt(1))
	}
	if !count.IsInt64() || count.Int64() < 1 || count.Int64() > 2000 {
		return Sweep{}, errors.New("frame budget exceeded")
	}
	out := Sweep{Rate: fps, Frames: make([]Frame, 0, count.Int64())}
	for i := int64(0); i < count.Int64(); i++ {
		r, err := s.FrameAt(i, fps)
		if err != nil {
			return Sweep{}, err
		}
		out.Frames = append(out.Frames, r)
	}
	if _, err := s.FrameAt(count.Int64(), fps); err == nil {
		return Sweep{}, errors.New("spurious end frame")
	}
	return out, nil
}

var Rates = []Rate{{20, 1}, {30000, 1001}, {60000, 1001}}

func (s *Scene) Run() (Receipt, error) {
	if s == nil {
		return Receipt{}, errors.New("unadmitted scene")
	}
	out := Receipt{Schema: Schema, Classification: sourceadapter.Classification, SceneID: s.id, SampleRateHz: 48000, DurationSamples: s.duration, ScientificStatus: sourceadapter.Unqualified, Result: "PASS_SYNTHETIC_CAUSAL_ENSEMBLE_ONLY", Sources: make([]BoundSource, 0, len(s.members))}
	for _, m := range s.members {
		out.Sources = append(out.Sources, m.desc)
	}
	for _, rate := range Rates {
		r, err := s.Sweep(rate)
		if err != nil {
			return Receipt{}, err
		}
		out.Sweeps = append(out.Sweeps, r)
	}
	return out, nil
}
