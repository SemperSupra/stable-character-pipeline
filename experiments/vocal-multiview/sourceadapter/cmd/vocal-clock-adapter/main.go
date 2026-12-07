// A source-neutral, local-only validation CLI. The caller must provide an
// independently trusted source reference; manifest assertions never self-admit.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"

	adapter "example.invalid/vocal-sourceadapter-research"
)

func readBounded(path string, capBytes int64) ([]byte, error) {
	f, e := os.Open(path)
	if e != nil {
		return nil, e
	}
	defer f.Close()
	b, e := io.ReadAll(io.LimitReader(f, capBytes+1))
	if e != nil {
		return nil, e
	}
	if int64(len(b)) > capBytes {
		return nil, errors.New("file exceeds bounded local input limit")
	}
	return b, nil
}

// Envelope has flat fields and one numeric array. Duplicate top-level keys
// could otherwise override a validated source ID under Go's JSON decoder.
func noDuplicateTopLevel(raw []byte) error {
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	t, e := d.Token()
	if e != nil || t != json.Delim('{') {
		return errors.New("manifest must be a JSON object")
	}
	seen := map[string]bool{}
	for d.More() {
		k, e := d.Token()
		if e != nil {
			return e
		}
		s, ok := k.(string)
		if !ok {
			return errors.New("non-string key")
		}
		if seen[s] {
			return fmt.Errorf("duplicate field: %s", s)
		}
		seen[s] = true
		var v json.RawMessage
		if e := d.Decode(&v); e != nil {
			return e
		}
	}
	t, e = d.Token()
	if e != nil || t != json.Delim('}') {
		return errors.New("invalid object end")
	}
	if _, e = d.Token(); e != io.EOF {
		return errors.New("trailing JSON values")
	}
	return nil
}
func execute() error {
	manifest := flag.String("manifest", "", "bounded local source timing envelope JSON")
	wav := flag.String("wav", "", "bounded local PCM16 mono WAV")
	id := flag.String("expected-source-id", "", "independently admitted source ID")
	ver := flag.String("expected-version", "", "independently admitted source version")
	digest := flag.String("expected-sha256", "", "independently admitted actual WAV SHA256")
	frame := flag.Int64("frame", 0, "video frame index")
	fpsNum := flag.Int64("fps-num", 20, "rational frame rate numerator")
	fpsDen := flag.Int64("fps-den", 1, "rational frame rate denominator")
	flag.Parse()
	if *manifest == "" || *wav == "" || *id == "" || *ver == "" || *digest == "" {
		return errors.New("manifest/wav and independent source evidence are all required")
	}
	raw, e := readBounded(*manifest, 100_000)
	if e != nil {
		return e
	}
	if e := noDuplicateTopLevel(raw); e != nil {
		return e
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	var envelope adapter.Envelope
	if e := d.Decode(&envelope); e != nil {
		return e
	}
	b, e := readBounded(*wav, 4_000_044)
	if e != nil {
		return e
	}
	admitted, e := adapter.Admit(envelope, b, adapter.Expectation{SourceID: *id, SourceVersion: *ver, AudioSHA256: *digest})
	if e != nil {
		return e
	}
	result, e := admitted.FrameAt(*frame, *fpsNum, *fpsDen)
	if e != nil {
		return e
	}
	return json.NewEncoder(os.Stdout).Encode(result)
}
func main() {
	if e := execute(); e != nil {
		fmt.Fprintln(os.Stderr, "SOURCE_ADMISSION_REJECTED:", e)
		os.Exit(3)
	}
}
