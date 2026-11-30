// Facial Performance R02: source-only multimodal activity evidence experiment.
// This is NOT real media perception, physiological validation, or autonomous learning.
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
 "sort"
 "strings"
)
const schema = "scp.face_activity_evidence.v0"
const rights = "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
const rate int64 = 48000

type Phase struct { ID string `json:"id"`; After string `json:"after,omitempty"` }
type Observation struct {
 ID string `json:"id"`
 Phase string `json:"phase"`
 Modality string `json:"modality"`
 Origin string `json:"origin"`
 Anchor string `json:"anchor"`
 Sample int64 `json:"sample"`
 ResolutionSamples int64 `json:"resolution_samples"`
 Confidence float64 `json:"confidence"`
}
type Packet struct {
 Schema string `json:"schema"`
 Rights string `json:"rights"`
 SourceSHA256 string `json:"source_sha256"`
 Actor string `json:"actor"`
 Activity string `json:"activity"`
 AudioHz int64 `json:"audio_hz"`
 DurationSamples int64 `json:"duration_samples"`
 Phases []Phase `json:"phases"`
 Observations []Observation `json:"observations"`
}
type Estimate struct {
 Phase string `json:"phase"`
 Start *int64 `json:"start_sample"`
 End *int64 `json:"end_sample"`
 Status string `json:"status"`
 EvidenceIDs []string `json:"evidence_ids"`
}
type Finding struct { Phase string `json:"phase"`; Code string `json:"code"`; Severity string `json:"severity"`; Action string `json:"action"` }
type Report struct {
 Schema string `json:"schema"`
 SourceSHA256 string `json:"source_sha256"`
 InputSHA256 string `json:"input_sha256"`
 Activity string `json:"activity"`
 AudioHz int64 `json:"audio_hz"`
 PhaseEstimates []Estimate `json:"phase_estimates"`
 Findings []Finding `json:"findings"`
 Verdict string `json:"verdict"`
}

func identified(s string) bool {
 if len(s)<1 || len(s)>64 || !(s[0]>='a' && s[0]<='z') {return false}
 for _,ch:=range s {if !((ch>='a' && ch<='z')||(ch>='0' && ch<='9')||ch=='_') {return false}}
 return true
}
func validate(p Packet) error {
 if p.Schema!=schema || p.Rights!=rights || len(p.SourceSHA256)!=64 {return errors.New("SCHEMA_RIGHTS_OR_SOURCE")}
 if _,err:=hex.DecodeString(p.SourceSHA256);err!=nil {return errors.New("SOURCE_DIGEST")}
 if !identified(p.Actor)||!identified(p.Activity)||p.AudioHz!=rate||p.DurationSamples<=0||p.DurationSamples>rate*120 {return errors.New("ACTOR_ACTIVITY_OR_CLOCK")}
 if len(p.Phases)==0||len(p.Phases)>64||len(p.Observations)>1024 {return errors.New("BOUNDED_CARDINALITY")}
 seen:=map[string]bool{}
 for _,ph:=range p.Phases {
  if !identified(ph.ID)||seen[ph.ID] {return errors.New("DUPLICATE_OR_BAD_PHASE")}
  if ph.After!=""&&!seen[ph.After] {return errors.New("PHASE_DAG_ORDER")}
  seen[ph.ID]=true
 }
 ids:=map[string]bool{}
 for _,o:=range p.Observations {
  if !identified(o.ID)||ids[o.ID]||!seen[o.Phase] {return errors.New("OBSERVATION_ID_OR_PHASE")}
  ids[o.ID]=true
  if o.Sample<0||o.Sample>p.DurationSamples||o.ResolutionSamples<0||o.ResolutionSamples>rate*2||math.IsNaN(o.Confidence)||math.IsInf(o.Confidence,0)||o.Confidence<=0||o.Confidence>1 {return errors.New("OBSERVATION_CLOCK_OR_CONFIDENCE")}
  switch o.Modality {case "image","video","audio","text":default:return errors.New("OBSERVATION_MODALITY")}
  switch o.Origin {case "source_annotated","inferred","intent":default:return errors.New("OBSERVATION_ORIGIN")}
  switch o.Anchor {case "start","end","inside","none":default:return errors.New("OBSERVATION_ANCHOR")}
  if o.Modality=="text" {if o.Origin!="intent"||o.Anchor!="none"||o.Sample!=0 {return errors.New("TEXT_IS_NOT_OBSERVED_MOTION")}} else if o.Origin=="intent"||o.Anchor=="none" {return errors.New("MEDIA_REQUIRES_OBSERVATION")}
  if o.Modality=="image"&&o.Anchor!="inside" {return errors.New("STILL_IMAGE_HAS_NO_EVENT_BOUNDARY")}
 }
 return nil
}
// rejectDuplicateKeys prevents later JSON properties from shadowing provenance.
func rejectDuplicateKeys(data []byte) error {
 if len(data)>1024*1024 {return errors.New("INPUT_SIZE_BUDGET")}
 d:=json.NewDecoder(strings.NewReader(string(data)))
 var readValue func(int)error
 readValue=func(depth int)error{
  if depth>64 {return errors.New("JSON_DEPTH_BUDGET")}
  token,err:=d.Token();if err!=nil {return err}
  delim,ok:=token.(json.Delim);if !ok {return nil}
  switch delim {
  case '{':
   keys:=map[string]bool{}
   for d.More() {
    t,err:=d.Token();if err!=nil {return err}
    key,ok:=t.(string);if !ok {return errors.New("JSON_OBJECT_KEY")}
    if keys[key] {return errors.New("DUPLICATE_JSON_KEY")}
    keys[key]=true
    if err:=readValue(depth+1);err!=nil {return err}
   }
   _,err:=d.Token();return err
  case '[':
   for d.More() {if err:=readValue(depth+1);err!=nil {return err}}
   _,err:=d.Token();return err
  default:return errors.New("JSON_DELIMITER")
  }
 }
 if err:=readValue(0);err!=nil {return err}
 if _,err:=d.Token();err!=io.EOF {return errors.New("TRAILING_JSON")}
 return nil
}

