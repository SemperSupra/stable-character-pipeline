// Bounded standalone RIFF/PCM16 reader. Native FFmpeg may emit normal LIST/INFO.
// A fixed 44-byte data-offset assumption was the original local first RED.
package scenecritic

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
)

func SHA(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }
func PCM(data []byte, frames int64) ([]int16, error) {
	if frames < 1 || frames > 480000 || len(data) < 44 || len(data) > 4_001_024 || string(data[:4]) != "RIFF" || string(data[8:12]) != "WAVE" || binary.LittleEndian.Uint32(data[4:8]) != uint32(len(data)-8) {
		return nil, errors.New("unsupported bounded standard PCM16 RIFF/WAVE")
	}
	var foundFmt, foundData bool
	var payload []byte
	for at := 12; at < len(data); {
		if at+8 > len(data) {
			return nil, errors.New("truncated WAV chunk header")
		}
		tag := string(data[at : at+4])
		size := int64(binary.LittleEndian.Uint32(data[at+4 : at+8]))
		at += 8
		if size < 0 || size > int64(len(data)-at) {
			return nil, errors.New("WAV chunk exceeds file")
		}
		end := at + int(size)
		switch tag {
		case "fmt ":
			if foundFmt || size != 16 {
				return nil, errors.New("duplicate/unsupported PCM format chunk")
			}
			f := data[at:end]
			if binary.LittleEndian.Uint16(f[0:2]) != 1 || binary.LittleEndian.Uint16(f[2:4]) != 1 || binary.LittleEndian.Uint32(f[4:8]) != 48000 || binary.LittleEndian.Uint32(f[8:12]) != 96000 || binary.LittleEndian.Uint16(f[12:14]) != 2 || binary.LittleEndian.Uint16(f[14:16]) != 16 {
				return nil, errors.New("unexpected rate/channel/PCM bit depth")
			}
			foundFmt = true
		case "data":
			if foundData || size != frames*2 {
				return nil, errors.New("wrong/duplicate PCM payload length")
			}
			payload = data[at:end]
			foundData = true
		case "LIST", "JUNK":
			if size > 4096 {
				return nil, errors.New("oversized metadata or padding chunk")
			}
		default:
			return nil, fmt.Errorf("unsupported WAV ancillary chunk %q", tag)
		}
		at = end
		if size%2 != 0 {
			if at >= len(data) {
				return nil, errors.New("missing WAV chunk padding")
			}
			at++
		}
	}
	if !foundFmt || !foundData {
		return nil, errors.New("missing PCM format/data chunk")
	}
	out := make([]int16, frames)
	for i := range out {
		out[i] = int16(binary.LittleEndian.Uint16(payload[2*i : 2*i+2]))
	}
	return out, nil
}
