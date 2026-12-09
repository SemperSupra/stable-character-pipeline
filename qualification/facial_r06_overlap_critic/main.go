// R06 source-neutral concurrent performance constraints. Synthetic plans only.
// This does not claim natural human reflex physiology or perceptual validation.
package main
import (
  "crypto/sha256"
  "encoding/hex"
  "encoding/json"
  "errors"
  "flag"
  "fmt"
  "io"
  "os"
  "sort"
  "strings"
)
const schema="scp.r06.activity_observations.v0"
const scope="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
const hz int64=48000
type Event struct {
  ID string `json:"id"`
  Label string `json:"label"`
  Start int64 `json:"start_sample"`
  End int64 `json:"end_sample"`
  Origin string `json:"origin"`
}
type Evidence struct{
  ID string `json:"id"`
  EventID string `json:"event_id"`
  Modality string `json:"modality"`
  Origin string `json:"origin"`
  Role string `json:"role"`
  Sample int64 `json:"sample"`
}
type Constraint struct{
  ID string `json:"id"`
  Kind string `json:"kind"`
  A string `json:"a"`
  B string `json:"b,omitempty"`
  Reason string `json:"reason"`
}
type Packet struct{
  Schema string `json:"schema"`
  Rights string `json:"rights"`
  SourceSHA256 string `json:"source_sha256"`
  Actor string `json:"actor"`
  AudioHz int64 `json:"audio_hz"`
  DurationSamples int64 `json:"duration_samples"`
  Events []Event `json:"events"`
  Evidence []Evidence `json:"evidence"`
  Constraints []Constraint `json:"constraints"`
}
type Finding struct {
  ID string `json:"constraint_id"`
  Code string `json:"code"`
  Severity string `json:"severity"`
  IntervalStart int64 `json:"interval_start_sample,omitempty"`
  IntervalEnd int64 `json:"interval_end_sample,omitempty"`
  EvidenceIDs []string `json:"evidence_ids"`
}
type ProposedEdit struct{
  ConstraintID string `json:"constraint_id"`
  EventID string `json:"event_id"`
  ProposedStart int64 `json:"proposed_start_sample"`
  ProposedEnd int64 `json:"proposed_end_sample"`
  Status string `json:"status"`
}
type Report struct{
  Schema string `json:"schema"`
  SourceSHA256 string `json:"source_sha256"`
  InputSHA256 string `json:"input_sha256"`
  Verdict string `json:"verdict"`
  OverlapPairs int `json:"overlap_pairs"`
  Findings []Finding `json:"findings"`
  ProposedEdits []ProposedEdit `json:"proposed_edits"`
  UnsupportedClaims []string `json:"unsupported_claims"`
}
func idok(s string)bool{
 if len(s)<1||len(s)>64{return false}
 for _,r:=range s{if !((r>='a'&&r<='z')||(r>='0'&&r<='9')||r=='_'){return false}}
 return true
}
// Recursive strict JSON key scan: this rejects shadowing rights, event ids, or times.
func strictJSON(raw []byte)error{
 if len(raw)>1<<20{return errors.New("INPUT_TOO_LARGE")}
 d:=json.NewDecoder(strings.NewReader(string(raw)))
 var visit func(int)error
 visit=func(depth int)error{
  if depth>40{return errors.New("DEPTH_LIMIT")}
  tok,err:=d.Token();if err!=nil{return err}
  delim,ok:=tok.(json.Delim)
  if !ok{return nil}
  switch delim{
  case '{':
   seen:=map[string]bool{}
   for d.More(){
    x,err:=d.Token();if err!=nil{return err}
    k,ok:=x.(string);if !ok{return errors.New("BAD_KEY")}
    if seen[k]{return errors.New("DUPLICATE_JSON_KEY")}
    seen[k]=true
    if err:=visit(depth+1);err!=nil{return err}
   }
   _,err:=d.Token();return err
  case '[':
   for d.More(){if err:=visit(depth+1);err!=nil{return err}}
   _,err:=d.Token();return err
  default:return errors.New("BAD_DELIMITER")
  }
 }
 if err:=visit(0);err!=nil{return err}
 if _,err:=d.Token();err!=io.EOF{return errors.New("TRAILING_JSON")}
 return nil
}
func parse(raw []byte)(Packet,error){
 var p Packet
 if err:=strictJSON(raw);err!=nil{return p,err}
 d:=json.NewDecoder(strings.NewReader(string(raw)));d.DisallowUnknownFields()
 if err:=d.Decode(&p);err!=nil{return p,err}
 var extra any
 if err:=d.Decode(&extra);err!=io.EOF{return p,errors.New("TRAILING_JSON")}
 return p,validate(p)
}
func validate(p Packet)error{
 if p.Schema!=schema||p.Rights!=scope||p.AudioHz!=hz||!idok(p.Actor)||p.DurationSamples<=0||p.DurationSamples>hz*120{return errors.New("SOURCE_RIGHTS_OR_CLOCK")}
 if len(p.SourceSHA256)!=64{return errors.New("SOURCE_HASH")}
 if _,err:=hex.DecodeString(p.SourceSHA256);err!=nil{return errors.New("SOURCE_HASH")}
 if len(p.Events)<1||len(p.Events)>128||len(p.Evidence)>256||len(p.Constraints)>256{return errors.New("BOUNDED_CARDINALITY")}
 events:=map[string]Event{}
 for _,e:=range p.Events{
  if !idok(e.ID)||!idok(e.Label)||e.Start<0||e.Start>=e.End||e.End>p.DurationSamples{return errors.New("EVENT_ID_LABEL_OR_INTERVAL")}
  if _,ok:=events[e.ID];ok{return errors.New("DUPLICATE_EVENT_ID")}
  if e.Origin!="intent"&&e.Origin!="source_annotated"&&e.Origin!="inferred"{return errors.New("EVENT_ORIGIN")}
  events[e.ID]=e
 }
 used:=map[string]bool{}
 for _,e:=range p.Evidence{
  if !idok(e.ID)||used[e.ID]{return errors.New("EVIDENCE_ID")}
  used[e.ID]=true
  bound,ok:=events[e.EventID];if !ok{return errors.New("EVIDENCE_UNBOUND_EVENT")}
  if e.Sample<0||e.Sample>p.DurationSamples{return errors.New("EVIDENCE_CLOCK")}
  switch e.Modality{case "image","video","audio","text":default:return errors.New("EVIDENCE_MODALITY")}
  switch e.Origin{case "source_annotated","inferred","intent":default:return errors.New("EVIDENCE_ORIGIN")}
  switch e.Role{case "instant","interval_start","interval_end","descriptor":default:return errors.New("EVIDENCE_ROLE")}
  if e.Modality=="text"&&(e.Origin!="intent"||e.Role!="descriptor"||e.Sample!=0){return errors.New("TEXT_NOT_OBSERVED_MOTION")}
  if e.Modality=="image"&&e.Role!="instant"{return errors.New("STILL_IMAGE_NO_INTERVAL_BOUNDARY")}
  if e.Modality!="text"&&e.Origin=="intent"{return errors.New("MEDIA_NOT_INTENT")}
  // R06 SOURCE-ANNOTATION BINDING: all non-text evidence must stay within its
  // named event. Event ranges are [Start,End), while interval_end may equal
  // End as an exclusive boundary. No uncertainty field exists in this v0.
  if e.Modality!="text"{
   switch e.Role{
   case "instant":
    if e.Sample<bound.Start||e.Sample>=bound.End{return errors.New("INSTANT_OUTSIDE_EVENT")}
   case "interval_start":
    if e.Sample!=bound.Start{return errors.New("BOUNDARY_START_NOT_EVENT_START")}
   case "interval_end":
    if e.Sample!=bound.End{return errors.New("BOUNDARY_END_NOT_EVENT_END")}
   default:return errors.New("MEDIA_DESCRIPTOR_NOT_TIMED_EVIDENCE")
   }
  }
 }
 seen:=map[string]bool{}
 for _,c:=range p.Constraints{
  if !idok(c.ID)||seen[c.ID]||c.Reason==""||len(c.Reason)>150{return errors.New("CONSTRAINT_ID_OR_REASON")}
  seen[c.ID]=true
  if _,ok:=events[c.A];!ok{return errors.New("CONSTRAINT_UNBOUND_A")}
  if c.Kind!="mutex"&&c.Kind!="before"&&c.Kind!="direct_support"{return errors.New("CONSTRAINT_KIND")}
  if c.Kind!="direct_support" {if c.A==c.B{return errors.New("SELF_CONSTRAINT")};if _,ok:=events[c.B];!ok{return errors.New("CONSTRAINT_UNBOUND_B")}}
  if c.Kind=="direct_support"&&c.B!=""{return errors.New("DIRECT_SUPPORT_SINGLE_EVENT")}
 }
 return nil
}
func intersect(a,b Event)(int64,int64,bool){
 s:=a.Start;if b.Start>s{s=b.Start}
 e:=a.End;if b.End<e{e=b.End}
 return s,e,s<e
}
func evaluate(p Packet,raw []byte)Report{
 digest:=sha256.Sum256(raw)
 result:=Report{
  Schema:"scp.r06.concurrency_critic_receipt.v0",
  SourceSHA256:p.SourceSHA256,
  InputSHA256:hex.EncodeToString(digest[:]),
  Verdict:"SOURCE_ONLY_UNRESOLVED",
  Findings:[]Finding{},ProposedEdits:[]ProposedEdit{},
  UnsupportedClaims:[]string{"NO_REAL_ANATOMY_OR_NEUROPHYSIOLOGY","NO_REAL_VIDEO_AUDIO_PERCEPTION","NO_AUTOMATED_ACTIVITY_APPROVAL","NO_CPE_CONCEPT_PROMOTION"},
 }
 byID:=map[string]Event{}
 for _,e:=range p.Events{byID[e.ID]=e}
 for i,a:=range p.Events{for _,b:=range p.Events[i+1:]{if _,_,ok:=intersect(a,b);ok{result.OverlapPairs++}}}
 red:=false
 for _,c:=range p.Constraints{
  a:=byID[c.A];b:=byID[c.B]
  ids:=[]string{}
  for _,e:=range p.Evidence{if e.EventID==c.A||e.EventID==c.B&&c.Kind!="direct_support"{ids=append(ids,e.ID)}}
  sort.Strings(ids)
  switch c.Kind{
  case "mutex":
   s,e,hit:=intersect(a,b)
   if hit{
    result.Findings=append(result.Findings,Finding{c.ID,"MUTEX_OVERLAP","HARD_RED",s,e,ids});red=true
    // Only a candidate, never adopted. Cannot validate side effects of a shift.
    delta:=a.End-b.Start;if delta>0&&delta<=hz/2 && b.End+delta<=p.DurationSamples{
      result.ProposedEdits=append(result.ProposedEdits,ProposedEdit{c.ID,b.ID,b.Start+delta,b.End+delta,"UNTESTED_OTHER_CONSTRAINTS_UNKNOWN"})
    }
   }
  case "before":
   if a.End>b.Start{result.Findings=append(result.Findings,Finding{c.ID,"ORDER_VIOLATION","HARD_RED",b.Start,a.End,ids});red=true}
  case "direct_support":
   // All inputs remain authored/inferred synthetic source labels, not measured physiology.
   result.Findings=append(result.Findings,Finding{c.ID,"NO_QUALIFIED_DIRECT_PHYSICAL_EVIDENCE","UNKNOWN",0,0,ids})
  }
 }
 if red{result.Verdict="HARD_RED"}
 return result
}
func main(){
 in:=flag.String("in","","original synthetic source packet")
 out:=flag.String("out","","new JSON critique output")
 flag.Parse()
 if *in==""||*out==""||*in==*out{fmt.Fprintln(os.Stderr,"USAGE: -in SOURCE.json -out NEW.json");os.Exit(2)}
 f,err:=os.Open(*in);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 defer f.Close()
 raw,err:=io.ReadAll(io.LimitReader(f,(1<<20)+1))
 if err!=nil||len(raw)>1<<20{fmt.Fprintln(os.Stderr,"INPUT_READ_BUDGET");os.Exit(1)}
 p,err:=parse(raw);if err!=nil{fmt.Fprintln(os.Stderr,"INVALID_SOURCE",err);os.Exit(1)}
 r:=evaluate(p,raw)
 bytes,err:=json.MarshalIndent(r,"","  ");if err!=nil{panic(err)}
 dest,err:=os.OpenFile(*out,os.O_CREATE|os.O_EXCL|os.O_WRONLY,0600);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 defer dest.Close();if _,err=dest.Write(append(bytes,'\n'));err!=nil{panic(err)}
 fmt.Println("R06_SOURCE_ONLY_CONCURRENT_CRITIC",r.Verdict,"overlapping_pairs",r.OverlapPairs,"findings",len(r.Findings),"proposals",len(r.ProposedEdits))
}