func parse(data []byte)(Packet,error){
 if err:=rejectDuplicateKeys(data);err!=nil {return Packet{},err}
 var p Packet
 d:=json.NewDecoder(strings.NewReader(string(data)));d.DisallowUnknownFields()
 if err:=d.Decode(&p);err!=nil {return p,err}
 var trailing any
 if err:=d.Decode(&trailing);err!=io.EOF {return p,errors.New("TRAILING_JSON")}
 return p,validate(p)
}
func pick(observations []Observation)*int64 {
 if len(observations)==0 {return nil}
 sort.Slice(observations,func(i,j int)bool{return observations[i].Sample<observations[j].Sample})
 var total float64
 for _,o:=range observations {total+=o.Confidence/float64(1+o.ResolutionSamples)}
 var sum float64
 for _,o:=range observations {
  sum+=o.Confidence/float64(1+o.ResolutionSamples)
  if sum>=total/2 {n:=o.Sample;return &n}
 }
 n:=observations[len(observations)-1].Sample;return &n
}
func reconstruct(p Packet,raw []byte)Report{
 input:=sha256.Sum256(raw)
 out:=Report{Schema:"scp.face_activity_reconstruction.v0",SourceSHA256:p.SourceSHA256,InputSHA256:hex.EncodeToString(input[:]),Activity:p.Activity,AudioHz:rate,PhaseEstimates:[]Estimate{},Findings:[]Finding{},Verdict:"SOURCE_ONLY_UNRESOLVED"}
 results:=map[string]Estimate{}
 anyHard:=false
 for _,ph:=range p.Phases {
  var directStart,directEnd,allStart,allEnd []Observation
  ids:=[]string{}
  var inside []Observation
  for _,o:=range p.Observations {
   if o.Phase!=ph.ID {continue};ids=append(ids,o.ID)
   switch o.Anchor {
   case "start":allStart=append(allStart,o);if o.Origin=="source_annotated" {directStart=append(directStart,o)}
   case "end":allEnd=append(allEnd,o);if o.Origin=="source_annotated" {directEnd=append(directEnd,o)}
   case "inside":inside=append(inside,o)
   }
  }
  sort.Strings(ids)
  for _,signals:=range [][]Observation{directStart,directEnd} {
   for i:=0;i<len(signals);i++ {
    for j:=i+1;j<len(signals);j++ {
     a,b:=signals[i],signals[j]
     delta:=a.Sample-b.Sample;if delta<0 {delta=-delta}
     if delta>a.ResolutionSamples+b.ResolutionSamples {
      out.Findings=append(out.Findings,Finding{ph.ID,"DIRECT_BOUNDARY_DISAGREEMENT","HARD_RED","REANNOTATE_WITH_INDEPENDENT_CROSS_VIEW_EVIDENCE"})
      anyHard=true
     }
    }
   }
  }
  e:=Estimate{Phase:ph.ID,Status:"UNKNOWN",EvidenceIDs:ids}
  if len(directStart)>0&&len(directEnd)>0 {e.Start=pick(directStart);e.End=pick(directEnd);e.Status="SOURCE_ANNOTATED"} else if len(allStart)>0&&len(allEnd)>0 {e.Start=pick(allStart);e.End=pick(allEnd);e.Status="INFERRED_OR_PARTIAL"}
  if e.Start==nil||e.End==nil {out.Findings=append(out.Findings,Finding{ph.ID,"MISSING_BOUNDARY","UNKNOWN","ACQUIRE_INDEPENDENT_TIMED_EVIDENCE"})} else {
   if *e.Start>=*e.End {out.Findings=append(out.Findings,Finding{ph.ID,"NONPOSITIVE_PHASE","HARD_RED","REVIEW_SOURCE_CLOCK_OR_BOUNDARIES"});anyHard=true}
   for _,o:=range inside {if o.Sample<*e.Start-o.ResolutionSamples||o.Sample>*e.End+o.ResolutionSamples {out.Findings=append(out.Findings,Finding{ph.ID,"INSIDE_ANCHOR_CONTRADICTION","HARD_RED","REVIEW_CAMERA_AND_SOURCE_ANNOTATION"});anyHard=true}}
   if e.Status!="SOURCE_ANNOTATED" {out.Findings=append(out.Findings,Finding{ph.ID,"INFERRED_BOUNDARIES","UNKNOWN","VERIFY_WITH_INDEPENDENT_OBSERVATION"})}
  }
  if ph.After!="" {before:=results[ph.After];if before.End!=nil&&e.Start!=nil&&*before.End>*e.Start {out.Findings=append(out.Findings,Finding{ph.ID,"PRECEDENCE_CONFLICT","HARD_RED","REVIEW_PHASE_GRAMMAR_AND_TIMING"});anyHard=true}}
  results[ph.ID]=e;out.PhaseEstimates=append(out.PhaseEstimates,e)
 }
 if anyHard {out.Verdict="HARD_RED"};return out
}
func main(){
 src:=flag.String("in","","source-only synthetic evidence JSON path")
 dest:=flag.String("out","","new reconstruction receipt path")
 flag.Parse()
 if *src==""||*dest==""||*src==*dest {fmt.Fprintln(os.Stderr,"usage: facialperformance-r02 -in source.json -out new-receipt.json");os.Exit(2)}
 raw,err:=os.ReadFile(*src);if err!=nil {fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 p,err:=parse(raw);if err!=nil {fmt.Fprintln(os.Stderr,"INPUT_REJECTED:",err);os.Exit(1)}
 r:=reconstruct(p,raw);b,err:=json.MarshalIndent(r,"","  ");if err!=nil {panic(err)}
 f,err:=os.OpenFile(*dest,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600);if err!=nil {fmt.Fprintln(os.Stderr,err);os.Exit(1)};defer f.Close()
 if _,err=f.Write(append(b,'\n'));err!=nil {fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 fmt.Println(r.Verdict,"phases",len(r.PhaseEstimates),"findings",len(r.Findings))
}
