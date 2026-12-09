// Separate Go-stdlib native source/frame oracle; not copied from Python's code.
// Only pinned original fictional R06 assets, not real identity or anatomy.
package main
import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "flag"
 "fmt"
 "io"
 "os"
 "os/exec"
 "path/filepath"
 "sort"
 "strings"
 "time"
)
const N=48
const SIDE=64
type Pin struct{ Movie,Inventory string }
var pins=map[string]Pin{
 "lumen":{"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817","f5abda5853c9d0a837f87a5c95091ab18e943bb80709ff872963e21b2c5f5fd6"},
 "morrow":{"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af","bcc0c200060dbcd143f3e48b8e3c6025c5b2906277e0d8ff4ca6dd910cc50985"},
}
type Manifest struct{
 Rights string `json:"rights"`
 Actor string `json:"actor"`
 AudioHz int `json:"audio_hz"`
 FPSNum int `json:"fps_num"`
 FPSDen int `json:"fps_den"`
 Frames int `json:"frames"`
 Trace []struct{Sample int `json:"source_sample"`} `json:"source_pose_trace"`
}
type Readback struct{
 Rights string `json:"rights"`
 Actor string `json:"actor"`
 Verdict string `json:"verdict"`
 Observed bool `json:"observed_source_native_bone_mesh"`
}
type Stream struct{
 Codec string `json:"codec_name"`
 Rate string `json:"r_frame_rate"`
 Count string `json:"nb_read_frames"`
 Width int `json:"width"`
 Height int `json:"height"`
}
type Record struct{
 Actor string `json:"actor"`
 SourceFileBytesUnique int `json:"unique_png_file_bytes"`
 SourceRGBUnique int `json:"unique_decoded_source_rgb_frames"`
 Singleton int `json:"singleton_rgb_classes"`
 Ambiguous int `json:"ambiguous_frame_slots"`
 Adjacent int `json:"adjacent_identical_decoded_rgb_pairs"`
 MovieUnique int `json:"distinct_decoded_h264_gray_frames"`
 Aligned int64 `json:"aligned_total_sad"`
 Reverse int64 `json:"reversed_total_sad"`
 Swap int64 `json:"swapped_12_36_total_sad"`
 DuplicateSwap int64 `json:"pixel_identical_source_swap_total_sad"`
 ExactFrameIdentityProven bool `json:"exact_48_frame_identity_proven"`
}
func demand(b bool,code string) error{if !b{return errors.New(code)};return nil}
func hashBytes(raw []byte)string {h:=sha256.Sum256(raw);return hex.EncodeToString(h[:])}
func hashFile(path string)(string,error){
 file,e:=os.Open(path);if e!=nil{return "",e};defer file.Close()
 h:=sha256.New();if _,e=io.Copy(h,file);e!=nil{return "",e}
 return hex.EncodeToString(h.Sum(nil)),nil
}
func execute(argv ...string)([]byte,error){
 ctx,cancel:=context.WithTimeout(context.Background(),80*time.Second);defer cancel()
 cmd:=exec.CommandContext(ctx,argv[0],argv[1:]...)
 raw,e:=cmd.Output();if e!=nil{return nil,fmt.Errorf("COMMAND_FAILED:%s:%w",argv[0],e)}
 return raw,nil
}
func sourceInventory(dir string,pin string)error{
 rows:=[]string{}
 e:=filepath.WalkDir(dir,func(path string,d os.DirEntry,e error)error{
  if e!=nil{return e}
  if d.Type()&os.ModeSymlink!=0{return errors.New("SYMLINK_IN_SOURCE_ARTIFACT")}
  if d.IsDir(){return nil}
  if !d.Type().IsRegular(){return errors.New("NONREGULAR_ARTIFACT")}
  rel,e:=filepath.Rel(dir,path);if e!=nil{return e}
  st,e:=d.Info();if e!=nil{return e}
  sh,e:=hashFile(path);if e!=nil{return e}
  rows=append(rows,fmt.Sprintf("%s\t%d\t%s\n",filepath.ToSlash(rel),st.Size(),sh))
  return nil
 });if e!=nil{return e}
 sort.Strings(rows)
 if len(rows)!=61||hashBytes([]byte(strings.Join(rows,"")))!=pin{return errors.New("SOURCE_INVENTORY_SHA_OR_FILECOUNT_MISMATCH")}
 return nil
}
func split(raw []byte,width int)([][]byte,error){
 if len(raw)!=N*width{return nil,errors.New("UNEXPECTED_FRAME_LENGTH")}
 out:=make([][]byte,N)
 for i:=range out{out[i]=raw[i*width:(i+1)*width]}
 return out,nil
}
func decode(pattern string,film bool,format string)([][]byte,error){
 cmd:=[]string{"ffmpeg","-nostdin","-v","error"}
 if film{cmd=append(cmd,"-i",pattern,"-map","0:v:0")}
 else{cmd=append(cmd,"-framerate","24","-start_number","1","-i",pattern,"-frames:v","48")}
 width:=SIDE*SIDE
 if format=="rgb"{cmd=append(cmd,"-vf","format=rgb24","-pix_fmt","rgb24");width=256*256*3
 } else {cmd=append(cmd,"-vf","scale=64:64:flags=area,format=gray","-pix_fmt","gray")}
 raw,e:=execute(append(cmd,"-f","rawvideo","pipe:1")...);if e!=nil{return nil,e}
 return split(raw,width)
}
func cost(x,y []byte)int64{
 var total int64
 for i,a:=range x {b:=y[i];if a>b{total+=int64(a-b)}else{total+=int64(b-a)}}
 return total
}
func analyze(src,video [][]byte,keys []string)(int64,int64,int64,int64,error){
 dist:=make([][]int64,N)
 for i:=0;i<N;i++{
  dist[i]=make([]int64,N)
  for j:=0;j<N;j++{dist[i][j]=cost(src[i],video[j])}
 }
 var same,reverse int64
 for i:=0;i<N;i++{same+=dist[i][i];reverse+=dist[i][N-1-i]}
 a,b:=11,35
 changed:=same-dist[a][a]-dist[b][b]+dist[a][b]+dist[b][a]
 k:=-1
 for i:=0;i<N-1;i++{if keys[i]==keys[i+1]{k=i;break}}
 if k<0{return 0,0,0,0,errors.New("NO_DUPLICATE_SOURCE_POSITIONS")}
 amb:=same-dist[k][k]-dist[k+1][k+1]+dist[k][k+1]+dist[k+1][k]
 if amb!=same||reverse<=same||changed<=same{return 0,0,0,0,errors.New("NEGATIVE_ORDER_CONTROL_RED")}
 return same,reverse,changed,amb,nil
}
func inspect(root,actor string)(Record,error){
 result:=Record{Actor:actor}
 d:=filepath.Join(root,actor)
 pin:=pins[actor]
 if e:=sourceInventory(d,pin.Inventory);e!=nil{return result,e}
 var m Manifest;var n Readback
 for _,task:=range []struct{path string;dest any}{
  {filepath.Join(d,"r06_native_manifest.json"),&m},
  {filepath.Join(d,"r06_native_readback.json"),&n},
 }{
  raw,e:=os.ReadFile(task.path);if e!=nil{return result,e}
  if e=json.Unmarshal(raw,task.dest);e!=nil{return result,e}
 }
 if e:=demand(m.Rights==n.Rights&&m.Rights=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"&&m.Actor==actor&&n.Actor==actor&&m.Frames==N&&m.FPSNum==24&&m.FPSDen==1&&m.AudioHz==48000&&n.Verdict=="NATIVE_MECHANICAL_PROXY_ONLY"&&n.Observed,"SOURCE_RIGHTS_OR_CLOCK");e!=nil{return result,e}
 if e:=demand(len(m.Trace)==N,"TRACE_LENGTH");e!=nil{return result,e}
 for i,s:=range m.Trace{if s.Sample!=i*2000{return result,errors.New("SAMPLE_CLOCK_MISMATCH")}}
 movie:=filepath.Join(d,"r06_"+actor+"_animation.mp4")
 sh,e:=hashFile(movie);if e!=nil{return result,e}
 if e:=demand(sh==pin.Movie,"H264_SOURCE_SHA256_MISMATCH");e!=nil{return result,e}
 b,e:=execute("ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_entries","stream=codec_name,nb_read_frames,r_frame_rate,width,height","-of","json",movie)
 if e!=nil{return result,e}
 var v struct{Streams []Stream `json:"streams"`}
 if e=json.Unmarshal(b,&v);e!=nil{return result,e}
 if e:=demand(len(v.Streams)==1,"STREAM_COUNT");e!=nil{return result,e}
 s:=v.Streams[0]
 if e:=demand(s.Codec=="h264"&&s.Rate=="24/1"&&s.Count=="48"&&s.Width==256&&s.Height==256,"VIDEO_STRUCTURE");e!=nil{return result,e}
 files:=map[string]bool{}
 for i:=1;i<=N;i++{
  sh,e:=hashFile(filepath.Join(d,"frames",fmt.Sprintf("frame_%03d.png",i)))
  if e!=nil{return result,e};files[sh]=true
 }
 rgb,e:=decode(filepath.Join(d,"frames","frame_%03d.png"),false,"rgb");if e!=nil{return result,e}
 original,e:=decode(filepath.Join(d,"frames","frame_%03d.png"),false,"gray");if e!=nil{return result,e}
 film,e:=decode(movie,true,"gray");if e!=nil{return result,e}
 keys:=make([]string,N);classes:=map[string]int{};mvid:=map[string]bool{}
 for i:=0;i<N;i++{keys[i]=hashBytes(rgb[i]);classes[keys[i]]++;mvid[hashBytes(film[i])]=true}
 result.SourceFileBytesUnique=len(files);result.SourceRGBUnique=len(classes);result.MovieUnique=len(mvid)
 for _,n:=range classes{if n==1{result.Singleton++}}
 result.Ambiguous=N-result.Singleton
 for i:=1;i<N;i++{if keys[i]==keys[i-1]{result.Adjacent++}}
 if e:=demand(result.SourceFileBytesUnique==48&&result.SourceRGBUnique==21&&result.Singleton==14&&result.Adjacent==23,"SOURCE_PIXEL_AMBIGUITY_ORACLE");e!=nil{return result,e}
 result.Aligned,result.Reverse,result.Swap,result.DuplicateSwap,e=analyze(original,film,keys)
 if e!=nil{return result,e}
 result.ExactFrameIdentityProven=false
 return result,nil
}
func main(){
 root:=flag.String("root","","extracted original fictional actor archives")
 flag.Parse()
 if *root==""||flag.NArg()!=0{fmt.Fprintln(os.Stderr,"USAGE -root DIR");os.Exit(2)}
 out:=[]Record{}
 for _,a:=range []string{"lumen","morrow"}{
  r,e:=inspect(*root,a)
  if e!=nil{fmt.Fprintln(os.Stderr,"R06_GO_NATIVE_CORRESPONDENCE_HARD_RED:",a,e);os.Exit(2)}
  out=append(out,r)
 }
 b,e:=json.Marshal(out);if e!=nil{panic(e)}
 fmt.Println("R06_GO_NATIVE_ORIGINAL_CORRESPONDENCE_PASS",string(b))
}
