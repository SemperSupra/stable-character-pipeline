package main
import (
 "bytes"
 "crypto/sha256"
 "encoding/binary"
 "os"
 "path/filepath"
 "testing"
)
func TestDeterministicWAVAndExact48kHeader(t *testing.T){
 src:=events()
 a,e:=synth(src);if e!=nil{t.Fatal(e)}
 b,e:=synth(src);if e!=nil{t.Fatal(e)}
 if !bytes.Equal(a,b){t.Fatal("unseeded source change")}
 if len(a)!=44+96000*2||string(a[:4])!="RIFF"||string(a[8:12])!="WAVE"||string(a[36:40])!="data"{t.Fatal("invalid actual RIFF WAV")}
 if binary.LittleEndian.Uint32(a[24:28])!=48000||binary.LittleEndian.Uint16(a[22:24])!=1||binary.LittleEndian.Uint16(a[34:36])!=16 {t.Fatal("wrong PCM clock")}
 if binary.LittleEndian.Uint32(a[40:44])!=duration*2{t.Fatal("missing exact 96k source samples")}
 nonzero:=0
 for i:=44;i<len(a);i++{if a[i]!=0{nonzero++}}
 if nonzero<20000{t.Fatalf("silent source %d",nonzero)}
 hash:=sha256.Sum256(a)
 m:=sourceManifest(src,a)
 if len(m)<200||hash==([32]byte{}) {t.Fatal("missing source truth")}
}
func TestInvalidWindowsFailBeforeWrite(t *testing.T){
 es:=events()
 for name,mut:=range map[string]func([]Event){
  "reverse":func(x []Event){x[1].Start=x[1].End+1},
  "overlap":func(x []Event){x[1].Start=x[0].Start},
  "end":func(x []Event){x[2].End=duration},
  "freq":func(x []Event){x[2].Freq=-100},
  "amplitude":func(x []Event){x[0].Amp=2},
 }{
  t.Run(name,func(t *testing.T){copyEvents:=append([]Event(nil),es...);mut(copyEvents);if _,err:=synth(copyEvents);err==nil{t.Fatal("invalid event accepted")}})
 }
}
func TestRetainSourceAndRefuseOverwrite(t *testing.T){
 dir:=t.TempDir()
 if err:=produce(dir);err!=nil{t.Fatal(err)}
 wav:=filepath.Join(dir,"fictional_events.wav")
 original,e:=os.ReadFile(wav);if e!=nil{t.Fatal(e)}
 if e:=produce(dir);e==nil{t.Fatal("overwrote source/hidden evidence")}
 now,e:=os.ReadFile(wav);if e!=nil||!bytes.Equal(original,now){t.Fatal("source changed after denied overwrite")}
}
