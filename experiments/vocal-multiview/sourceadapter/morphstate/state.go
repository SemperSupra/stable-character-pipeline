// Package morphstate strictly binds source-clock-admitted audio to explicit
// sample-indexed fictional 3D triangular geometry. It is not a tissue solver.
package morphstate

import (
	"errors"
	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"fmt"
	"math"
	"sort"
)

const Schema = "vocal_morph_state.v0"
const ReceiptSchema = "vocal_morph_readback.v0"
const StatusUnknownMaterial = "SYNTHETIC_MESH_VOLUME_ONLY_MATERIAL_UNMEASURED"
const HoldNoMesh = "HOLD_NO_EXACT_SOURCE_GEOMETRY"
const StatusChange = "VOLUME_CHANGE_OBSERVED_MATERIAL_UNKNOWN"
const StatusStable = "VOLUME_STABLE_NUMERICAL_ONLY"
const Kind = "INVENTED_CLOSED_TETRAHEDRON_NOT_ANATOMY"

type Vec3 [3]float64
type Triangle [3]int

// Mesh is explicit evidence, not a reconstruction from an audio waveform.
// A closed oriented surface volume is a mathematical invariant only.
type Mesh struct {
	ComponentID    string     `json:"component_id"`
	Vertices       []Vec3     `json:"vertices_m"`
	Triangles      []Triangle `json:"triangles"`
	MaterialStatus string     `json:"material_status"`
}
type Observation struct {
	SampleIndex int64 `json:"sample_index"`
	Mesh        Mesh  `json:"mesh"`
}
type Evidence struct {
	Schema                   string        `json:"schema"`
	Classification           string        `json:"classification"`
	ScienceStatus            string        `json:"science_status"`
	SourceID                 string        `json:"source_id"`
	SourceVersion            string        `json:"source_version"`
	AudioSHA256              string        `json:"audio_sha256"`
	SampleRateHz             int64         `json:"sample_rate_hz"`
	TimeOriginSample         int64         `json:"time_origin_sample"`
	StateSemantics           string        `json:"state_semantics"`
	GeometricKind            string        `json:"geometric_kind"`
	AcousticBoundaryEvidence string        `json:"acoustic_boundary_evidence"`
	Observations             []Observation `json:"observations"`
}
type Frame struct {
	SampleIndex                int64    `json:"sample_index"`
	Status                     string   `json:"status"`
	SourceStateSample          *int64   `json:"causal_source_state_sample"`
	SourceStateEffectiveSample *int64   `json:"causal_state_effective_sample"`
	SourceStateAgeSamples      *int64   `json:"source_state_age_samples"`
	ComponentID                string   `json:"component_id,omitempty"`
	SignedVolumeM3             *float64 `json:"signed_volume_m3"`
	RelativeVolumeDeviationPct *float64 `json:"relative_volume_deviation_pct"`
	GeometryStatus             string   `json:"geometry_status"`
}
type Receipt struct {
	Schema           string  `json:"schema"`
	SourceID         string  `json:"source_id"`
	SourceSHA256     string  `json:"source_sha256"`
	SampleRateHz     int64   `json:"sample_rate_hz"`
	GeometricKind    string  `json:"geometric_kind"`
	ScientificStatus string  `json:"scientific_status"`
	Frames           []Frame `json:"frames"`
}
type Bound struct {
	source       *sourceadapter.Admitted
	evidence     Evidence
	volumes      map[int64]float64
	firstVolume  float64
	observations map[int64]Observation
}

func finite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v, 0) }

// SignedVolume independently calculates the oriented tetrahedron sum and edge
// manifold/winding. It does NOT detect all self intersections or tissue physics.
func SignedVolume(m Mesh) (float64, error) {
	if m.ComponentID != "fictional_cavity_a" || m.MaterialStatus != "UNMEASURED" {
		return 0, errors.New("unsupported synthetic mesh identity or material")
	}
	if len(m.Vertices) < 4 || len(m.Vertices) > 2048 || len(m.Triangles) < 4 || len(m.Triangles) > 4096 {
		return 0, errors.New("mesh budget or topology incomplete")
	}
	for _, v := range m.Vertices {
		for _, x := range v {
			if !finite(x) || math.Abs(x) > 10 {
				return 0, errors.New("nonfinite/excessive metric coordinate")
			}
		}
	}
	edges := make(map[[2]int]int)
	var sum float64
	for _, tri := range m.Triangles {
		a, b, c := tri[0], tri[1], tri[2]
		if a < 0 || b < 0 || c < 0 || a >= len(m.Vertices) || b >= len(m.Vertices) || c >= len(m.Vertices) || a == b || b == c || a == c {
			return 0, errors.New("bad triangle index")
		}
		for _, e := range [][2]int{{a, b}, {b, c}, {c, a}} {
			key := [2]int{e[0], e[1]}
			dir := 1
			if key[0] > key[1] {
				key[0], key[1] = key[1], key[0]
				dir = -1
			}
			edges[key] += dir * 1 // directed balance; pair-count checked independently below
		}
		p, q, r := m.Vertices[a], m.Vertices[b], m.Vertices[c]
		cx := q[1]*r[2] - q[2]*r[1]
		cy := q[2]*r[0] - q[0]*r[2]
		cz := q[0]*r[1] - q[1]*r[0]
		sum += (p[0]*cx + p[1]*cy + p[2]*cz) / 6
	}
	counts := make(map[[2]int]int)
	for _, tri := range m.Triangles {
		for _, e := range [][2]int{{tri[0], tri[1]}, {tri[1], tri[2]}, {tri[2], tri[0]}} {
			if e[0] > e[1] {
				e[0], e[1] = e[1], e[0]
			}
			counts[e]++
		}
	}
	for k, n := range counts {
		if n != 2 || edges[k] != 0 {
			return 0, errors.New("nonmanifold or inconsistent surface winding")
		}
	}
	if !finite(sum) || sum <= 1e-12 {
		return 0, fmt.Errorf("zero/inverted/implausible signed volume %.8g", sum)
	}
	return sum, nil
}

