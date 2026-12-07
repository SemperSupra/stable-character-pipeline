// Package sourceadapter supplies a source-neutral, causal visual-frame admission
// contract. It does NOT generate, measure, or reconstruct biological anatomy.
package sourceadapter

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"math"
	"regexp"
)

const Schema = "vocal_source_clock_adapter.v0"
const Classification = "PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL"
const Unqualified = "SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE"
const Start = "sample_start" // State is observed before processing sample index.
const End = "sample_end"     // State is observed after processing sample index.
const HoldNoInitial = "HOLD_NO_PRIOR_SOURCE_STATE"
const Ready = "READY_CAUSAL_SOURCE_STATE"

var idPattern = regexp.MustCompile(`^[a-z][a-z0-9_-]{0,63}$`)
var hashPattern = regexp.MustCompile(`^[0-9a-f]{64}$`)

// Envelope is typed public synthetic evidence; it deliberately contains NO
// private voice identity, neural speaker reference, or anatomical fields.
// A real protected-source runner may later produce an equivalent *private*
// envelope, but it MUST NOT send it to a public runner.
type Envelope struct {
	Schema               string  `json:"schema"`
	Classification       string  `json:"classification"`
	ScienceStatus        string  `json:"science_status"`
	SourceID             string  `json:"source_id"`
	SourceVersion        string  `json:"source_version"`
	AudioSHA256          string  `json:"audio_sha256"`
	SampleRateHz         int64   `json:"sample_rate_hz"`
	AudioSamples         int64   `json:"audio_samples"`
	TimeOriginSample     int64   `json:"time_origin_sample"`
	StateIntervalSamples int64   `json:"state_interval_samples"`
	StateSemantics       string  `json:"state_semantics"`
	StateIndices         []int64 `json:"state_indices"`
}

// Expectation is the external, independent authority for the source identity.
// A self-asserted manifest source ID is not a trusted identity proof.
type Expectation struct {
	SourceID      string
	SourceVersion string
	AudioSHA256   string
}

// Admitted is an immutable receipt-bound session. Callers cannot request a
// frame before they have independently validated the source bytes and identity.
type Admitted struct{ envelope Envelope }

func Admit(e Envelope, b []byte, expected Expectation) (*Admitted, error) {
	if err := Validate(e, b, expected); err != nil {
		return nil, err
	}
	e.StateIndices = append([]int64(nil), e.StateIndices...)
	return &Admitted{envelope: e}, nil
}

type FrameReceipt struct {
	Schema               string `json:"schema"`
	SourceID             string `json:"source_id"`
	Status               string `json:"status"`
	FrameIndex           int64  `json:"frame_index"`
	FrameStartSample     int64  `json:"frame_start_sample"`
	StateSampleIndex     *int64 `json:"state_sample_index"`
	StateEffectiveSample *int64 `json:"state_effective_sample"`
	StateAgeSamples      *int64 `json:"state_age_samples"`
	ClockUnit            string `json:"clock_unit"`
	ScientificStatus     string `json:"scientific_status"`
}

func ValidateWAV(data []byte, sampleRate, frames int64) (string, error) {
	if len(data) < 44 || len(data) > 4_000_044 || string(data[0:4]) != "RIFF" || string(data[8:12]) != "WAVE" || string(data[12:16]) != "fmt " || string(data[36:40]) != "data" {
		return "", errors.New("unsupported bounded standard PCM RIFF")
	}
	if binary.LittleEndian.Uint32(data[4:8]) != uint32(len(data)-8) || binary.LittleEndian.Uint32(data[16:20]) != 16 || binary.LittleEndian.Uint16(data[20:22]) != 1 || binary.LittleEndian.Uint16(data[22:24]) != 1 || binary.LittleEndian.Uint16(data[32:34]) != 2 || binary.LittleEndian.Uint16(data[34:36]) != 16 {
		return "", errors.New("inconsistent WAV header")
	}
	if int64(binary.LittleEndian.Uint32(data[24:28])) != sampleRate || int64(binary.LittleEndian.Uint32(data[28:32])) != sampleRate*2 || int64(binary.LittleEndian.Uint32(data[40:44])) != frames*2 || int64(len(data)) != 44+frames*2 {
		return "", errors.New("WAV clock/frame mismatch or trailing bytes")
	}
	h := sha256.Sum256(data)
	return hex.EncodeToString(h[:]), nil
}

