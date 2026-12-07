//go:build mediawitness

package sourceadapter

import (
 "encoding/json"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "testing"
)

// Test-only numerical witness. Separate observer processes receive only their
// respective media bytes. No claim of independent actor/issuer or physiology.
type acousticEvent struct {
 Start int `json:"start_sample"`
 End int `json:"end_sample"`
 Label string `json:"semantic_label"`
}
type acousticReceipt struct {
 Schema string `json:"schema"`
 Status string `json:"status"`
 SHA string `json:"wav_sha256"`
 Rate int `json:"audio_hz"`
 Duration int `json:"duration_samples"`
 Events []acousticEvent `json:"events"`
}
func observePCM(t *testing.T,m calibrationMedia) []byte {
 t.Helper()
 observer:=os.Getenv("R05_OBSERVER")
 if observer==""{t.Fatal("pinned R05 observer required")}
 dst:=filepath.Join(t.TempDir(),"acoustic.json")
 cmd:=exec.Command("python3",observer,"--wav",filepath.Join(filepath.Dir(m.path),"calibration.wav"),"--out",dst)
 if out,err:=cmd.CombinedOutput();err!=nil{t.Fatalf("R05 actual PCM observer: %v %s",err,out)}
 data,err:=os.ReadFile(dst);if err!=nil{t.Fatal(err)}
 return data
}
func observedWindow(data,wav []byte,videoStart,videoEnd int)(acousticEvent,error){
 var r acousticReceipt
 if err:=json.Unmarshal(data,&r);err!=nil{return acousticEvent{},fmt.Errorf("ACOUSTIC_JSON")}
 if r.Schema!="scp.r05.waveform_only_acoustic_observations.v0"||r.Rate!=48000||r.Duration!=96000||r.SHA!=digest(wav){return acousticEvent{},fmt.Errorf("ACOUSTIC_SOURCE_OR_CLOCK")}
 if r.Status!="AUDIO_EVENT_TIMING_OBSERVED_UNCLASSIFIED"||len(r.Events)!=1{return acousticEvent{},fmt.Errorf("ACOUSTIC_ABSTENTION_OR_COUNT")}
 e:=r.Events[0]
 if e.Label!="UNKNOWN"||e.Start<0||e.End>96000||e.Start>=e.End{return acousticEvent{},fmt.Errorf("ACOUSTIC_SEMANTIC_OR_BOUNDS")}
 // Visual witness resolution is 2000 samples/frame; allow one frame plus
 // two 120-sample R05 windows. This is a geometric calibration tolerance,
 // not a physiological timing threshold.
 if absSamples(e.Start-videoStart)>2240||absSamples(e.End-videoEnd)>2240{return acousticEvent{},fmt.Errorf("CROSS_MODAL_WINDOW_MISMATCH")}
 return e,nil
}
func absSamples(x int)int{if x<0{return -x};return x}
func videoWindow(t *testing.T,data []byte)(int,int){
 t.Helper()
 var o struct{Observations []struct{Lip int `json:"lip_red_pixel_count"`} `json:"observations"`}
 if err:=json.Unmarshal(data,&o);err!=nil||len(o.Observations)!=48{t.Fatal("missing actual visual observations",err)}
 // Compare independently decoded red area to the first quiet frame, not
 // the source's authored level schedule. 80 pixels is between nominal
 // one- and two-level change in the original 55-pixel-wide region.
 start,end:=-1,-1
 for i,r:=range o.Observations{
  if o.Observations[0].Lip-r.Lip>=80{
   if start<0{start=i*2000};end=(i+1)*2000
  }
 }
 if start<0||end<=start{t.Fatal("no observed visual window")}
 return start,end
}
func TestActualDualObserverWindows(t *testing.T){
 a,b:=calibrationProduce(t,"dual_a",0),calibrationProduce(t,"dual_b",5)
 frozen:=calibrationProduce(t,"dual_frozen",100)
 ao,ap:=calibrationObserve(t,a);bo,bp:=calibrationObserve(t,b)
 ar,br:=observePCM(t,a),observePCM(t,b)
 if _,err:=BindObservedTake(a.take,a.takePin,a.env,a.wav,a.video,ao,a.expect,ap);err!=nil{t.Fatal(err)}
 if _,err:=BindObservedTake(b.take,b.takePin,b.env,b.wav,b.video,bo,b.expect,bp);err!=nil{t.Fatal(err)}
 as,ae:=videoWindow(t,ao);bs,be:=videoWindow(t,bo)
 aw,err:=observedWindow(ar,a.wav,as,ae);if err!=nil{t.Fatal("A",err)}
 bw,err:=observedWindow(br,b.wav,bs,be);if err!=nil{t.Fatal("B",err)}
 // Distinguish two same-duration takes by measured event displacement.
 if absSamples((bw.Start-aw.Start)-10000)>240||absSamples((bw.End-aw.End)-10000)>240{t.Fatal("wrong observed inter-take acoustic displacement")}
 if bs-as!=10000||be-ae!=10000{t.Fatal("wrong observed inter-take visual displacement")}
 t.Logf("DUAL_OBSERVER_CALIBRATION_ONLY A audio=%d:%d video=%d:%d audio_receipt=%s B audio=%d:%d video=%d:%d audio_receipt=%s",aw.Start,aw.End,as,ae,digest(ar),bw.Start,bw.End,bs,be,digest(br))
 if _,err:=observedWindow(br,a.wav,as,ae);err==nil||err.Error()!="ACOUSTIC_SOURCE_OR_CLOCK"{t.Fatal("cross-take PCM receipt admitted",err)}
 if _,err:=observedWindow(ar,a.wav,bs,be);err==nil||err.Error()!="CROSS_MODAL_WINDOW_MISMATCH"{t.Fatal("same-duration wrong visual event window admitted",err)}
 var mutant acousticReceipt
 if err:=json.Unmarshal(ar,&mutant);err!=nil{t.Fatal(err)}
 mutant.Events[0].Label="speech"
 raw,err:=json.Marshal(mutant);if err!=nil{t.Fatal(err)}
 if _,err:=observedWindow(raw,a.wav,as,ae);err==nil||err.Error()!="ACOUSTIC_SEMANTIC_OR_BOUNDS"{t.Fatal("unsupported semantic promotion admitted",err)}
 quiet:=observePCM(t,frozen)
 var qr acousticReceipt
 if err:=json.Unmarshal(quiet,&qr);err!=nil{t.Fatal(err)}
 if qr.Status!="ABSTAIN_SILENT_OR_NONDETECTABLE"||len(qr.Events)!=0||qr.SHA!=digest(frozen.wav){t.Fatal("silent negative did not abstain")}
 if _,err:=observedWindow(quiet,frozen.wav,as,ae);err==nil||err.Error()!="ACOUSTIC_ABSTENTION_OR_COUNT"{t.Fatal("silent negative admitted",err)}
}
