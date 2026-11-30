package main
import (
 "bytes"
 "encoding/json"
 "math"
 "os"
 "reflect"
 "strings"
 "testing"
)
func example(t *testing.T)(Packet,[]byte) {
 t.Helper(); raw,err:=os.ReadFile("straw_sip.synthetic.json");if err!=nil {t.Fatal(err)}
 p,err:=parse(raw);if err!=nil {t.Fatal(err)};return p,raw
}
func TestSourceOnlyMultimodalExample(t *testing.T){
 p,raw:=example(t);r:=reconstruct(p,raw)
 if r.Verdict!="SOURCE_ONLY_UNRESOLVED" {t.Fatalf("verdict=%s",r.Verdict)}
 if len(r.PhaseEstimates)!=5||len(r.Findings)!=2 {t.Fatalf("bad output: %+v",r)}
 want:=[]string{"SOURCE_ANNOTATED","SOURCE_ANNOTATED","INFERRED_OR_PARTIAL","INFERRED_OR_PARTIAL","SOURCE_ANNOTATED"}
 for i,x:=range r.PhaseEstimates {if x.Status!=want[i] {t.Fatalf("%s: %s",x.Phase,x.Status)}}
 if *r.PhaseEstimates[1].Start!=24000||*r.PhaseEstimates[1].End!=42000 {t.Fatal("lost 48k source clock")}
 b1,_:=json.Marshal(r);b2,_:=json.Marshal(reconstruct(p,raw));if !bytes.Equal(b1,b2) {t.Fatal("non-determinism")}
 if r.Findings[0].Severity!="UNKNOWN" {t.Fatal("unverified audio turned into accepted swallow")}
}
func TestStillImageCannotProvideTemporalBoundary(t *testing.T){
 p,_:=example(t);for i:=range p.Observations {if p.Observations[i].Modality=="image" {p.Observations[i].Anchor="start";break}}
 if validate(p)==nil {t.Fatal("invented onset from image")}
}
func TestTextCannotBecomeObservation(t *testing.T){
 p,_:=example(t);for i:=range p.Observations {if p.Observations[i].Modality=="text" {p.Observations[i].Origin="source_annotated";p.Observations[i].Anchor="start";p.Observations[i].Sample=26000;break}}
 if validate(p)==nil {t.Fatal("text intent became observed motion")}
}
func TestSourceAndClockBadInputs(t *testing.T){
 p,_:=example(t)
 cases:=map[string]func(*Packet){
 "wrong rights":func(x *Packet){x.Rights="PRIVATE_REAL_MEDIA"},
 "wrong sample clock":func(x *Packet){x.AudioHz=44100},
 "forged SHA":func(x *Packet){x.SourceSHA256="not_hash"},
 "nonfinite confidence":func(x *Packet){x.Observations[0].Confidence=math.NaN()},
 "overlong media":func(x *Packet){x.DurationSamples=rate*200},
 "negative sample":func(x *Packet){x.Observations[0].Sample=-1},
 "duplicate cue":func(x *Packet){x.Observations[1].ID=x.Observations[0].ID},
 "cyclic grammar":func(x *Packet){x.Phases[0].After="retreat"},
 "unknown phase":func(x *Packet){x.Observations[0].Phase="nonsense"},
 "out of bounds":func(x *Packet){x.Observations[0].Sample=x.DurationSamples+1},
 }
 for label,mutate:=range cases {t.Run(label,func(t *testing.T){x:=p;x.Phases=append([]Phase(nil),p.Phases...);x.Observations=append([]Observation(nil),p.Observations...);mutate(&x);if validate(x)==nil {t.Fatal("invalid input accepted")}})}
}
func TestUnknownFieldsAndTrailingJSON(t *testing.T){
 _,raw:=example(t)
 for _,x:=range [][]byte{append(append([]byte(nil),raw...),[]byte("{}")...),bytes.Replace(raw,[]byte("\"actor\""),[]byte("\"unrecognized_actor_field\""),1)} {if _,err:=parse(x);err==nil {t.Fatal("forged schema accepted")}}
}
func TestMediaInferenceCannotBecomeSourceAnnotated(t *testing.T){
 p,raw:=example(t)
 for i:=range p.Observations {if p.Observations[i].Phase=="lip_seal"&&p.Observations[i].Anchor!="inside" {p.Observations[i].Origin="inferred"}}
 r:=reconstruct(p,raw);if r.PhaseEstimates[1].Status!="INFERRED_OR_PARTIAL" {t.Fatal("inferred lip boundaries promoted")}
}
func TestPartialEvidenceAbstains(t *testing.T){
 p,raw:=example(t);var trimmed []Observation
 for _,o:=range p.Observations {if o.ID!="audio_swallow_end" {trimmed=append(trimmed,o)}}
 p.Observations=trimmed;r:=reconstruct(p,raw)
 if r.PhaseEstimates[3].Status!="UNKNOWN"||r.PhaseEstimates[3].Start!=nil||r.PhaseEstimates[3].End!=nil {t.Fatal("missing endpoint hallucinated")}
}
func TestContradictionIsHardRed(t *testing.T){
 p,raw:=example(t)
 for i:=range p.Observations {if p.Observations[i].ID=="image_lip_inside" {p.Observations[i].Sample=80000}}
 r:=reconstruct(p,raw)
 if r.Verdict!="HARD_RED"||r.Findings[0].Code!="INSIDE_ANCHOR_CONTRADICTION" {t.Fatalf("lost contradiction: %+v",r.Findings)}
}
func TestConstraintViolationIsHardRed(t *testing.T){
 p,raw:=example(t)
 for i:=range p.Observations {if p.Observations[i].ID=="video_retreat_start" {p.Observations[i].Sample=40000}}
 if reconstruct(p,raw).Verdict!="HARD_RED" {t.Fatal("precedence conflict not detected")}
}
func TestSyntheticGrammarNotHardcodedToStraw(t *testing.T){
 p,raw:=example(t);p.Activity="falling_asleep"
 p.Phases=[]Phase{{ID:"eyelid_fatigue"},{ID:"eyes_closed",After:"eyelid_fatigue"}}
 p.Observations=[]Observation{
 {ID:"start",Phase:"eyelid_fatigue",Modality:"video",Origin:"source_annotated",Anchor:"start",Sample:0,ResolutionSamples:2000,Confidence:1},
 {ID:"end",Phase:"eyelid_fatigue",Modality:"video",Origin:"source_annotated",Anchor:"end",Sample:20000,ResolutionSamples:2000,Confidence:1}}
 if err:=validate(p);err!=nil {t.Fatal(err)}
 r:=reconstruct(p,raw)
 if len(r.PhaseEstimates)!=2||r.PhaseEstimates[1].Status!="UNKNOWN" {t.Fatalf("closed activity catalog: %+v",r)}
}
func TestSourceDirectPriorityOverWeakInferredTiming(t *testing.T){
 p,raw:=example(t);p.Observations=append(p.Observations,Observation{ID:"weak_lip_start",Phase:"lip_seal",Modality:"audio",Origin:"inferred",Anchor:"start",Sample:31000,ResolutionSamples:8000,Confidence:0.1})
 if *reconstruct(p,raw).PhaseEstimates[1].Start!=24000 {t.Fatal("inferred cue moved direct boundary")}
}
func TestModelOutputIsTypedNotVerifiableBiology(t *testing.T){
 p,raw:=example(t);r:=reconstruct(p,raw);b,_:=json.Marshal(r)
 if reflect.DeepEqual(r.PhaseEstimates,nil)||strings.Contains(string(b),"ANATOMICALLY_VALID")||strings.Contains(string(b),"ACCEPTED") {t.Fatal("unearned acceptance")}
}