// Validate checks source identity, actual byte content, state cadence, and time
// origin; it never infers physiology from source names or waveform similarity.
func Validate(e Envelope, b []byte, expected Expectation) error {
	if e.Schema != Schema || e.Classification != Classification || e.ScienceStatus != Unqualified {
		return errors.New("unknown schema/custody or false scientific status")
	}
	if !idPattern.MatchString(e.SourceID) || !idPattern.MatchString(e.SourceVersion) || e.SourceID != expected.SourceID || e.SourceVersion != expected.SourceVersion {
		return errors.New("source identity/version mismatch")
	}
	if !hashPattern.MatchString(e.AudioSHA256) || e.AudioSHA256 != expected.AudioSHA256 {
		return errors.New("source hash not independently admitted")
	}
	if e.SampleRateHz != 48000 || e.AudioSamples < 240 || e.AudioSamples > 480000 || e.TimeOriginSample != 0 || e.StateIntervalSamples != 240 {
		return errors.New("source timebase/rate/duration/cadence mismatch")
	}
	if e.StateSemantics != Start && e.StateSemantics != End {
		return errors.New("unsupported state temporal semantics")
	}
	got, err := ValidateWAV(b, e.SampleRateHz, e.AudioSamples)
	if err != nil {
		return err
	}
	if got != e.AudioSHA256 {
		return errors.New("actual WAV SHA mismatch")
	}
	if len(e.StateIndices) == 0 || len(e.StateIndices) > 2001 {
		return errors.New("invalid state-count budget")
	}
	expectedCount := (e.AudioSamples-1)/e.StateIntervalSamples + 1
	// Exact terminal state at t=duration is optional ONLY for sample-start
	// sources; it may be visualized as an endpoint, never used as a frame inside audio.
	if e.StateSemantics == Start && e.AudioSamples%e.StateIntervalSamples == 0 && int64(len(e.StateIndices)) == expectedCount+1 && e.StateIndices[len(e.StateIndices)-1] == e.AudioSamples {
		expectedCount++
	}
	if int64(len(e.StateIndices)) != expectedCount {
		return errors.New("missing or excess source checkpoints")
	}
	for i, at := range e.StateIndices {
		if at != int64(i)*e.StateIntervalSamples || at < 0 || at > e.AudioSamples || (at == e.AudioSamples && e.StateSemantics != Start) {
			return fmt.Errorf("invalid source checkpoint %d", i)
		}
	}
	return nil
}

// FrameAt returns the last physically available state at or before the display
// frame start, with no interpolation or clairvoyant future-state borrowing.
// The return HOLD is a meaningful admission failure, never an implied READY.
func (a *Admitted) FrameAt(frameIndex, fpsNum, fpsDen int64) (FrameReceipt, error) {
	if a == nil {
		return FrameReceipt{}, errors.New("source admission missing")
	}
	e := a.envelope
	r := FrameReceipt{Schema: "vocal_source_frame_receipt.v0", SourceID: e.SourceID, FrameIndex: frameIndex, ClockUnit: "source_pcm_sample", ScientificStatus: Unqualified}
	if frameIndex < 0 || fpsNum <= 0 || fpsDen <= 0 || fpsNum > 120000 || fpsDen > 1001 || e.SampleRateHz != 48000 || e.AudioSamples < 1 || e.StateIntervalSamples != 240 || (e.StateSemantics != Start && e.StateSemantics != End) {
		return r, errors.New("invalid frame request/source clock")
	}
	if frameIndex > math.MaxInt64/(e.SampleRateHz*fpsDen) {
		return r, errors.New("frame multiplication overflow")
	}
	sample := (frameIndex * e.SampleRateHz * fpsDen) / fpsNum
	if sample >= e.AudioSamples {
		return r, errors.New("frame beyond source duration")
	}
	r.FrameStartSample = sample
	// State at index i for End describes the instant just after PCM sample i,
	// whose exact *time* numerator is i+1, denominator SampleRateHz.
	adjusted := sample
	if e.StateSemantics == End {
		adjusted = sample - 1
	}
	if adjusted < 0 {
		r.Status = HoldNoInitial
		return r, nil
	}
	stateIndex := (adjusted / e.StateIntervalSamples) * e.StateIntervalSamples
	if stateIndex >= e.AudioSamples || len(e.StateIndices) == 0 {
		return r, errors.New("missing source checkpoint")
	}
	pos := stateIndex / e.StateIntervalSamples
	if pos < 0 || pos >= int64(len(e.StateIndices)) || e.StateIndices[pos] != stateIndex {
		return r, errors.New("source checkpoint mismatch")
	}
	effective := stateIndex
	if e.StateSemantics == End {
		effective++
	}
	age := sample - effective
	if age < 0 || age >= e.StateIntervalSamples {
		return r, errors.New("future/stale source checkpoint")
	}
	r.StateSampleIndex = &stateIndex
	r.StateEffectiveSample = &effective
	r.StateAgeSamples = &age
	r.Status = Ready
	return r, nil
}
