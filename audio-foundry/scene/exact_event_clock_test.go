package scene

import (
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "fmt"
 "os"
 "path/filepath"
 "testing"
)

func samplePtr(n int64) *int64 { return &n }

func TestExactEventClockCompatibility(t *testing.T) {
 m, root := fixture(t)
 m.DurationMS = 2000
 m.Tracks[0].DurationMS = 2000
 m.Events = []Event{{ID:"cue", TrackID:"clip", EntityID:"proxy", Kind:"anchor", TimeMS:1083}}
 legacy := fmt.Sprintf(`{"schema":"scene_audio.v1","id":"test","classification":"PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL","duration_ms":2000,"sample_rate_hz":48000,"channels":2,"tracks":[{"id":"clip","category":"foley","asset":"clip.wav","sha256":"%s","start_ms":0,"offset_ms":0,"duration_ms":2000,"gain_db":0,"fade_in_ms":0,"fade_out_ms":0}],"events":[{"id":"cue","track_id":"clip","entity_id":"proxy","kind":"anchor","time_ms":1083,"position_m":[0,0,0]}]}`,m.Tracks[0].SHA256)
 h := sha256.Sum256([]byte(legacy))
 old, err := m.Plan(root,false)
 if err != nil || old.ManifestSHA256 != hex.EncodeToString(h[:]) { t.Fatalf("legacy digest changed: %v %+v",err,old) }
 graph := m.Filter()
 m.Schema = ExactEventSchema
 m.Events[0].TimeSample = samplePtr(52000)
 m.Events = append(m.Events,Event{ID:"cue2",TrackID:"clip",EntityID:"proxy",Kind:"anchor",TimeMS:1458,TimeSample:samplePtr(70000)})
 if 1083*48 == 52000 || 1458*48 == 70000 { t.Fatal("legacy clock negative control invalid") }
 data,err := json.Marshal(m); if err != nil { t.Fatal(err) }
 path := filepath.Join(root,"manifest.json")
 if err=os.WriteFile(path,data,0600);err!=nil { t.Fatal(err) }
 got,err := Load(path); if err!=nil { t.Fatal(err) }
 if *got.Events[0].TimeSample!=52000 || *got.Events[1].TimeSample!=70000 || got.Filter()!=graph { t.Fatal("event precision or mixer compatibility lost") }
 newReceipt,err := got.Plan(root,false);if err!=nil || newReceipt.ManifestSHA256==old.ManifestSHA256 { t.Fatalf("new source binding missing: %v",err) }
 got.Events[0].TimeSample=samplePtr(52001)
 shifted,err:=got.Plan(root,false);if err!=nil || shifted.ManifestSHA256==newReceipt.ManifestSHA256 { t.Fatal("one-sample substitution not bound") }
}

func TestExactEventClockBoundaries(t *testing.T) {
 for _,c:=range []struct{name,schema string; rate,duration,ms int; sample *int64; want bool}{
  {"zero",ExactEventSchema,48000,2000,0,samplePtr(0),true},
  {"last48",ExactEventSchema,48000,2000,1999,samplePtr(95999),true},
  {"end48",ExactEventSchema,48000,2000,1999,samplePtr(96000),false},
  {"fractional end last",ExactEventSchema,44100,1,0,samplePtr(43),true},
  {"fractional end outside",ExactEventSchema,44100,1,0,samplePtr(44),false},
  {"negative",ExactEventSchema,48000,2000,0,samplePtr(-1),false},
  {"overflow",ExactEventSchema,48000,2000,0,samplePtr(9223372036854775807),false},
  {"missing",ExactEventSchema,48000,2000,0,nil,false},
  {"rounded projection",ExactEventSchema,48000,2000,1084,samplePtr(52000),false},
  {"v1 sample prohibited",Schema,48000,2000,1083,samplePtr(52000),false},
  {"v1 unchanged",Schema,48000,2000,1083,nil,true},
 }{
  t.Run(c.name,func(t *testing.T){
   m,_:=fixture(t);m.Schema=c.schema;m.SampleRateHz=c.rate;m.DurationMS=c.duration;m.Tracks[0].DurationMS=c.duration
   m.Events=[]Event{{ID:"cue",TrackID:"clip",EntityID:"proxy",Kind:"anchor",TimeMS:c.ms,TimeSample:c.sample}}
   if err:=m.Validate();(err==nil)!=c.want {t.Fatalf("want admission %v got %v",c.want,err)}
  })
 }
}
