// Independent, source-only, deterministic video/source timeline custody experiment.
// Exact FFmpeg re-encode oracle, NOT a perceptual validator.
package main

import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "flag"
 "fmt"
 "image/png"
 "io"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
 "time"
)

const scope = "ORIGINAL_SYNTHETIC_MEDIA_TIMING_ONLY"
type Receipt struct {
 Schema string `json:"schema"`
 Scope string `json:"scope"`
 Verdict string `json:"verdict"`
 Reason string `json:"reason"`
 SourceTimelineSHA256 string `json:"source_timeline_sha256"`
 ReceivedVideoSHA256 string `json:"received_video_sha256"`
 ReencodedVideoSHA256 string `json:"reencoded_video_sha256"`
 FFmpegVersion string `json:"ffmpeg_version"`
 Frames int `json:"frames"`
 FPS int `json:"fps"`
 Width int `json:"width"`
 Height int `json:"height"`
 ExactEncoderContract string `json:"exact_encoder_contract"`
 Limitations []string `json:"limitations"`
}

func shaFile(p string) (string,error) {
 f,e:=os.Open(p); if e!=nil{return "",e}; defer f.Close()
 h:=sha256.New(); if _,e=io.Copy(h,f);e!=nil{return "",e}
 return hex.EncodeToString(h.Sum(nil)),nil
}

func encode(ctx context.Context,frames,out string,count,fps int) error {
 args:=[]string{"-nostdin","-v","error","-y","-framerate",fmt.Sprint(fps),"-start_number","1","-i",filepath.Join(frames,"frame_%03d.png"),"-frames:v",fmt.Sprint(count),"-c:v","libx264","-preset","veryfast","-crf","27","-pix_fmt","yuv420p","-threads","1",out}
 cmd:=exec.CommandContext(ctx,"ffmpeg",args...)
 buf,e:=cmd.CombinedOutput();if e!=nil{return fmt.Errorf("ffmpeg encoder: %w %s",e,string(buf))}
 return nil
}
func ffmpegVersion(ctx context.Context)(string,error){
 out,e:=exec.CommandContext(ctx,"ffmpeg","-version").Output();if e!=nil{return "",e}
 return strings.SplitN(string(out),"\n",2)[0],nil
}
func timeline(frames string,count int)(string,int,int,error) {
 if count<=0||count>120{return "",0,0,errors.New("frame budget exceeded")}
 entries,e:=os.ReadDir(frames);if e!=nil{return "",0,0,e}
 if len(entries)!=count {return "",0,0,fmt.Errorf("expected exactly %d PNG files; observed %d",count,len(entries))}
 whole:=sha256.New();width,height:=0,0
 for n:=1;n<=count;n++ {
  f:=filepath.Join(frames,fmt.Sprintf("frame_%03d.png",n))
  st,e:=os.Lstat(f);if e!=nil{return "",0,0,e}
  if !st.Mode().IsRegular()||st.Size()<32||st.Size()>16<<20{return "",0,0,errors.New("invalid frame file/symlink")}
  fd,e:=os.Open(f);if e!=nil{return "",0,0,e}
  cfg,e:=png.DecodeConfig(fd);fd.Close();if e!=nil{return "",0,0,e}
  if width==0{width,height=cfg.Width,cfg.Height}
  if cfg.Width!=width||cfg.Height!=height||width<16||height<16||width>2048||height>2048 {return "",0,0,errors.New("frame dimensions mismatch")}
  digest,e:=shaFile(f);if e!=nil{return "",0,0,e}
  fmt.Fprintf(whole,"%04d:%s\n",n,digest)
 }
 return hex.EncodeToString(whole.Sum(nil)),width,height,nil
}
func verify(frames,video string,count,fps int)(Receipt,error){
 r:=Receipt{Schema:"scp.r06.media_temporal_custody.v0",Scope:scope,Verdict:"UNKNOWN",Reason:"NO_EXECUTION",Frames:count,FPS:fps,
  ExactEncoderContract:"ffmpeg -framerate FPS -start_number 1 -i frame_%03d.png -frames:v COUNT -c:v libx264 -preset veryfast -crf 27 -pix_fmt yuv420p -threads 1",
  Limitations:[]string{"NO_NATIVE_R06_SOURCE_ACCEPTANCE","NO_BLENDER_FRAME_EQUIVALENCE","NO_REAL_MEDIA_OR_PRIVACY_APPROVAL","NO_ANATOMY_OR_PERCEPTUAL_VALIDATION","DIFFERENT_ENCODER_RUNTIME_IS_UNKNOWN_NOT_TAMPER_PROOF"}}
 if fps<=0||fps>120{r.Reason="INVALID_FPS";return r,errors.New(r.Reason)}
 var err error
 r.SourceTimelineSHA256,r.Width,r.Height,err=timeline(frames,count)
 if err!=nil{r.Reason="INVALID_SOURCE_FRAME_SEQUENCE";return r,err}
 r.ReceivedVideoSHA256,err=shaFile(video)
 if err!=nil{r.Reason="MISSING_VIDEO";return r,err}
 ctx,cancel:=context.WithTimeout(context.Background(),90*time.Second);defer cancel()
 r.FFmpegVersion,err=ffmpegVersion(ctx)
 if err!=nil{r.Reason="ENCODER_UNAVAILABLE";return r,err}
 temp,err:=os.MkdirTemp("","r06-media-timing-*")
 if err!=nil{r.Reason="TEMP_FAILURE";return r,err}
 defer os.RemoveAll(temp)
 expected:=filepath.Join(temp,"expected.mp4")
 if err=encode(ctx,frames,expected,count,fps);err!=nil{r.Reason="ENCODER_FAILURE";return r,err}
 r.ReencodedVideoSHA256,err=shaFile(expected)
 if err!=nil{r.Reason="ENCODER_OUTPUT_FAILURE";return r,err}
 if r.ReceivedVideoSHA256!=r.ReencodedVideoSHA256{
    r.Reason="VIDEO_SOURCE_TIMELINE_OR_ENCODER_ENVIRONMENT_MISMATCH";r.Verdict="HARD_RED_OR_UNKNOWN_ENVIRONMENT"
    return r,nil
 }
 r.Reason="EXACT_DETERMINISTIC_REENCODE_MATCH";r.Verdict="PASS_NARROW_SOURCE_TIMELINE"
 return r,nil
}
func main(){
 source:=flag.String("frames","","directory of ordered frame_NNN.png files")
 video:=flag.String("video","","candidate encoded video")
 count:=flag.Int("count",48,"expected source frames")
 fps:=flag.Int("fps",24,"source frame rate")
 flag.Parse()
 if *source==""||*video==""||flag.NArg()!=0{fmt.Fprintln(os.Stderr,"USAGE -frames DIR -video MP4 [-count 48 -fps 24]");os.Exit(2)}
 r,err:=verify(*source,*video,*count,*fps)
 enc:=json.NewEncoder(os.Stdout);enc.SetEscapeHTML(false)
 if e:=enc.Encode(r);e!=nil{fmt.Fprintln(os.Stderr,e);os.Exit(2)}
 if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 if r.Verdict!="PASS_NARROW_SOURCE_TIMELINE"{os.Exit(1)}
}
