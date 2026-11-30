// R05 original synthetic acoustic signal, not speech, anatomy, fluid or swallow physics.
// All events are invented for source-bound audio-byte inference experiments.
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
)
const rate=48000
const duration=96000
const rights="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
const script="fictional-acoustic-activity-script-r05-v1\n"
type Event struct{
 ID string
 Start int
 End int
 Freq float64
 Amp float64
}
func events()[]Event{
 return []Event{
  {"respiration_proxy",10000,21000,280,0.17},
  {"sip_acoustic_proxy",42500,46000,680,0.29},
  {"swallow_acoustic_proxy",48000,52500,1100,0.22},
 }
}
func validate(es []Event)error{
 if len(es)!=3{return errors.New("EXPECTED_THREE_SOURCE_FIXTURES")}
 prev:=0
 for _,e:=range es{
  if e.ID==""||e.Start<prev||e.End<=e.Start||e.End>=duration||e.Freq<80||e.Freq>3000||e.Amp<=0||e.Amp>.8{return errors.New("SOURCE_ENVELOPE_OR_CLOCK")}
  prev=e.End
 }
 return nil
}
func synth(es []Event)([]byte,error){
 if e:=validate(es);e!=nil{return nil,e}
 wav:=make([]byte,44+duration*2)
 copy(wav[:4],[]byte("RIFF"))
 binary.LittleEndian.PutUint32(wav[4:8],uint32(len(wav)-8))
 copy(wav[8:12],[]byte("WAVE"))
 copy(wav[12:16],[]byte("fmt "))
 binary.LittleEndian.PutUint32(wav[16:20],16)
 binary.LittleEndian.PutUint16(wav[20:22],1)
 binary.LittleEndian.PutUint16(wav[22:24],1)
 binary.LittleEndian.PutUint32(wav[24:28],rate)
 binary.LittleEndian.PutUint32(wav[28:32],rate*2)
 binary.LittleEndian.PutUint16(wav[32:34],2)
 binary.LittleEndian.PutUint16(wav[34:36],16)
 copy(wav[36:40],[]byte("data"))
 binary.LittleEndian.PutUint32(wav[40:44],duration*2)
 for _,e:=range es{
  n:=e.End-e.Start
  for i:=0;i<n;i++{
   window:=math.Pow(math.Sin(math.Pi*(float64(i)+.5)/float64(n)),2)
   signal:=e.Amp*window*math.Sin(2*math.Pi*e.Freq*float64(i)/rate)
   sample:=int16(math.Round(32767*signal))
   binary.LittleEndian.PutUint16(wav[44+(e.Start+i)*2:],uint16(sample))
  }
 }
 return wav,nil
}
func sourceManifest(es []Event,wav []byte)[]byte{
 sh:=sha256.Sum256([]byte(script))
 wh:=sha256.Sum256(wav)
 e:=make([]map[string]any,0,len(es))
 for _,v:=range es{
  e=append(e,map[string]any{
   "id":v.ID,"start_sample":v.Start,"end_sample":v.End,
   "carrier_hz":v.Freq,"amplitude":v.Amp,
   "source_class":"AUTHOR_SCRIPTED_ACOUSTIC_PROXY_NOT_OBSERVED_PHYSIOLOGY"})
 }
 raw,_:=json.MarshalIndent(map[string]any{
  "schema":"scp.r05.original_acoustic_event_truth.v0",
  "rights":rights,"script_sha256":hex.EncodeToString(sh[:]),
  "wav_sha256":hex.EncodeToString(wh[:]),
  "audio_hz":rate,"duration_samples":duration,
  "audio_kind":"ORIGINAL_SYNTHETIC_TONES_NO_TTS_NO_VOICE",
  "source_events":e,
  "biological_validity":"UNVERIFIED_NOT_CLAIMED",
  "renderer":"GO_1_23_STANDARD_LIBRARY_NO_EXTERNAL_MODEL",
 },"","  ")
 return append(raw,'\n')
}
func saveNew(path string,raw []byte)error{
 f,e:=os.OpenFile(path,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600);if e!=nil{return e}
 defer f.Close()
 if _,e=f.Write(raw);e!=nil{return e}
 return f.Sync()
}
func produce(out string)error{
 if out==""{return errors.New("OUTPUT_REQUIRED")}
 es:=events()
 b,e:=synth(es);if e!=nil{return e}
 if e=os.MkdirAll(out,0700);e!=nil{return e}
 audio:=filepath.Join(out,"fictional_events.wav")
 truth:=filepath.Join(out,"source_truth.json")
 if _,e=os.Stat(audio);e==nil{return errors.New("NO_OVERWRITE_AUDIO")}
 if _,e=os.Stat(truth);e==nil{return errors.New("NO_OVERWRITE_TRUTH")}
 if e=saveNew(audio,b);e!=nil{return e}
 if e=saveNew(truth,sourceManifest(es,b));e!=nil{return e}
 fmt.Println("R05_SOURCE_ONLY_ACOUSTIC_PRODUCER",len(b),"bytes",len(es),"authored events",rate,"Hz")
 return nil
}
func main(){
 out:=flag.String("out","","output directory containing 48k WAV + hidden original JSON truth")
 flag.Parse()
 if e:=produce(*out);e!=nil{fmt.Fprintln(os.Stderr,"ERROR:",e);os.Exit(1)}
}
