// Execute from the existing pinned Audio Foundry Go module root.
// It exercises real scene.Load/Plan/Render on PUBLIC synthetic original WAVs.
package main
import (
 "encoding/json"
 "fmt"
 "os"
 "path/filepath"
 "example.invalid/audio-foundry-fixture/scene"
)
func main(){
 if len(os.Args)!=2 {panic("usage: scene_probe <mode-directory>")}
 root:=os.Args[1]
 m,e:=scene.Load(filepath.Join(root,"scene.json"));if e!=nil{panic(fmt.Errorf("real Load: %w",e))}
 if m.Classification!=scene.Public || m.SampleRateHz!=48000 || m.DurationMS!=3000 || m.Channels!=1 || len(m.Tracks)!=1 || len(m.Events)!=1 {panic("unexpected real scene data")}
 plan,e:=m.Plan(root,false);if e!=nil{panic(fmt.Errorf("real Plan: %w",e))}
 if len(plan.Assets)!=1 || plan.Assets[0].SHA256!=m.Tracks[0].SHA256 {panic("unbound real Plan digest")}
 final:=filepath.Join(root,"final.wav")
 receipt,e:=m.Render(root,final,false);if e!=nil{panic(fmt.Errorf("real Render: %w",e))}
 if receipt.OutputSHA256=="" || receipt.OutputBytes<=44 {panic("no actual scene output")}
 if e:=json.NewEncoder(os.Stdout).Encode(map[string]any{"schema":"vocal_r09_native_scene_execution.v0",
  "scene_id":m.ID,"manifest_sha256":plan.ManifestSHA256,"input_sha256":plan.Assets[0].SHA256,"mixed_sha256":receipt.OutputSHA256,
  "status":"PASS_REAL_SCENE_ON_ORIGINAL_SYNTHETIC_ONLY","scientific_claims":"NOT_QUALIFIED"});e!=nil{panic(e)}
}
