package scene

import (
 "encoding/binary"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "testing"
)

// Test actual scene.Render with integral-ms sample boundaries at both rates.
// Stereo channels have distinct first cue positions; source trim and timeline
// delay are different operations. This is not a codec/perceptual test.
func TestRenderClockRateChannelOffset(t *testing.T) {
 for _, tc := range []struct{rate,channels int}{{44100,1},{44100,2},{48000,2}} {
  t.Run(fmt.Sprintf("%d_%dch",tc.rate,tc.channels),func(t *testing.T){
   rate,ch:=tc.rate,tc.channels
   unit:=rate/100
   total,offset,delay,duration,cue:=200*unit,20*unit,10*unit,180*unit,unit/2
   wav:=make([]byte,44+total*ch*2)
   copy(wav,"RIFF")
   binary.LittleEndian.PutUint32(wav[4:],uint32(len(wav)-8))
   copy(wav[8:],"WAVEfmt ")
   binary.LittleEndian.PutUint32(wav[16:],16)
   binary.LittleEndian.PutUint16(wav[20:],1)
   binary.LittleEndian.PutUint16(wav[22:],uint16(ch))
   binary.LittleEndian.PutUint32(wav[24:],uint32(rate))
   binary.LittleEndian.PutUint32(wav[28:],uint32(rate*ch*2))
   binary.LittleEndian.PutUint16(wav[32:],uint16(ch*2))
   binary.LittleEndian.PutUint16(wav[34:],16)
   copy(wav[36:],"data")
   binary.LittleEndian.PutUint32(wav[40:],uint32(total*ch*2))
   for c:=0;c<ch;c++ {
    for _,start:=range []int{offset+10*unit+c*unit,offset+duration-cue} {
     for i:=0;i<cue;i++ {
      v:=int16(12000);if i%12>=6 {v=-v}
      binary.LittleEndian.PutUint16(wav[44+2*((start+i)*ch+c):],uint16(v))
     }
    }
   }
   root:=t.TempDir()
   if err:=os.WriteFile(filepath.Join(root,"cue.wav"),wav,0600);err!=nil {t.Fatal(err)}
   sha,_,err:=Hash(filepath.Join(root,"cue.wav"));if err!=nil {t.Fatal(err)}
   m:=Manifest{Schema:Schema,ID:"clock_matrix",Classification:Public,DurationMS:2000,SampleRateHz:rate,Channels:ch,
    Tracks:[]Track{{ID:"cue",Category:"effects",Asset:"cue.wav",SHA256:sha,StartMS:100,OffsetMS:200,DurationMS:1800}}}
   out:=filepath.Join(root,"mixed.wav")
   r,err:=m.Render(root,out,false);if err!=nil {t.Fatal(err)}
   actualSHA,_,err:=Hash(out);if err!=nil||r.OutputSHA256!=actualSHA {t.Fatal("output digest mismatch",err)}
   pcm,err:=exec.Command("ffmpeg","-nostdin","-v","error","-i",out,"-map","0:a:0","-c:a","pcm_s16le","-f","s16le","-").Output()
   if err!=nil {t.Fatal("independent PCM decode",err)}
   if len(pcm)!=total*ch*2 {t.Fatalf("PCM bytes %d want %d",len(pcm),total*ch*2)}
   for c:=0;c<ch;c++ {
    first,last,mismatch:=-1,-1,0
    expectedFirst:=delay+10*unit+c*unit
    for i:=0;i<total;i++ {
     v:=int(int16(binary.LittleEndian.Uint16(pcm[2*(i*ch+c):])))
     audible:=v>1000||v< -1000
     expected:=(i>=expectedFirst&&i<expectedFirst+cue)||(i>=delay+duration-cue&&i<delay+duration)
     if audible {if first<0 {first=i};last=i}
     if audible!=expected {mismatch++}
    }
    t.Logf("CLOCK_MATRIX rate=%d channels=%d channel=%d first=%d last=%d mismatches=%d",rate,ch,c,first,last,mismatch)
    if mismatch!=0 {t.Errorf("channel %d clock mismatch %d, first %d want %d",c,mismatch,first,expectedFirst)}
   }
  })
 }
}
