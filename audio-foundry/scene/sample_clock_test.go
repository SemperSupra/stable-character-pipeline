package scene

import (
 "encoding/binary"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "testing"
)

// Test actual scene.Render with a quiet synthetic calibration waveform. The
// independently decoded sample positions, not WAV duration or timestamps,
// are the oracle. The terminal cue detects loss at the scene boundary.
func TestRenderPreservesSampleClock(t *testing.T) {
 for _, delayMS := range []int{0, 100} {
  t.Run(fmt.Sprintf("start_%dms",delayMS),func(t *testing.T){
   const rate=48000
   const total=96000
   const cueLength=240
   delay:=delayMS*48
   n:=total-delay
   wav:=make([]byte,44+2*n)
   copy(wav,"RIFF")
   binary.LittleEndian.PutUint32(wav[4:],uint32(len(wav)-8))
   copy(wav[8:],"WAVEfmt ")
   binary.LittleEndian.PutUint32(wav[16:],16)
   binary.LittleEndian.PutUint16(wav[20:],1)
   binary.LittleEndian.PutUint16(wav[22:],1)
   binary.LittleEndian.PutUint32(wav[24:],rate)
   binary.LittleEndian.PutUint32(wav[28:],rate*2)
   binary.LittleEndian.PutUint16(wav[32:],2)
   binary.LittleEndian.PutUint16(wav[34:],16)
   copy(wav[36:],"data")
   binary.LittleEndian.PutUint32(wav[40:],uint32(n*2))
   for _,start:=range []int{4800,n-cueLength}{
    for i:=0;i<cueLength;i++{
     v:=int16(12000)
     if i%12>=6{v=-v}
     binary.LittleEndian.PutUint16(wav[44+2*(start+i):],uint16(v))
    }
   }
   root:=t.TempDir()
   if err:=os.WriteFile(filepath.Join(root,"cue.wav"),wav,0600);err!=nil{t.Fatal(err)}
   sha,_,err:=Hash(filepath.Join(root,"cue.wav"))
   if err!=nil{t.Fatal(err)}
   m:=Manifest{Schema:Schema,ID:"clock_calibration",Classification:Public,DurationMS:2000,SampleRateHz:rate,Channels:1,
    Tracks:[]Track{{ID:"cue",Category:"effects",Asset:"cue.wav",SHA256:sha,StartMS:delayMS,DurationMS:2000-delayMS}},
    Events:[]Event{{ID:"first",TrackID:"cue",EntityID:"fictional_proxy",Kind:"calibration",TimeMS:delayMS+100},{ID:"last",TrackID:"cue",EntityID:"fictional_proxy",Kind:"calibration",TimeMS:1995}}}
   out:=filepath.Join(root,"mixed.wav")
   r,err:=m.Render(root,out,false)
   if err!=nil{t.Fatal(err)}
   actualSHA,_,err:=Hash(out)
   if err!=nil||r.OutputSHA256!=actualSHA{t.Fatal("output digest mismatch",err)}
   pcm,err:=exec.Command("ffmpeg","-nostdin","-v","error","-i",out,"-map","0:a:0","-c:a","pcm_s16le","-f","s16le","-").Output()
   if err!=nil{t.Fatal("independent PCM decode",err)}
   if len(pcm)!=2*total{t.Fatalf("decoded samples %d, want %d",len(pcm)/2,total)}
   first,last,tail,mismatch:=-1,-1,0,0
   for i:=0;i<total;i++{
    v:=int(int16(binary.LittleEndian.Uint16(pcm[2*i:])))
    audible:=v>1000||v< -1000
    expected:=(i>=4800+delay&&i<4800+delay+cueLength)||i>=total-cueLength
    if audible{
     if first<0{first=i}
     last=i
     if i>=total-cueLength{tail++}
    }
    if audible!=expected{mismatch++}
   }
   t.Logf("SCENE_SAMPLE_CLOCK delay_ms=%d first=%d last=%d terminal_cue_samples=%d mismatches=%d",delayMS,first,last,tail,mismatch)
   if mismatch!=0{t.Fatalf("scene sample-clock mismatch: first=%d expected=%d terminal cue=%d expected=%d",first,4800+delay,tail,cueLength)}
  })
 }
}
