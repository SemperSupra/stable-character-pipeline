// Run from the immutable original Audio Foundry Go module; read-only production owner.
// This emits actual canonical Go scene.Filter(), plus one precisely controlled
// no-lookahead-compensation variant, never a fork of the mixer.
package main
import("encoding/json";"errors";"flag";"os";"strings";"example.invalid/audio-foundry-fixture/scene")
func main(){p:=flag.String("manifest","","scene manifest");flag.Parse();if *p==""{panic("manifest required")};m,e:=scene.Load(*p);if e!=nil{panic(e)};v:=m.Filter();const fix="alimiter=limit=0.92:latency=1";if strings.Count(v,fix)!=1{panic(errors.New("original limiter contract changed"))};old:=strings.Replace(v,fix,"alimiter=limit=0.92",1);json.NewEncoder(os.Stdout).Encode(map[string]any{"schema":"vocal_limiter_doe.v0","corrected":v,"uncompensated":old,"sample_rate_hz":m.SampleRateHz,"donor":"scene_audio.v2_candidate_4196d34573dcfc29b9c8a8f027f775d7239951e5"})}
