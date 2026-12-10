// Original synthetic 3-actor marker fixture emitter, not a sound mixer.
package main
import("flag";"fmt";"os";"example.invalid/vocal-sourceadapter-research/scenecritic")
func main(){out:=flag.String("out","","new directory for original public synthetic WAVs and manifest");flag.Parse();if *out==""||flag.NArg()!=0{fmt.Fprintln(os.Stderr,"usage: -out NEW_DIR");os.Exit(4)};if err:=scenecritic.Emit(*out);err!=nil{fmt.Fprintln(os.Stderr,"MOCK_FIXTURE_REJECTED:",err);os.Exit(4)}}
