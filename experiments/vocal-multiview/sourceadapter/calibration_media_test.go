//go:build mediawitness

package sourceadapter

// Source-owned calibration fixture only: three colored regions, not a face,
// anatomy, speech, or physical engine. Two actual media streams share one
// authored integer-sample event schedule. The R04 observer sees only video.
import (
 "bytes"
 "encoding/binary"
 "encoding/json"
 "math"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
 "testing"
)

type calibrationMedia struct {
 take TakeBinding
 env Envelope
 expect Expectation
 takePin string
 wav, video []byte
 path string
}

func calibrationLevel(frame, shift int) int {
 n:=frame-shift
 if n<0{return 0}
 v:=n-7
 if 31-n<v {v=31-n}
 if v<0{return 0}
 if v>12{return 12}
 return v
}

func calibrationProduce(t *testing.T, name string, shift int) calibrationMedia {
 t.Helper()
 dir:=t.TempDir()
 const w=256
 var raw bytes.Buffer
 pcm:=make([]byte,44+96000*2)
 copy(pcm,"RIFF");copy(pcm[8:],"WAVEfmt ");copy(pcm[36:],"data")
 binary.LittleEndian.PutUint32(pcm[4:],uint32(len(pcm)-8))
 binary.LittleEndian.PutUint32(pcm[16:],16)
 binary.LittleEndian.PutUint16(pcm[20:],1);binary.LittleEndian.PutUint16(pcm[22:],1)
 binary.LittleEndian.PutUint32(pcm[24:],48000);binary.LittleEndian.PutUint32(pcm[28:],96000)
 binary.LittleEndian.PutUint16(pcm[32:],2);binary.LittleEndian.PutUint16(pcm[34:],16)
 binary.LittleEndian.PutUint32(pcm[40:],192000)
 for i:=0;i<48;i++{
  level:=calibrationLevel(i,shift)
  rgb:=bytes.Repeat([]byte{28,28,28},w*w)
  rect:=func(x,y,width,height int,c []byte){
   for yy:=y;yy<y+height;yy++{for xx:=x;xx<x+width;xx++{copy(rgb[3*(yy*w+xx):],c)}}
  }
  rect(191-3*level,183,35,27,[]byte{22,125,231})
  rect(97,147,55,18-level,[]byte{220,30,30})
  rect(99,99,40,16-level,[]byte{22,125,231})
  raw.Write(rgb)
  for j:=0;j<2000;j++{
   sample:=i*2000+j
   v:=int16(math.Round(float64(level*500)*math.Sin(2*math.Pi*160*float64(sample)/48000)))
   binary.LittleEndian.PutUint16(pcm[44+sample*2:],uint16(v))
  }
 }
 videoPath:=filepath.Join(dir,"calibration.mp4")
 cmd:=exec.Command("ffmpeg","-nostdin","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s","256x256","-r","24","-i","-","-c:v","libx264","-pix_fmt","yuv420p","-threads","1",videoPath)
 cmd.Stdin=&raw
 if out,err:=cmd.CombinedOutput();err!=nil{t.Fatalf("native encode: %v %s",err,out)}
 video,err:=os.ReadFile(videoPath);if err!=nil{t.Fatal(err)}
 indices:=make([]int64,400);for i:=range indices{indices[i]=int64(i)*240}
 e:=Envelope{Schema:Schema,Classification:Classification,ScienceStatus:Unqualified,SourceID:"calibration_"+name,SourceVersion:"synthetic_v1",AudioSHA256:digest(pcm),SampleRateHz:48000,AudioSamples:96000,StateIntervalSamples:240,StateSemantics:End,StateIndices:indices}
 expected:=Expectation{SourceID:e.SourceID,SourceVersion:e.SourceVersion,AudioSHA256:e.AudioSHA256}
 if err:=Validate(e,pcm,expected);err!=nil{t.Fatal(err)}
 envSHA,err:=typedDigest(e);if err!=nil{t.Fatal(err)}
 rev:=os.Getenv("CALIBRATION_SOURCE_REV")
 if len(rev)!=40||!regexpCommit(rev){t.Fatal("actual source checkout SHA required")}
 take:=TakeBinding{SceneID:"color_calibration",TakeID:"take_"+name,EntityID:"synthetic_proxy",RegionID:"red_region",EventID:"level_event",SourceRevision:rev,AudioEnvelopeSHA256:envSHA,VideoSHA256:digest(video),Classification:Classification}
 pin,err:=typedDigest(take);if err!=nil{t.Fatal(err)}
 // Source-side pins are issued before the observer is invoked. Test authority
 // only; not a separately authenticated source owner or production issuer.
 if err:=os.WriteFile(filepath.Join(dir,"calibration.wav"),pcm,0600);err!=nil{t.Fatal(err)}
 return calibrationMedia{take,e,expected,pin,pcm,video,videoPath}
}

