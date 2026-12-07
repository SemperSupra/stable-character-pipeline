// A public-original, disposable fixture producer. Never reads real voices.
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	adapter "example.invalid/vocal-sourceadapter-research"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func main() {
	out := flag.String("out", "", "new disposable directory, must not exist")
	flag.Parse()
	if *out == "" {
		panic("-out must name a new directory")
	}
	must(os.Mkdir(*out, 0700))
	for _, item := range []struct {
		name, semantics string
		frames          int64
	}{{"post", adapter.End, 96000}, {"start", adapter.Start, 144000}} {
		b := make([]byte, 44+2*item.frames)
		copy(b[0:4], "RIFF")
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
		binary.LittleEndian.PutUint32(b[40:44], uint32(item.frames*2))
		for i := int64(0); i < item.frames; i++ {
			v := int16(math.Round(6000 * math.Sin(2*math.Pi*160*float64(i)/48000)))
			binary.LittleEndian.PutUint16(b[44+2*i:46+2*i], uint16(v))
		}
		h := sha256.Sum256(b)
		digest := hex.EncodeToString(h[:])
		indices := []int64{}
		for i := int64(0); i < item.frames; i += 240 {
			indices = append(indices, i)
		}
		if item.semantics == adapter.Start {
			indices = append(indices, item.frames)
		}
		sourceID := "mock_" + item.name + "_source"
		e := adapter.Envelope{Schema: adapter.Schema, Classification: adapter.Classification, ScienceStatus: adapter.Unqualified, SourceID: sourceID, SourceVersion: "synthetic_v0", AudioSHA256: digest, SampleRateHz: 48000, AudioSamples: item.frames, TimeOriginSample: 0, StateIntervalSamples: 240, StateSemantics: item.semantics, StateIndices: indices}
		if err := adapter.Validate(e, b, adapter.Expectation{SourceID: sourceID, SourceVersion: "synthetic_v0", AudioSHA256: digest}); err != nil {
			panic(err)
		}
		manifest, err := json.MarshalIndent(e, "", "  ")
		must(err)
		manifest = append(manifest, '\n')
		must(os.WriteFile(filepath.Join(*out, item.name+".wav"), b, 0600))
		must(os.WriteFile(filepath.Join(*out, item.name+".json"), manifest, 0600))
		fmt.Printf("%s %s %d samples %d observation frames\n", item.name, digest, item.frames, len(indices))
	}
}
