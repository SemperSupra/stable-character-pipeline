package scene

import (
 "encoding/binary"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "testing"
)

// Equal trim and delay must preserve interior PCM cue positions. At 44.1k,
// FFmpeg's millisecond adelay floors while atrim rounds 5/9ms upward.
// This tests the chosen nearest-sample track-start policy, not event metadata.
func TestFractionalMSOffsetDelayCancellation(t *testing.T) {
 for _,rate:=range []int{44100,48000} {
  for _,ms:=range []int{1,5,9,10} {
   t.Run(fmt.Sprintf("%d_%dms",rate,ms),func(t *testing.T){
    wav:=make([]byte,44+2*rate)
    copy(wav,"RIFF")
    binary.LittleEndian.PutUint32(wav[4:],uint32(len(wav)-8))
    copy(wav[8:],"WAVEfmt ")
    binary.LittleEndian.PutUint32(wav[16:],16)
    binary.LittleEndian.PutUint16(wav[20:],1)
    binary.LittleEndian.PutUint16(wav[22:],1)
    binary.LittleEndian.PutUint32(wav[24:],uint32(rate))
    binary.LittleEndian.PutUint32(wav[28:],uint32(rate*2))
    binary.LittleEndian.PutUint16(wav[32:],2)
    binary.LittleEndian.PutUint16(wav[34:],16)
    copy(wav[36:],"data")
    binary.LittleEndian.PutUint32(wav[40:],uint32(rate*2))
    for _,start:=range []int{1000,2000,3000}{
     for i:=0;i<120;i++{
      v:=int16(12000);if i%12>=6{v=-v}
      binary.LittleEndian.PutUint16(wav[44+2*(start+i):],uint16(v))
     }
    }
    root:=t.TempDir()
    path:=filepath.Join(root,"cue.wav")
    if e:=os.WriteFile(path,wav,0600);e!=nil{t.Fatal(e)}
    sha,_,e:=Hash(path);if e!=nil{t.Fatal(e)}
    m:=Manifest{Schema:Schema,ID:"fractional_clock",Classification:Public,DurationMS:1000,SampleRateHz:rate,Channels:1,
     Tracks:[]Track{{ID:"cue",Category:"effects",Asset:"cue.wav",SHA256:sha,StartMS:ms,OffsetMS:ms,DurationMS:900}}}
    out:=filepath.Join(root,"mixed.wav")
    if _,e=m.Render(root,out,false);e!=nil{t.Fatal(e)}
    pcm,e:=exec.Command("ffmpeg","-nostdin","-v","error","-i",out,"-map","0:a:0","-c:a","pcm_s16le","-f","s16le","-").Output()
    if e!=nil{t.Fatal(e)}
    if len(pcm)!=rate*2{t.Fatalf("PCM length %d",len(pcm))}
    mismatch:=0
    for i:=0;i<rate;i++{
     v:=int(int16(binary.LittleEndian.Uint16(pcm[2*i:])))
     expected:=(i>=1000&&i<1120)||(i>=2000&&i<2120)||(i>=3000&&i<3120)
     if (v>1000||v< -1000)!=expected{mismatch++}
    }
    if mismatch!=0{t.Fatalf("cue support mismatches %d",mismatch)}
   })
  }
 }
}