func TestDuplicateJSONKeysRejected(t *testing.T) {
 _,raw:=example(t)
 mutated:=bytes.Replace(raw,[]byte("\"rights\":"),[]byte("\"rights\": \"PRIVATE\", \"rights\":"),1)
 if _,err:=parse(mutated);err==nil || !strings.Contains(err.Error(),"DUPLICATE_JSON_KEY") {t.Fatalf("duplicate rights key accepted: %v",err)}
}
func TestContradictorySourceAnnotationsAreHardRed(t *testing.T) {
 p,raw:=example(t)
 p.Observations=append(p.Observations,Observation{ID:"other_video_lip_start",Phase:"lip_seal",Modality:"video",Origin:"source_annotated",Anchor:"start",Sample:31000,ResolutionSamples:2000,Confidence:1})
 r:=reconstruct(p,raw)
 if r.Verdict!="HARD_RED" {t.Fatal("incompatible source camera timing silently fused")}
 found:=false;for _,f:=range r.Findings {if f.Code=="DIRECT_BOUNDARY_DISAGREEMENT" {found=true}}
 if !found {t.Fatal("missing disagreement evidence")}
}
func TestExcessiveNestedSourceIsRejected(t *testing.T) {
 v:=[]byte("0");for i:=0;i<66;i++ {v=append(append([]byte("["),v...),']')}
 if _,err:=parse(v);err==nil {t.Fatal("source recursion unbounded")}
}
