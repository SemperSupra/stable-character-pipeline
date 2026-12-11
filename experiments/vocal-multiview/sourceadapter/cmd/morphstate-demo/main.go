// Command morphstate-demo demonstrates explicit source-bound 3D geometry and
// volume evidence using the existing sourceadapter, never a vocal/anatomical model.
package main

import (
	"encoding/json"
	"errors"
	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/morphstate"
	"flag"
	"fmt"
	"os"
)

func main() {
	wavPath := flag.String("wav", "", "actual source WAV provided by existing public mock-fixtures")
	manPath := flag.String("manifest", "", "source envelope from existing public mock-fixtures")
	wantID := flag.String("expected-source-id", "", "independent expected source ID")
	wantVersion := flag.String("expected-version", "", "independent expected source revision")
	wantHash := flag.String("expected-sha256", "", "independent expected actual WAV sha256")
	flag.Parse()
	if *wavPath == "" || *manPath == "" || *wantID == "" || *wantVersion == "" || *wantHash == "" || flag.NArg() != 0 {
		die(errors.New("required -wav -manifest -expected-source-id -expected-version -expected-sha256"))
	}
	wav, err := os.ReadFile(*wavPath)
	if err != nil {
		die(err)
	}
	data, err := os.ReadFile(*manPath)
	if err != nil {
		die(err)
	}
	if len(wav) > 1_000_000 || len(data) > 65_536 {
		die(errors.New("public mock input byte budget exceeded"))
	}
	var e sourceadapter.Envelope
	if err = json.Unmarshal(data, &e); err != nil {
		die(err)
	}
	if e.AudioSamples != 96000 || e.StateSemantics != sourceadapter.End {
		die(errors.New("only original public 2s post-sample mock supported"))
	}
	geometry := func(scale, shift float64) morphstate.Mesh {
		return morphstate.Mesh{ComponentID: "fictional_cavity_a", MaterialStatus: "UNMEASURED", Vertices: []morphstate.Vec3{{shift, 0, 0}, {shift + 0.02*scale, 0, 0}, {shift, 0.02, 0}, {shift, 0, 0.02}}, Triangles: []morphstate.Triangle{{0, 2, 1}, {0, 1, 3}, {0, 3, 2}, {1, 2, 3}}}
	}
	shape := morphstate.Evidence{Schema: morphstate.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: e.SourceID, SourceVersion: e.SourceVersion, AudioSHA256: e.AudioSHA256, SampleRateHz: 48000, TimeOriginSample: 0, StateSemantics: e.StateSemantics, GeometricKind: morphstate.Kind, AcousticBoundaryEvidence: "UNMEASURED", Observations: []morphstate.Observation{{SampleIndex: 0, Mesh: geometry(1, 0)}, {SampleIndex: 1, Mesh: geometry(1, .01)}, {SampleIndex: 2400, Mesh: geometry(1, .02)}, {SampleIndex: 4800, Mesh: geometry(.8, .02)}, {SampleIndex: 9600, Mesh: geometry(1, .08)}}}
	b, err := morphstate.Admit(shape, e, wav, sourceadapter.Expectation{SourceID: *wantID, SourceVersion: *wantVersion, AudioSHA256: *wantHash})
	if err != nil {
		die(err)
	}
	result, err := b.Run([]int64{0, 1, 1200, 2400, 4800, 9600})
	if err != nil {
		die(err)
	}
	if err = json.NewEncoder(os.Stdout).Encode(result); err != nil {
		die(err)
	}
}
func die(err error) { fmt.Fprintln(os.Stderr, "MORPHSTATE_REJECTED:", err); os.Exit(4) }
