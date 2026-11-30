// R03 independent original-synthetic analytic contact critic and bounded repair.
package main
import (
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "flag"
 "fmt"
 "io"
 "math"
 "os"
 "strings"
)
const schema="scp.synthetic_face_contact_probe.v0"
const rights="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
type V3 struct{X float64 `json:"x"`;Y float64 `json:"y"`;Z float64 `json:"z"`}
type Probe struct{
 ID string `json:"id"`; Activity string `json:"activity"`
 PartA string `json:"part_a"`;PartB string `json:"part_b"`
 Source string `json:"source"`;Mode string `json:"mode"`
 Sample int64 `json:"sample"`
 A V3 `json:"a"`;B V3 `json:"b"`
 RadiusA float64 `json:"radius_a_m"`;RadiusB float64 `json:"radius_b_m"`
 Tolerance float64 `json:"tolerance_m"`
}
type Packet struct{
 Schema string `json:"schema"`;Rights string `json:"rights"`
 SourceSHA256 string `json:"source_sha256"`
 ClockHz int64 `json:"clock_hz"`;Duration int64 `json:"duration_samples"`
 Probes []Probe `json:"probes"`
}
type Finding struct{ID string `json:"probe_id"`;Code string `json:"code"`;GapM float64 `json:"signed_gap_m"`;Severity string `json:"severity"`}
type Repair struct{ID string `json:"probe_id"`;Action string `json:"action"`;ProposedB V3 `json:"proposed_b"`;MovementM float64 `json:"movement_m"`;Scope string `json:"scope"`}
type Report struct{
 Schema string `json:"schema"`;SourceSHA256 string `json:"source_sha256"`
 InputSHA256 string `json:"input_sha256"`
 Verdict string `json:"verdict"`
 Baseline []Finding `json:"baseline_findings"`
 Repairs []Repair `json:"candidate_repairs"`
 Counterfactual []Finding `json:"counterfactual_findings"`
 CandidateDecision string `json:"candidate_decision"`
}
func finite(f float64)bool{return !math.IsNaN(f)&&!math.IsInf(f,0)}
func vfinite(v V3)bool{return finite(v.X)&&finite(v.Y)&&finite(v.Z)}
func sub(a,b V3)V3{return V3{a.X-b.X,a.Y-b.Y,a.Z-b.Z}}
func add(a,b V3)V3{return V3{a.X+b.X,a.Y+b.Y,a.Z+b.Z}}
func mul(a V3,s float64)V3{return V3{a.X*s,a.Y*s,a.Z*s}}
func norm(v V3)float64{return math.Sqrt(v.X*v.X+v.Y*v.Y+v.Z*v.Z)}
func validate(p Packet)error{
 if p.Schema!=schema||p.Rights!=rights||p.ClockHz!=48000||p.Duration<=0||p.Duration>48000*120{return errors.New("SCHEMA_RIGHTS_CLOCK")}
 if len(p.SourceSHA256)!=64 {return errors.New("SOURCE_HASH")}
 if _,e:=hex.DecodeString(p.SourceSHA256);e!=nil{return errors.New("SOURCE_HASH")}
 if len(p.Probes)==0||len(p.Probes)>128{return errors.New("PROBE_COUNT")}
 seen:=map[string]bool{}
 for _,q:=range p.Probes {
  if len(q.ID)<1||len(q.ID)>64||seen[q.ID]||q.Activity==""||q.PartA==""||q.PartB==""||q.PartA==q.PartB{return errors.New("PROBE_ID_ACTOR")}
  seen[q.ID]=true
  if q.Source!="reference_geometry" {return errors.New("PIXELS_OR_TEXT_CANNOT_PROVE_METRIC_CONTACT")}
  if q.Mode!="touch"&&q.Mode!="avoid" {return errors.New("PROBE_MODE")}
  if q.Sample<0||q.Sample>=p.Duration {return errors.New("SAMPLE_RANGE")}
  if !vfinite(q.A)||!vfinite(q.B)||!finite(q.RadiusA)||!finite(q.RadiusB)||!finite(q.Tolerance)||q.RadiusA<=0||q.RadiusB<=0||q.RadiusA>1||q.RadiusB>1||q.Tolerance<=0||q.Tolerance>.02{return errors.New("CONTACT_UNITS_OR_NUMERIC")}
 }
 return nil
}
// uniqueJSONKeys is a source-safety guard; Go's decoder otherwise allows
// later duplicate keys to shadow rights/clock/contact annotations.
func uniqueJSONKeys(raw []byte) error {
 d:=json.NewDecoder(strings.NewReader(string(raw)))
 var walk func(int)error
 walk=func(depth int)error {
  if depth>64 {return errors.New("JSON_NESTING_BUDGET")}
  t,e:=d.Token();if e!=nil{return e}
  delimiter,ok:=t.(json.Delim)
  if !ok{return nil}
  switch delimiter {
  case '{':
   seen:=map[string]bool{}
   for d.More(){
    k,e:=d.Token();if e!=nil{return e}
    key,ok:=k.(string);if !ok {return errors.New("BAD_JSON_OBJECT_KEY")}
    if seen[key] {return errors.New("DUPLICATE_JSON_KEY")}
    seen[key]=true
    if e=walk(depth+1);e!=nil{return e}
   }
   _,e=d.Token();return e
  case '[':
   for d.More(){if e:=walk(depth+1);e!=nil{return e}}
   _,e:=d.Token();return e
  default:return errors.New("BAD_JSON_DELIMITER")
  }
 }
 if e:=walk(0);e!=nil {return e}
 if _,e:=d.Token();e!=io.EOF{return errors.New("TRAILING_JSON")}
 return nil
}

