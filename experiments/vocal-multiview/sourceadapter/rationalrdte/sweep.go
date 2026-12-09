// Package rationalrdte qualifies video rational-fps clocks against the pinned
// source-neutral vocal clock adapter using original public synthetic fixtures.
// This is an exact temporal experiment, not a vocal/biological solver.
package rationalrdte

import (
	"errors"
	"fmt"
	"math/big"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
)

const Schema = "vocal_rational_clock_sweep.v0"
const Classification = "PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL"

type Rate struct {
	Numerator   int64 `json:"fps_num"`
	Denominator int64 `json:"fps_den"`
}

type Cell struct {
	Rate   Rate                         `json:"rate"`
	Frames []sourceadapter.FrameReceipt `json:"frames"`
}

type Output struct {
	Schema          string `json:"schema"`
	Classification  string `json:"classification"`
	SourceID        string `json:"source_id"`
	SourceVersion   string `json:"source_version"`
	SourceSHA256    string `json:"source_sha256"`
	SourceSemantics string `json:"source_semantics"`
	SampleRateHz    int64  `json:"sample_rate_hz"`
	DurationSamples int64  `json:"duration_samples"`
	CadenceSamples  int64  `json:"cadence_samples"`
	ScienceStatus   string `json:"scientific_status"`
	Result          string `json:"result"`
	Sweeps          []Cell `json:"sweeps"`
}

// Fixed prespecified DoE includes both exact and fractional NTSC-like rates.
// Numerators are in frames per Denominator seconds.
var Rates = []Rate{{20, 1}, {24, 1}, {30, 1}, {60, 1}, {120, 1}, {25, 1}, {24000, 1001}, {30000, 1001}, {60000, 1001}, {120000, 1001}}

func gcd(a, b int64) int64 {
	for b != 0 {
		a, b = b, a%b
	}
	return a
}

// FramesInDuration is an exact rational count, not float64 seconds.
func FramesInDuration(samples, rate int64, fps Rate) (int64, error) {
	if samples <= 0 || rate <= 0 || fps.Numerator <= 0 || fps.Denominator <= 0 || fps.Numerator > 120000 || fps.Denominator > 1001 {
		return 0, errors.New("invalid rational clock")
	}
	// big.Int makes this oracle independent of frameAt's int64 multiplication path.
	top := new(big.Int).Mul(big.NewInt(samples), big.NewInt(fps.Numerator))
	bottom := new(big.Int).Mul(big.NewInt(rate), big.NewInt(fps.Denominator))
	out, mod := new(big.Int).QuoRem(top, bottom, new(big.Int))
	if mod.Sign() != 0 {
		out.Add(out, big.NewInt(1))
	}
	if !out.IsInt64() || out.Sign() <= 0 || out.Int64() > 10000 {
		return 0, errors.New("frame budget exceeded")
	}
	return out.Int64(), nil
}

func Run(e sourceadapter.Envelope, wav []byte, expected sourceadapter.Expectation) (Output, error) {
	admitted, err := sourceadapter.Admit(e, wav, expected)
	if err != nil {
		return Output{}, fmt.Errorf("source admission: %w", err)
	}
	result := Output{Schema: Schema, Classification: Classification, SourceID: e.SourceID, SourceVersion: e.SourceVersion, SourceSHA256: e.AudioSHA256, SourceSemantics: e.StateSemantics, SampleRateHz: e.SampleRateHz, DurationSamples: e.AudioSamples, CadenceSamples: e.StateIntervalSamples, ScienceStatus: sourceadapter.Unqualified, Result: "PASS_SYNTHETIC_RATIONAL_CLOCK_ONLY"}
	for _, fps := range Rates {
		if gcd(fps.Numerator, fps.Denominator) != 1 {
			return Output{}, errors.New("not a reduced rational fps")
		}
		count, err := FramesInDuration(e.AudioSamples, e.SampleRateHz, fps)
		if err != nil {
			return Output{}, err
		}
		cell := Cell{Rate: fps, Frames: make([]sourceadapter.FrameReceipt, 0, count)}
		var prev int64 = -1
		for frame := int64(0); frame < count; frame++ {
			rec, err := admitted.FrameAt(frame, fps.Numerator, fps.Denominator)
			if err != nil {
				return Output{}, fmt.Errorf("rate %d/%d frame %d: %w", fps.Numerator, fps.Denominator, frame, err)
			}
			if rec.FrameStartSample < prev || rec.FrameStartSample >= e.AudioSamples {
				return Output{}, errors.New("non-monotone/out-of-range sample")
			}
			if rec.Status != sourceadapter.Ready && rec.Status != sourceadapter.HoldNoInitial {
				return Output{}, errors.New("unsupported frame status")
			}
			if rec.Status == sourceadapter.Ready {
				if rec.StateEffectiveSample == nil || rec.StateAgeSamples == nil || *rec.StateEffectiveSample > rec.FrameStartSample || *rec.StateAgeSamples < 0 || *rec.StateAgeSamples >= e.StateIntervalSamples {
					return Output{}, errors.New("future/stale state")
				}
			}
			prev = rec.FrameStartSample
			cell.Frames = append(cell.Frames, rec)
		}
		// The next rational frame must be outside the source; no extra last video frame.
		if _, err := admitted.FrameAt(count, fps.Numerator, fps.Denominator); err == nil {
			return Output{}, errors.New("duration boundary erroneously admitted")
		}
		result.Sweeps = append(result.Sweeps, cell)
	}
	return result, nil
}