// Admit verifies original WAV content/source expectations with the existing R10
// gate, then validates every separately supplied world-geometry observation.
func Admit(e Evidence, env sourceadapter.Envelope, wav []byte, expected sourceadapter.Expectation) (*Bound, error) {
	if e.Schema != Schema || e.Classification != sourceadapter.Classification || e.ScienceStatus != sourceadapter.Unqualified || e.GeometricKind != Kind || e.AcousticBoundaryEvidence != "UNMEASURED" {
		return nil, errors.New("false anatomical/acoustic status or classification")
	}
	if e.SourceID != env.SourceID || e.SourceID != expected.SourceID || e.SourceVersion != env.SourceVersion || e.SourceVersion != expected.SourceVersion || e.AudioSHA256 != env.AudioSHA256 || e.AudioSHA256 != expected.AudioSHA256 || e.SampleRateHz != 48000 || e.TimeOriginSample != 0 || e.StateSemantics != env.StateSemantics {
		return nil, errors.New("external source identity/clock contradiction")
	}
	session, err := sourceadapter.Admit(env, wav, expected)
	if err != nil {
		return nil, fmt.Errorf("source PCM admission: %w", err)
	}
	if len(e.Observations) < 2 || len(e.Observations) > 512 {
		return nil, errors.New("observation budget")
	}
	b := &Bound{source: session, evidence: e, volumes: map[int64]float64{}, observations: map[int64]Observation{}}
	prev := int64(-1)
	for _, ob := range e.Observations {
		if ob.SampleIndex <= prev || ob.SampleIndex < 0 || ob.SampleIndex >= env.AudioSamples {
			return nil, errors.New("stale/duplicate/out-of-range geometric state")
		}
		volume, err := SignedVolume(ob.Mesh)
		if err != nil {
			return nil, err
		}
		// Copy supplied arrays; admission cannot be modified by a later producer.
		m := ob.Mesh
		m.Vertices = append([]Vec3(nil), m.Vertices...)
		m.Triangles = append([]Triangle(nil), m.Triangles...)
		b.observations[ob.SampleIndex] = Observation{SampleIndex: ob.SampleIndex, Mesh: m}
		b.volumes[ob.SampleIndex] = volume
		if prev == -1 {
			b.firstVolume = volume
		}
		prev = ob.SampleIndex
	}
	return b, nil
}
func (b *Bound) FrameAtSample(sample int64) (Frame, error) {
	if b == nil || b.source == nil {
		return Frame{}, errors.New("source or geometry not admitted")
	}
	rec, err := b.source.FrameAt(sample, 48000, 1)
	if err != nil {
		return Frame{}, err
	}
	out := Frame{SampleIndex: sample, Status: rec.Status, SourceStateSample: rec.StateSampleIndex, SourceStateEffectiveSample: rec.StateEffectiveSample, SourceStateAgeSamples: rec.StateAgeSamples, GeometryStatus: StatusUnknownMaterial}
	if rec.Status == sourceadapter.HoldNoInitial {
		return out, nil
	}
	ob, ok := b.observations[sample]
	if !ok {
		out.Status = HoldNoMesh
		return out, nil
	}
	v := b.volumes[sample]
	dev := 100 * (v/b.firstVolume - 1)
	out.SignedVolumeM3 = &v
	out.RelativeVolumeDeviationPct = &dev
	out.ComponentID = ob.Mesh.ComponentID
	if math.Abs(dev) > 2 {
		out.GeometryStatus = StatusChange
	} else {
		out.GeometryStatus = StatusStable
	}
	return out, nil
}
func (b *Bound) Run(indices []int64) (Receipt, error) {
	if b == nil {
		return Receipt{}, errors.New("unadmitted source")
	}
	if len(indices) == 0 || len(indices) > 256 {
		return Receipt{}, errors.New("query budget")
	}
	ordered := append([]int64(nil), indices...)
	sort.Slice(ordered, func(i, j int) bool { return ordered[i] < ordered[j] })
	for i, v := range ordered {
		if i > 0 && ordered[i-1] == v {
			return Receipt{}, errors.New("duplicate requested sample")
		}
	}
	result := Receipt{Schema: ReceiptSchema, SourceID: b.evidence.SourceID, SourceSHA256: b.evidence.AudioSHA256, SampleRateHz: 48000, GeometricKind: Kind, ScientificStatus: StatusUnknownMaterial}
	for _, t := range ordered {
		f, err := b.FrameAtSample(t)
		if err != nil {
			return Receipt{}, err
		}
		result.Frames = append(result.Frames, f)
	}
	return result, nil
}
