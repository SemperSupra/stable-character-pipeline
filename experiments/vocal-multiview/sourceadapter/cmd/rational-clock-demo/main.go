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
	"unicode/utf8"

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
	b, err := readBoundedRegular(*wav, 4_000_044, "WAV")
	if err != nil {
		return err
	}
	h := sha256.Sum256(b)
	if hex.EncodeToString(h[:]) != *sha {
		return fmt.Errorf("external source hash mismatch")
	}
	data, err := readBoundedRegular(*manifest, 250000, "manifest")
	if err != nil {
		return err
	}
	e, err := decodeEnvelope(data)
	if err != nil {
		return err
	}
	out, err := rationalrdte.Run(e, b, sourceadapter.Expectation{SourceID: *id, SourceVersion: *version, AudioSHA256: *sha})
	if err != nil {
		return err
	}
	return json.NewEncoder(os.Stdout).Encode(out)
}

// decodeEnvelope admits exactly the versioned raw public source envelope before
// typed semantic validation. The stdlib struct decoder alone accepts absent
// zero values, nulls, case aliases and duplicate member names.
func decodeEnvelope(data []byte) (sourceadapter.Envelope, error) {
	var e sourceadapter.Envelope
	if !utf8.Valid(data) {
		return e, fmt.Errorf("invalid manifest UTF-8")
	}
	required := map[string]bool{
		"schema": true, "classification": true, "science_status": true,
		"source_id": true, "source_version": true, "audio_sha256": true,
		"sample_rate_hz": true, "audio_samples": true, "time_origin_sample": true,
		"state_interval_samples": true, "state_semantics": true, "state_indices": true,
	}
	d := json.NewDecoder(bytes.NewReader(data))
	start, err := d.Token()
	if err != nil || start != json.Delim('{') {
		return e, fmt.Errorf("expected manifest object")
	}
	for d.More() {
		token, err := d.Token()
		if err != nil {
			return e, err
		}
		key, ok := token.(string)
		if !ok || !required[key] {
			return e, fmt.Errorf("unexpected or repeated manifest key %q", key)
		}
		delete(required, key)
		var raw json.RawMessage
		if err := d.Decode(&raw); err != nil {
			return e, err
		}
		if bytes.Equal(bytes.TrimSpace(raw), []byte("null")) {
			return e, fmt.Errorf("null manifest field %q", key)
		}
		if key == "state_indices" {
			// encoding/json silently turns null int64 slice elements into zero.
			var items []json.RawMessage
			if err := json.Unmarshal(raw, &items); err != nil {
				return e, err
			}
			for _, item := range items {
				if bytes.Equal(bytes.TrimSpace(item), []byte("null")) {
					return e, fmt.Errorf("null state index")
				}
			}
		}
	}
	end, err := d.Token()
	if err != nil || end != json.Delim('}') || len(required) != 0 {
		return e, fmt.Errorf("incomplete manifest object")
	}
	var trailing any
	if d.Decode(&trailing) != io.EOF {
		return e, fmt.Errorf("trailing manifest JSON")
	}
	if err := json.Unmarshal(data, &e); err != nil {
		return e, err
	}
	return e, nil
}

// readBoundedRegular is a finite acquisition gate for stable local input paths.
// It follows symlinks to regular files. Concurrent path replacement between
// Stat and Open is partly mitigated on Linux (FIFO nonblocking open).
// Other platforms retain stable-path scope; not an adversarial filesystem sandbox.
func readBoundedRegular(path string, limit int64, kind string) ([]byte, error) {
	before, err := os.Stat(path)
	if err != nil {
		return nil, err
	}
	if before.IsDir() {
		return nil, fmt.Errorf("%s is a directory", kind)
	}
	if !before.Mode().IsRegular() {
		return nil, fmt.Errorf("%s is not a regular file", kind)
	}
	if before.Size() > limit {
		return nil, fmt.Errorf("oversized %s", kind)
	}
	return readAfterStat(path, before, limit, kind)
}

// The saved identity is checked before any read from the opened descriptor.
func readAfterStat(path string, before os.FileInfo, limit int64, kind string) ([]byte, error) {
	f, err := openInput(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil {
		return nil, err
	}
	if !info.Mode().IsRegular() || !os.SameFile(before, info) {
		return nil, fmt.Errorf("%s file changed or is not regular", kind)
	}
	if info.Size() > limit {
		return nil, fmt.Errorf("oversized %s", kind)
	}
	return readAtMost(f, limit, kind)
}

// Enforce the limit on actual bytes even if a regular file grows after Stat.
func readAtMost(r io.Reader, limit int64, kind string) ([]byte, error) {
	data, err := io.ReadAll(io.LimitReader(r, limit+1))
	if err != nil {
		return nil, err
	}
	if int64(len(data)) > limit {
		return nil, fmt.Errorf("oversized %s", kind)
	}
	return data, nil
}