func parse(raw []byte)(Packet,error){
 var p Packet
 if len(raw)>1024*1024 {return p,errors.New("INPUT_TOO_LARGE")}
 if e:=uniqueJSONKeys(raw);e!=nil{return p,e}
 dec:=json.NewDecoder(strings.NewReader(string(raw)));dec.DisallowUnknownFields()
 if e:=dec.Decode(&p);e!=nil{return p,e}
 var v any;if e:=dec.Decode(&v);e!=io.EOF{return p,errors.New("TRAILING_JSON")}
 return p,validate(p)
}
func gap(q Probe)float64{return norm(sub(q.B,q.A))-(q.RadiusA+q.RadiusB)}
func assess(p Packet)[]Finding {
 out:=[]Finding{}
 for _,q:=range p.Probes {
  g:=gap(q);code:=""
  if q.Mode=="touch" {
   if g>q.Tolerance {code="EXPECTED_CONTACT_GAP"}
   if g< -q.Tolerance {code="CONTACT_PENETRATION"}
  }else if g < -q.Tolerance {code="UNEXPECTED_PENETRATION"}
  if code!="" {out=append(out,Finding{q.ID,code,g,"HARD_RED"})}
 }
 return out
}
func candidate(q Probe)(Repair,bool){
 if q.Mode!="touch"||math.Abs(gap(q))<=q.Tolerance{return Repair{},false}
 d:=sub(q.B,q.A);l:=norm(d)
 if l<1e-9||!finite(l){return Repair{},false}
 r:=q.RadiusA+q.RadiusB
 proposed:=add(q.A,mul(d,r/l))
 change:=norm(sub(proposed,q.B))
 if change>.03{return Repair{},false}
 return Repair{q.ID,"PROJECT_TO_ANALYTIC_CONTACT_SHELL",proposed,change,"SINGLE_PROBE_ONLY_OTHER_CONTACTS_UNCHECKED"},true
}
func evaluate(p Packet,raw []byte)Report {
 hash:=sha256.Sum256(raw)
 result:=Report{Schema:"scp.synthetic_face_contact_critic.v0",SourceSHA256:p.SourceSHA256,InputSHA256:hex.EncodeToString(hash[:]),Baseline:assess(p),Repairs:[]Repair{},Counterfactual:[]Finding{},Verdict:"SOURCE_ONLY_MECHANICAL_UNRESOLVED",CandidateDecision:"NOT_ACCEPTED_OTHER_CONTACTS_UNCHECKED"}
 if len(result.Baseline)>0 {result.Verdict="HARD_RED"}
 copyP:=p;copyP.Probes=append([]Probe(nil),p.Probes...)
 for i,q:=range copyP.Probes {
  r,ok:=candidate(q);if ok {copyP.Probes[i].B=r.ProposedB;result.Repairs=append(result.Repairs,r)}
 }
 result.Counterfactual=assess(copyP)
 return result
}
func main(){
 input:=flag.String("in","","source-only contact fixture")
 output:=flag.String("out","","new result JSON path")
 flag.Parse()
 if *input==""||*output==""||*input==*output {fmt.Fprintln(os.Stderr,"usage: go run . -in original.json -out NEW.json");os.Exit(2)}
 raw,e:=os.ReadFile(*input);if e!=nil||len(raw)>1024*1024 {fmt.Fprintln(os.Stderr,"READ_BOUNDARY");os.Exit(1)}
 p,e:=parse(raw);if e!=nil {fmt.Fprintln(os.Stderr,"INVALID_SOURCE",e);os.Exit(1)}
 r:=evaluate(p,raw)
 b,e:=json.MarshalIndent(r,"","  ");if e!=nil{panic(e)}
 f,e:=os.OpenFile(*output,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600);if e!=nil{fmt.Fprintln(os.Stderr,e);os.Exit(1)}
 defer f.Close()
 if _,e=f.Write(append(b,byte(10)));e!=nil{panic(e)}
 fmt.Println("R03_CRITIC_REPAIR_CANDIDATE",r.Verdict,"failed",len(r.Baseline),"proposals",len(r.Repairs),"residual",len(r.Counterfactual))
}
