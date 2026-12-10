// Independent, original-synthetic post-render observer. Does not mix audio.
package main
import("bytes";"encoding/json";"errors";"flag";"fmt";"io";"os";"path/filepath";"example.invalid/vocal-sourceadapter-research/scenecritic")
func readBounded(path string,n int64)([]byte,error){f,err:=os.Open(path);if err!=nil{return nil,err};defer f.Close();st,err:=f.Stat();if err!=nil{return nil,err};if !st.Mode().IsRegular()||st.Size()<44||st.Size()>n{return nil,errors.New("nonregular/oversize source")};b,err:=io.ReadAll(io.LimitReader(f,n+1));if err!=nil{return nil,err};if int64(len(b))>n{return nil,errors.New("input exceeded cap")};return b,nil}
func run()error{
 spec:=flag.String("expected","","externally frozen original source/actor impulse expectations")
 wav:=flag.String("wav","","actual native Go scene-mixed PCM16 WAV")
 sources:=flag.String("sources","","source original pulse WAV directory")
 flag.Parse();if *spec==""||*wav==""||*sources==""||flag.NArg()!=0{return errors.New("usage: scenecritic -expected FROZEN_JSON -sources WAV_DIR -wav MIXED_PCM")}
 raw,err:=readBounded(*spec,8192);if err!=nil{return err};var s scenecritic.Expectation
 decoder:=json.NewDecoder(bytes.NewReader(raw));decoder.DisallowUnknownFields();if err=decoder.Decode(&s);err!=nil{return err};var trailing any;if err=decoder.Decode(&trailing);err!=io.EOF{return errors.New("trailing JSON")}
 assets:=make(map[string][]byte,len(s.Markers))
 for _,m:=range s.Markers{
  if m.ActorID==""||filepath.Base(m.ActorID)!=m.ActorID||m.ActorID=="."||m.ActorID==".."{return errors.New("invalid actor asset id")}
  b,err:=readBounded(filepath.Join(*sources,m.ActorID+".wav"),4_000_044);if err!=nil{return err};assets[m.ActorID]=b
 }
 final,err:=readBounded(*wav,4_000_044);if err!=nil{return err}
 r,err:=scenecritic.Observe(s,assets,final);if err!=nil{return err};return json.NewEncoder(os.Stdout).Encode(r)
}
func main(){if err:=run();err!=nil{fmt.Fprintln(os.Stderr,"MIX_OBSERVER_REJECTED:",err);os.Exit(4)}}
