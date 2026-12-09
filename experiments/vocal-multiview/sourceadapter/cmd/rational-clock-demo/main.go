// Command rational-clock-demo runs the original public synthetic rational-fps
// DoE and emits typed, source-bound JSON for independent Python Fraction checks.
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"

	sourceadapter "example.invalid/vocal-sourceadapter-research"
	"example.invalid/vocal-sourceadapter-research/rationalrdte"
)

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "CLOCK_DOE_REJECTED:", err)
		os.Exit(4)
	}
}
func run() error {
	manifest := flag.String("manifest", "", "original synthetic source envelope JSON")
	wav := flag.String("wav", "", "actual RIFF PCM16 source")
	id := flag.String("expected-source-id", "", "independently supplied source ID")
	version := flag.String("expected-version", "", "independently supplied source version")
	sha := flag.String("expected-sha256", "", "independently computed WAV SHA256")
	flag.Parse()
	if *manifest == "" || *wav == "" || *id == "" || *version == "" || *sha == "" || flag.NArg() != 0 {
		return fmt.Errorf("require -manifest -wav -expected-source-id -expected-version -expected-sha256")
	}
	b, err := os.ReadFile(*wav)
	if err != nil {
		return err
	}
	if len(b) > 4_000_044 {
		return fmt.Errorf("oversized WAV")
	}
	h := sha256.Sum256(b)
	if hex.EncodeToString(h[:]) != *sha {
		return fmt.Errorf("external source hash mismatch")
	}
	data, err := os.ReadFile(*manifest)
	if err != nil {
		return err
	}
	if len(data) > 250000 {
		return fmt.Errorf("oversized manifest")
	}
	d := json.NewDecoder(bytes.NewReader(data))
	d.DisallowUnknownFields()
	var e sourceadapter.Envelope
	if err := d.Decode(&e); err != nil {
		return err
	}
	var trailing any
	if d.Decode(&trailing) != io.EOF {
		return fmt.Errorf("trailing manifest JSON")
	}
	out, err := rationalrdte.Run(e, b, sourceadapter.Expectation{SourceID: *id, SourceVersion: *version, AudioSHA256: *sha})
	if err != nil {
		return err
	}
	return json.NewEncoder(os.Stdout).Encode(out)
}
