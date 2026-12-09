package main
import (
 "context"
 "fmt"
 "image"
 "image/color"
 "image/png"
 "os"
 "os/exec"
 "path/filepath"
 "testing"
 "time"
)
func writeFrames(t *testing.T,dir string,count int){
 t.Helper();if err:=os.MkdirAll(dir,0700);err!=nil{t.Fatal(err)}
 for i:=1;i<=count;i++{
  img:=image.NewRGBA(image.Rect(0,0,96,96))
  for y:=0;y<96;y++{for x:=0;x<96;x++{
   r:=uint8((x*3+i*11)%256)
   g:=uint8((y*2+i*17)%256)
   b:=uint8(((x+y)*3+i*7)%256)
   if x>i*2-3&&x<i*2+10&&y>16&&y<80{r=255;g=255;b=0}
   img.SetRGBA(x,y,color.RGBA{r,g,b,255})
  }}
  f,e:=os.Create(filepath.Join(dir,fmt.Sprintf("frame_%03d.png",i)));if e!=nil{t.Fatal(e)}
  if e=png.Encode(f,img);e!=nil{f.Close();t.Fatal(e)}
  f.Close()
 }
}
func isAvailable()bool{_,e:=exec.LookPath("ffmpeg");return e==nil}
func TestTemporalCustodySyntheticDOE(t *testing.T){
 if !isAvailable(){t.Fatal("ffmpeg required; do not skip in CI")}
 t.Parallel();root:=t.TempDir();s:=filepath.Join(root,"source")
 const count=48
 writeFrames(t,s,count)
 ctx,cancel:=context.WithTimeout(context.Background(),60*time.Second);defer cancel()
 original:=filepath.Join(root,"original.mp4")
 if e:=encode(ctx,s,original,count,24);e!=nil{t.Fatal(e)}
 accepted,e:=verify(s,original,count,24)
 if e!=nil||accepted.Verdict!="PASS_NARROW_SOURCE_TIMELINE"{t.Fatalf("valid video/source timeline rejected %+v %v",accepted,e)}
 if accepted.Width!=96||accepted.Height!=96||accepted.SourceTimelineSHA256==""{t.Fatal("source digest/dimensions missing")}
 shifted:=filepath.Join(root,"reverse")
 if e=os.MkdirAll(shifted,0700);e!=nil{t.Fatal(e)}
 for i:=1;i<=count;i++{
  from:=filepath.Join(s,fmt.Sprintf("frame_%03d.png",count+1-i))
  to:=filepath.Join(shifted,fmt.Sprintf("frame_%03d.png",i))
  src,e:=os.ReadFile(from);if e!=nil{t.Fatal(e)}
  if e=os.WriteFile(to,src,0600);e!=nil{t.Fatal(e)}
 }
 reversedVideo:=filepath.Join(root,"reversed.mp4")
 if e=encode(ctx,shifted,reversedVideo,count,24);e!=nil{t.Fatal(e)}
 if a,e:=verify(s,reversedVideo,count,24);e!=nil||a.Verdict!="HARD_RED_OR_UNKNOWN_ENVIRONMENT"{t.Fatalf("reversed timeline wrongly accepted: %+v %v",a,e)}
 swapped:=filepath.Join(root,"swapped")
 if e=os.MkdirAll(swapped,0700);e!=nil{t.Fatal(e)}
 for i:=1;i<=count;i++{
  srcIndex:=i;if i==12{srcIndex=36}else if i==36{srcIndex=12}
  content,e:=os.ReadFile(filepath.Join(s,fmt.Sprintf("frame_%03d.png",srcIndex)));if e!=nil{t.Fatal(e)}
  if e=os.WriteFile(filepath.Join(swapped,fmt.Sprintf("frame_%03d.png",i)),content,0600);e!=nil{t.Fatal(e)}
 }
 swapVideo:=filepath.Join(root,"swapped.mp4")
 if e=encode(ctx,swapped,swapVideo,count,24);e!=nil{t.Fatal(e)}
 if a,e:=verify(s,swapVideo,count,24);e!=nil||a.Verdict!="HARD_RED_OR_UNKNOWN_ENVIRONMENT"{t.Fatalf("swapped timeline wrongly accepted %+v %v",a,e)}
 if a,e:=verify(swapped,original,count,24);e!=nil||a.Verdict!="HARD_RED_OR_UNKNOWN_ENVIRONMENT"{t.Fatalf("source substitution accepted %+v %v",a,e)}
 if e=os.WriteFile(filepath.Join(s,"frame_049.png"),[]byte("invalid"),0600);e!=nil{t.Fatal(e)}
 if _,e:=verify(s,original,count,24);e==nil{t.Fatal("extra frame not rejected")}
}
func TestMissingMediaRejected(t *testing.T){
 p:=t.TempDir()
 if _,e:=verify(p,filepath.Join(p,"absent.mp4"),48,24);e==nil{t.Fatal("missing data accepted")}
}
