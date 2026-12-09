// Command ensemble-demo emits evidence for 3 original PUBLIC SYNTHETIC sources
// starting at different exact PCM samples with mixed start/end causal semantics.
// This neither mixes audio nor represents real anatomy or any private person.
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/ensemble"
)

func makeFixture(actor string, samples int64, sem string, hz float64, start int64) (ensemble.Member, error) {
	if samples <= 0 || samples > 480000 {
		return ensemble.Member{}, errors.New("bad fixture budget")
	}
	b := make([]byte, 44+samples*2)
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
	binary.LittleEndian.PutUint32(b[40:44], uint32(samples*2))
	for i := int64(0); i < samples; i++ {
		v := int16(math.Round(6000 * math.Sin(2*math.Pi*hz*float64(i)/48000)))
		binary.LittleEndian.PutUint16(b[44+2*i:46+2*i], uint16(v))
	}
	h := sha256.Sum256(b)
	sha := hex.EncodeToString(h[:])
	indices := []int64{}
	for i := int64(0); i < samples; i += 240 {
		indices = append(indices, i)
	}
	if sem == sourceadapter.Start {
		indices = append(indices, samples)
	}
	e := sourceadapter.Envelope{Schema: sourceadapter.Schema, Classification: sourceadapter.Classification, ScienceStatus: sourceadapter.Unqualified, SourceID: actor, SourceVersion: "mock_v1", AudioSHA256: sha, SampleRateHz: 48000, AudioSamples: samples, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: sem, StateIndices: indices}
	return ensemble.Member{ActorID: actor, StartSample: start, Envelope: e, WAV: b, Expected: sourceadapter.Expectation{SourceID: actor, SourceVersion: "mock_v1", AudioSHA256: sha}}, nil
}

func run() error {
	dest := flag.String("out", "", "new directory for disposable original synthetic WAVs")
	flag.Parse()
	if *dest == "" || flag.NArg() != 0 {
		return errors.New("usage: ensemble-demo -out <new-directory>")
	}
	specs := []struct {
		id     string
		frames int64
		sem    string
		hz     float64
		start  int64
	}{
		{"alpha", 96000, sourceadapter.End, 160, 0},
		{"beta", 144000, sourceadapter.Start, 215, 4800},
		{"gamma", 48000, sourceadapter.End, 310, 24000},
	}
	items := make([]ensemble.Member, 0, len(specs))
	for _, spec := range specs {
		item, err := makeFixture(spec.id, spec.frames, spec.sem, spec.hz, spec.start)
		if err != nil {
			return err
		}
		items = append(items, item)
	}
	scene, err := ensemble.NewScene("original_synthetic_overlap", 192000, items)
	if err != nil {
		return err
	}
	receipt, err := scene.Run()
	if err != nil {
		return err
	}
	if err = os.Mkdir(*dest, 0700); err != nil {
		return err
	}
	for _, item := range items {
		// New private-to-runner paths only; no artifacts uploaded by CI.
		path := filepath.Join(*dest, item.ActorID+".wav")
		if err = os.WriteFile(path, item.WAV, 0600); err != nil {
			return err
		}
	}
	return json.NewEncoder(os.Stdout).Encode(receipt)
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "ENSEMBLE_DOE_REJECTED:", err)
		os.Exit(4)
	}
}
