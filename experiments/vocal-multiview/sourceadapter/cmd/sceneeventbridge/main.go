// sceneeventbridge converts pre-qualified original public synthetic ensemble
// receipt + external frozen SHA/source proofs to scene_audio.v1/v2 metadata.
// NO actual private voice, imported scene mixer or anatomical claims.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"

	"example.invalid/vocal-sourceadapter-research/ensemble"
	"example.invalid/vocal-sourceadapter-research/sceneeventbridge"
)

func strict(path string, limit int64, obj any) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return err
	}
	if !st.Mode().IsRegular() || st.Size() < 1 || st.Size() > limit {
		return errors.New("nonregular/oversize JSON")
	}
	b, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil {
		return err
	}
	if int64(len(b)) > limit {
		return errors.New("JSON exceeded bounded input")
	}
	d := json.NewDecoder(bytes.NewReader(b))
	d.DisallowUnknownFields()
	if err = d.Decode(obj); err != nil {
		return err
	}
	var more any
	if err = d.Decode(&more); err != io.EOF {
		return errors.New("trailing JSON")
	}
	return nil
}
func readWAV(path string) ([]byte, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return nil, err
	}
	if !st.Mode().IsRegular() || st.Size() < 44 || st.Size() > 4_000_044 {
		return nil, errors.New("nonregular/oversize PCM")
	}
	b, err := io.ReadAll(io.LimitReader(f, 4_000_045))
	if err != nil {
		return nil, err
	}
	if len(b) > 4_000_044 {
		return nil, errors.New("PCM exceeds bound")
	}
	return b, nil
}
func run() error {
	root := flag.String("wavs", "", "directory of preexisting original synthetic actor WAVs")
	receiptPath := flag.String("ensemble", "", "original Go ensemble output JSON")
	proofPath := flag.String("proof", "", "externally frozen source identity, revision and SHA proofs")
	cuePath := flag.String("cues", "", "optional original synthetic cue sample numbers")
	version := flag.String("schema", sceneeventbridge.V1, "scene_audio.v1 or draft scene_audio.v2")
	dest := flag.String("out", "", "new output directory: manifest.json and receipt.json")
	flag.Parse()
	if *root == "" || *receiptPath == "" || *proofPath == "" || *dest == "" || flag.NArg() != 0 {
		return errors.New("usage: sceneeventbridge -wavs DIR -ensemble FILE -proof FILE -schema scene_audio.v1|scene_audio.v2 [-cues FILE] -out NEW_DIR")
	}
	var input ensemble.Receipt
	var proof []sceneeventbridge.Proof
	var cues []sceneeventbridge.Cue
	if err := strict(*receiptPath, 3<<20, &input); err != nil {
		return err
	}
	if err := strict(*proofPath, 4096, &proof); err != nil {
		return err
	}
	if *cuePath != "" {
		if err := strict(*cuePath, 4096, &cues); err != nil {
			return err
		}
	}
	assets := make(map[string][]byte, len(proof))
	for _, p := range proof {
		if p.ActorID == "" || filepath.Base(p.ActorID) != p.ActorID || p.ActorID == "." || p.ActorID == ".." {
			return errors.New("invalid actor asset path")
		}
		blob, err := readWAV(filepath.Join(*root, p.ActorID+".wav"))
		if err != nil {
			return fmt.Errorf("%s.wav: %w", p.ActorID, err)
		}
		assets[p.ActorID] = blob
	}
	manifest, attestation, err := sceneeventbridge.Build(input, assets, proof, *version, cues)
	if err != nil {
		return err
	}
	if err = os.Mkdir(*dest, 0700); err != nil {
		return fmt.Errorf("output directory must be new: %w", err)
	}
	good := false
	defer func() {
		if !good {
			_ = os.RemoveAll(*dest)
		}
	}()
	for _, item := range []struct {
		name  string
		value any
	}{{"manifest.json", manifest}, {"receipt.json", attestation}} {
		b, err := json.MarshalIndent(item.value, "", "  ")
		if err != nil {
			return err
		}
		b = append(b, '\n')
		if err = os.WriteFile(filepath.Join(*dest, item.name), b, 0600); err != nil {
			return err
		}
	}
	good = true
	return json.NewEncoder(os.Stdout).Encode(attestation)
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "SCENE_BRIDGE_REJECTED:", err)
		os.Exit(4)
	}
}
