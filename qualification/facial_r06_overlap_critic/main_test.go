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

func TestEvidenceEventClockBoundaryMatrix(t *testing.T){
 for _,name:=range []string{"source_original_conflicted.json","source_original_counterfactual.json"}{
  p,_:=fixture(t,name)
  tests:=[]struct{name string; index int; role,modality,event string; sample int64; want string}{
   {"still_start",1,"instant","image","pout",13000,""},
   {"still_last",1,"instant","image","pout",34999,""},
   {"still_end",1,"instant","image","pout",35000,"EVIDENCE_EVENT_INSTANT"},
   {"still_before",1,"instant","image","pout",12999,"EVIDENCE_EVENT_INSTANT"},
   {"still_duration",1,"instant","image","pout",96000,"EVIDENCE_EVENT_INSTANT"},
   {"video_start",2,"interval_start","video","pout",13000,""},
   {"video_start_inside",2,"interval_start","video","pout",13001,"EVIDENCE_EVENT_START"},
   {"video_start_late",2,"interval_start","video","pout",95000,"EVIDENCE_EVENT_START"},
   {"video_end",2,"interval_end","video","pout",35000,""},
   {"video_end_inside",2,"interval_end","video","pout",34999,"EVIDENCE_EVENT_END"},
   {"video_end_late",2,"interval_end","video","pout",35001,"EVIDENCE_EVENT_END"},
   {"cross_event",1,"instant","image","speech",24000,"EVIDENCE_EVENT_INSTANT"},
   {"media_descriptor",2,"descriptor","video","pout",0,"EVIDENCE_DESCRIPTOR_NOT_TEXT"},
   {"text_nonzero",0,"descriptor","text","speech",1,"TEXT_NOT_OBSERVED_MOTION"},
   {"text_untimed_late_event",0,"descriptor","text","speech",0,""},
  }
  for _,tc:=range tests{t.Run(name+"/"+tc.name,func(t *testing.T){
   x:=p;x.Evidence=append([]Evidence(nil),p.Evidence...)
   e:=&x.Evidence[tc.index];e.Role=tc.role;e.Modality=tc.modality;e.EventID=tc.event;e.Sample=tc.sample
   raw,err:=json.Marshal(x);if err!=nil{t.Fatal(err)}
   _,err=parse(raw)
   if tc.want==""{if err!=nil{t.Fatalf("positive rejected %v",err)}}else if err==nil||err.Error()!=tc.want{t.Fatalf("want %s got %v",tc.want,err)}
  })}
 }
}
