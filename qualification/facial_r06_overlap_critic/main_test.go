package main
import (
  "bytes"
  "encoding/json"
  "os"
  "strings"
  "testing"
)
func fixture(t *testing.T,name string)(Packet,[]byte){
 t.Helper();raw,err:=os.ReadFile(name)
 if err!=nil{t.Fatal(err)}
 p,err:=parse(raw);if err!=nil{t.Fatal(err)}
 return p,raw
}
func TestConflictingKnownSyntheticScript(t *testing.T){
 p,raw:=fixture(t,"source_original_conflicted.json")
 r:=evaluate(p,raw)
 if r.Verdict!="HARD_RED"||len(r.Findings)!=3||len(r.ProposedEdits)!=2{t.Fatalf("missing source conflicts %+v",r)}
 if r.Findings[0].Code!="MUTEX_OVERLAP"||r.Findings[1].Code!="MUTEX_OVERLAP"||r.Findings[2].Severity!="UNKNOWN"{t.Fatalf("evidence promoted %+v",r.Findings)}
 if r.ProposedEdits[0].Status!="UNTESTED_OTHER_CONSTRAINTS_UNKNOWN"{t.Fatal("unreviewed correction accepted")}
 for _,f:=range r.Findings {if f.IntervalEnd<f.IntervalStart{t.Fatal("negative interval")}}
 b1,_:=json.Marshal(r);b2,_:=json.Marshal(evaluate(p,raw));if !bytes.Equal(b1,b2){t.Fatal("non deterministic receipt")}
}
func TestSourceCounterfactualStillNotAnatomicallyAccepted(t *testing.T){
 p,raw:=fixture(t,"source_original_counterfactual.json")
 r:=evaluate(p,raw)
 if r.Verdict!="SOURCE_ONLY_UNRESOLVED"||len(r.Findings)!=1||len(r.ProposedEdits)!=0{t.Fatalf("counterfactual mismatch %+v",r)}
 if r.Findings[0].Code!="NO_QUALIFIED_DIRECT_PHYSICAL_EVIDENCE"||r.Findings[0].Severity!="UNKNOWN"{t.Fatal("audio inference claimed tongue truth")}
}
func TestLegitimateConcurrencyStillPermitted(t *testing.T){
 p,raw:=fixture(t,"source_original_counterfactual.json")
 found:=false;for i,a:=range p.Events{for _,b:=range p.Events[i+1:]{if (a.ID=="stretch"&&b.ID=="pout")||(a.ID=="pout"&&b.ID=="stretch"){_,_,found=intersect(a,b)}}}
 if !found{t.Fatal("lost overlapping valid activities")}
 r:=evaluate(p,raw);if r.OverlapPairs<5{t.Fatal("unexpected empty parallel behavior")}
}
func TestStrictWrongRightsAndClocks(t *testing.T){
 p,_:=fixture(t,"source_original_conflicted.json")
 tests:=map[string]func(*Packet){
  "wrong_rights":func(x *Packet){x.Rights="PRIVATE_PERSON"},
  "audio_clock":func(x *Packet){x.AudioHz=44100},
  "source_sha":func(x *Packet){x.SourceSHA256="x"},
  "duplicate_event":func(x *Packet){x.Events[1].ID=x.Events[0].ID},
  "unknown_event_id":func(x *Packet){x.Constraints[0].B="unknown_event"},
  "reversed_time":func(x *Packet){x.Events[1].End=x.Events[1].Start},
  "future_sample":func(x *Packet){x.Evidence[2].Sample=999999},
  "text_to_motion":func(x *Packet){x.Evidence[0].Role="interval_start"},
  "image_onset":func(x *Packet){x.Evidence[1].Role="interval_start"},
  "fake_direct_support":func(x *Packet){x.Constraints[3].B="speech"},
  "cyclic_self":func(x *Packet){x.Constraints[0].B=x.Constraints[0].A},
  "duplicate_constraint":func(x *Packet){x.Constraints[1].ID=x.Constraints[0].ID},
 }
 for name,mutate:=range tests{t.Run(name,func(t *testing.T){
   x:=p
   x.Events=append([]Event(nil),p.Events...)
   x.Evidence=append([]Evidence(nil),p.Evidence...)
   x.Constraints=append([]Constraint(nil),p.Constraints...)
   mutate(&x)
   if err:=validate(x);err==nil{t.Fatal("accepted invalid synthetic control")}
 })}
}
func TestSourceShadowAndExtraDataDenied(t *testing.T){
 _,raw:=fixture(t,"source_original_conflicted.json")
 cases:=[][]byte{
  bytes.Replace(raw,[]byte("\"rights\":"),[]byte("\"rights\":\"PRIVATE_PERSON\",\"rights\":"),1),
  bytes.Replace(raw,[]byte("\"duration_samples\":"),[]byte("\"duration_samples\":0,\"duration_samples\":"),1),
  append(append([]byte(nil),raw...),[]byte("{}")...),
  bytes.Replace(raw,[]byte("\"actor\":"),[]byte("\"unknown_actor_field\":"),1),
 }
 for _,bad:=range cases{if _,err:=parse(bad);err==nil{t.Fatal("bad JSON allowed")}}
}
func TestDepthAndSizeBounds(t *testing.T){
 nested:=[]byte("0")
 for n:=0;n<45;n++{nested=append(append([]byte("["),nested...),']')}
 if _,err:=parse(nested);err==nil{t.Fatal("unbounded JSON")}
 huge:=bytes.Repeat([]byte(" "),1048577)
 if _,err:=parse(huge);err==nil{t.Fatal("unbounded source")}
}
func TestEvidenceAbstentionIsExplicit(t *testing.T){
 p,raw:=fixture(t,"source_original_conflicted.json")
 r:=evaluate(p,raw)
 if len(r.UnsupportedClaims)==0{t.Fatal("missing unresolved boundary")}
 b,_:=json.Marshal(r)
 for _,forbidden:=range []string{"ANATOMICALLY_VALID","CLINICAL_PASS","OWNER_ACCEPTED"}{
   if strings.Contains(string(b),forbidden){t.Fatal("unearned scientific acceptance")}
 }
}