func calibrationObserve(t *testing.T, m calibrationMedia) ([]byte,string) {
 t.Helper()
 observer:=os.Getenv("R04_OBSERVER")
 if observer==""{t.Fatal("pinned R04 observer required")}
 dir:=t.TempDir()
 path:=filepath.Join(dir,"pixels.json")
 cmd:=exec.Command("python3",observer,"--video",m.path,"--out",path)
 if out,err:=cmd.CombinedOutput();err!=nil{t.Fatalf("native observer: %v %s",err,out)}
 data,err:=os.ReadFile(path);if err!=nil{t.Fatal(err)}
 // Distinct observer process, separate output pin; NOT separate actor admission.
 return data,digest(data)
}

func TestActualDecodedCalibrationTake(t *testing.T) {
 a:=calibrationProduce(t,"a",0)
 b:=calibrationProduce(t,"b",5)
 frozen:=calibrationProduce(t,"frozen",100)
 obs,op:=calibrationObserve(t,a)
 r,err:=BindObservedTake(a.take,a.takePin,a.env,a.wav,a.video,obs,a.expect,op)
 if err!=nil{t.Fatal(err)}
 if len(r.Frames)!=48||r.Frames[0].Status!=HoldNoInitial||r.Frames[47].FrameStartSample!=94000{t.Fatal("bad actual take timeline")}
 // Independent decoded pixel values and actual PCM RMS, not the authored
 // level schedule. Compare two observed media channels over all 48 frames.
 var o struct{Observations []struct{Lip int `json:"lip_red_pixel_count"`} `json:"observations"`}
 if err:=json.Unmarshal(obs,&o);err!=nil||len(o.Observations)!=48{t.Fatal("missing actual pixel rows",err)}
 var sx,sy,sxx,syy,sxy float64
 for i,row:=range o.Observations{
  var sum float64
  for j:=0;j<2000;j++{v:=float64(int16(binary.LittleEndian.Uint16(a.wav[44+2*(i*2000+j):])));sum+=v*v}
  x,y:=math.Sqrt(sum/2000),float64(row.Lip)
  sx+=x;sy+=y;sxx+=x*x;syy+=y*y;sxy+=x*y
 }
 corr:=(48*sxy-sx*sy)/math.Sqrt((48*sxx-sx*sx)*(48*syy-sy*sy))
 if math.IsNaN(corr)||corr> -0.90{t.Fatalf("decoded calibration relationship absent: %g",corr)}
 t.Logf("ACTUAL_PCM_RGB_CALIBRATION_ONLY frames=48 correlation=%f source_pin=%s observer_pin=%s wav=%s video=%s",corr,a.takePin,op,a.env.AudioSHA256,a.take.VideoSHA256)
 // Actual second take, equal sample count and profile, changed event time.
 otherObs,otherPin:=calibrationObserve(t,b)
 if _,err:=BindObservedTake(b.take,b.takePin,b.env,b.wav,b.video,otherObs,b.expect,otherPin);err!=nil{t.Fatal("second actual take should admit narrowly",err)}
 for _,c:=range []struct{name string;env Envelope;wav,video,obs []byte;pin,reason string}{
  {"same_duration_audio",b.env,b.wav,a.video,obs,op,"AUDIO_ENVELOPE_MISMATCH"},
  {"same_duration_video",a.env,a.wav,b.video,obs,op,"VIDEO_BYTES_MISMATCH"},
  {"other_observer",a.env,a.wav,a.video,otherObs,op,"OBSERVATION_PIN_MISMATCH"},
 }{t.Run(c.name,func(t *testing.T){
  got,err:=BindObservedTake(a.take,a.takePin,c.env,c.wav,c.video,c.obs,a.expect,c.pin)
  if err==nil||err.Error()!=c.reason||len(got.Frames)!=0{t.Fatalf("wanted %s, got %v",c.reason,err)}
 })}
 staticObs,staticPin:=calibrationObserve(t,frozen)
 if !strings.Contains(string(staticObs),"ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE"){t.Fatal("frozen actual video should abstain")}
 if _,err:=BindObservedTake(frozen.take,frozen.takePin,frozen.env,frozen.wav,frozen.video,staticObs,frozen.expect,staticPin);err==nil||err.Error()!="OBSERVATION_PROVENANCE_OR_ABSTENTION"{t.Fatalf("frozen evidence admitted: %v",err)}
}
