package main

import (
 "bytes"
 "encoding/json"
 "math"
 "os"
 "strings"
 "testing"
)
func original(t *testing.T)(Packet,[]byte){
 t.Helper();raw,e:=os.ReadFile("contact.original.json");if e!=nil{t.Fatal(e)}
 p,e:=parse(raw);if e!=nil{t.Fatal(e)};return p,raw
}
func TestKnownTruthAnalyticContactAndOneBoundedRepair(t *testing.T){
 p,raw:=original(t);r:=evaluate(p,raw)
 if r.Verdict!="HARD_RED"||len(r.Baseline)!=1||r.Baseline[0].Code!="EXPECTED_CONTACT_GAP"{t.Fatalf("no first RED: %+v",r)}
 if len(r.Repairs)!=1||r.Repairs[0].Action!="PROJECT_TO_ANALYTIC_CONTACT_SHELL"{t.Fatalf("repair absent: %+v",r.Repairs)}
 if len(r.Counterfactual)!=0 {t.Fatal("bounded candidate failed independent geometry baseline")}
 if r.CandidateDecision!="NOT_ACCEPTED_OTHER_CONTACTS_UNCHECKED"{t.Fatal("auto-adopted simulated fix")}
 if math.Abs(r.Repairs[0].MovementM-.015)>1e-10 {t.Fatalf("wrong correction %.12f",r.Repairs[0].MovementM)}
}
func TestCounterfactualIsSeparateFromRealObservedInputs(t *testing.T){
 p,raw:=original(t);base:=p.Probes[0].B
 r:=evaluate(p,raw)
 if p.Probes[0].B!=base {t.Fatal("mutated original source")}
 if r.Repairs[0].ProposedB==base {t.Fatal("no counterfactual change")}
 r2:=evaluate(p,raw);a,_:=json.Marshal(r);b,_:=json.Marshal(r2);if !bytes.Equal(a,b){t.Fatal("non deterministic")}
}
func TestBadPhysicalAndEpistemicInputsFailClosed(t *testing.T){
 p,_:=original(t)
 cases:=map[string]func(*Packet){
  "wrong_rights":func(x *Packet){x.Rights="PRIVATE_PERSON"},
  "unknown_source":func(x *Packet){x.Probes[0].Source="pixel_inferred"},
  "text_not_geometry":func(x *Packet){x.Probes[0].Source="text_intent"},
  "bad_clock":func(x *Packet){x.ClockHz=44100},
  "bad_sha":func(x *Packet){x.SourceSHA256="not-a-hash"},
  "nan":func(x *Packet){x.Probes[0].A.X=math.NaN()},
  "zero_radius":func(x *Packet){x.Probes[0].RadiusB=0},
  "huge_radius":func(x *Packet){x.Probes[0].RadiusB=2},
  "wrong_mode":func(x *Packet){x.Probes[0].Mode="grooming"},
  "negative_sample":func(x *Packet){x.Probes[0].Sample=-1},
  "after_end":func(x *Packet){x.Probes[0].Sample=x.Duration},
  "duplicate_ids":func(x *Packet){x.Probes[1].ID=x.Probes[0].ID},
  "self_contact":func(x *Packet){x.Probes[0].PartB=x.Probes[0].PartA},
  "inf_tolerance":func(x *Packet){x.Probes[0].Tolerance=math.Inf(1)},
 }
 for name,fn:=range cases{t.Run(name,func(t *testing.T){x:=p;x.Probes=append([]Probe(nil),p.Probes...);fn(&x);if validate(x)==nil{t.Fatal("bad data accepted")}})}
}
func TestUnexpectedAndExpectedPenetration(t *testing.T){
 p,raw:=original(t)
 p.Probes[2].B=V3{0,.115,0}
 r:=evaluate(p,raw)
 found:=false
 for _,f:=range r.Baseline{if f.ID=="tongue_tooth_clearance"&&f.Code=="UNEXPECTED_PENETRATION"{found=true}}
 if !found{t.Fatal("tongue-tooth overlap not detected")}
 p,_=original(t);p.Probes[0].B=V3{.005,0,0}
 found=false
 for _,f:=range evaluate(p,raw).Baseline{if f.ID=="straw_gap"&&f.Code=="CONTACT_PENETRATION"{found=true}}
 if !found{t.Fatal("severe lip-straw penetration not detected")}
}
func TestNoFalseAcceptOnUnreachableRepair(t *testing.T){
 p,raw:=original(t);p.Probes[0].B=V3{.6,0,0}
 r:=evaluate(p,raw)
 if r.Verdict!="HARD_RED"||len(r.Counterfactual)==0||len(r.Repairs)!=0{t.Fatalf("overlong change hidden: %+v",r)}
 p,_=original(t);p.Probes[0].B=p.Probes[0].A
 r=evaluate(p,raw)
 if len(r.Repairs)!=0{t.Fatal("invented contact normal under co-located centers")}
}
func TestParseStrictUnknownAndTrailing(t *testing.T){
 _,raw:=original(t)
 for _,bad:=range [][]byte{
   append(append([]byte(nil),raw...),[]byte("{}")...),
   bytes.Replace(raw,[]byte("\"rights\""),[]byte("\"not_rights\""),1),
  }{
  if _,e:=parse(bad);e==nil{t.Fatal("unknown/trailing accepted")}
 }
}
func TestOutputDoesNotContainBiologicalApproval(t *testing.T){
 p,raw:=original(t);r:=evaluate(p,raw);b,_:=json.Marshal(r)
 for _,bad:=range []string{"ANATOMICAL_PASS","CLINICAL","OWNER_ACCEPTED"}{
  if strings.Contains(string(b),bad){t.Fatal("invented verdict")}
 }
}


func TestRightsAndNestedJSONShadowingDenied(t *testing.T){
 _,raw:=original(t)
 for name,bad:=range map[string][]byte{
  "double_rights":bytes.Replace(raw,[]byte("\"rights\":"),[]byte("\"rights\":\"PRIVATE_REAL_PERSON\",\"rights\":"),1),
  "double_nested_mode":bytes.Replace(raw,[]byte("\"mode\":"),[]byte("\"mode\":\"avoid\",\"mode\":"),1),
 }{
  t.Run(name,func(t *testing.T){
   if _,err:=parse(bad);err==nil||!strings.Contains(err.Error(),"DUPLICATE_JSON_KEY"){t.Fatalf("shadowing accepted: %v",err)}
  })
 }
}
func TestExcessiveInputNestingDenied(t *testing.T){
 raw:=[]byte("0")
 for i:=0;i<65;i++{raw=append(append([]byte("["),raw...),']')}
 if _,err:=parse(raw);err==nil{t.Fatal("unbounded document nesting")}
}