func TestEvidenceHalfOpenBindingToEvent(t *testing.T){
 base,_:=fixture(t,"source_original_conflicted.json")
 checks:=map[string]func(*Packet){
  "image_at_end_exclusive":func(p *Packet){p.Evidence[1].Sample=35000},
  "image_far_but_global_time_valid":func(p *Packet){p.Evidence[1].Sample=95000},
  "image_at_global_end":func(p *Packet){p.Evidence[1].Sample=96000},
  "image_before_event":func(p *Packet){p.Evidence[1].Sample=12999},
  "video_start_plus_one":func(p *Packet){p.Evidence[2].Sample=13001},
  "video_start_global_end":func(p *Packet){p.Evidence[2].Sample=96000},
  "audio_start_mismatch":func(p *Packet){p.Evidence[4].Sample=50001},
  "audio_inside_mismatch":func(p *Packet){p.Evidence[6].Sample=66000},
  "media_descriptor_without_event":func(p *Packet){p.Evidence[3].Role="descriptor"},
 }
 for name,mutate:=range checks{
  t.Run(name,func(t *testing.T){
   p:=base
   p.Events=append([]Event(nil),base.Events...)
   p.Evidence=append([]Evidence(nil),base.Evidence...)
   p.Constraints=append([]Constraint(nil),base.Constraints...)
   mutate(&p)
   if err:=validate(p);err==nil{t.Fatal("out-of-event evidence was admitted")}
  })
 }
}
func TestEvidenceBoundaryEndIsExclusive(t *testing.T){
 p,_:=fixture(t,"source_original_conflicted.json")
 event:=p.Events[2] // pout [13000,35000)
 atStart:=Evidence{ID:"img_at_start",EventID:"pout",Modality:"image",Origin:"source_annotated",Role:"instant",Sample:event.Start}
 validEnd:=Evidence{ID:"video_end",EventID:"pout",Modality:"video",Origin:"source_annotated",Role:"interval_end",Sample:event.End}
 p.Evidence=append(p.Evidence,atStart,validEnd)
 if err:=validate(p);err!=nil{t.Fatalf("exclusive boundary misinterpreted: %v",err)}
 p.Evidence[len(p.Evidence)-1].Sample=event.End-1
 if err:=validate(p);err==nil{t.Fatal("interval_end not aligned with exclusive event boundary")}
}
