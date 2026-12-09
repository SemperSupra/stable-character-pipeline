package main
import (
 "bytes"
 "encoding/json"
 "strings"
 "testing"
)
func originalPacket(actor string)map[string]any{
 source:=sourceHashes[actor]
 rows:=[]any{}
 for _,mode:=range modes{
  admit:=mode=="identity"
  positive:=admit||mode=="horizontal_mirror"||mode=="camera_shift_right_12"
  labels:=[]string{};abstain:=[]string{}
  if positive{labels=[]string{"LIP_RED_REGION_NARROWS","IRIS_COLOR_OCCLUSION","LIP_RED_REGION_EXPANDS","IRIS_COLOR_RECOVERS"}}else{abstain=[]string{"SCOPED_NEGATIVE_OR_UNCALIBRATED"}}
  status:="ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT";if positive{status="VISUAL_FEATURES_UNCALIBRATED"}
  rows=append(rows,map[string]any{
   "mode":mode,"source_camera_profile_admitted":admit,
   "transformed_rgb_sha256":strings.Repeat("a",64),
   "frame0_sha256":strings.Repeat("b",64),"frame47_sha256":strings.Repeat("c",64),
   "retained_source_h264_sha256":source,"observer_status":status,
   "observer_candidate_event_labels":labels,
   "observer_accepted_unsupported_camera_color":positive&&!admit,
   "observed_unique_frames":36,"abstention_reasons":abstain,
  })
 }
 return map[string]any{
 "schema":schema,"rights":rights,"actor":actor,"original_h264_sha256":source,
 "source_kind":"ACTUAL_H264_DECODED_256_RGB_RAW_MUTATIONS",
 "source_original_qualified_run":sourceRun,"source_observer_pinned_pr":sourcePR,
 "source_camera_calibration":"EXACT_ORIGINAL_R06_FRONT_VIEW_24FPS",
 "mutation_ever_used_original_rig_or_manifest":false,
 "policy":"UNKNOWN_OUTSIDE_ADMITTED_CAMERA_AND_COLOR_PROFILE",
 "no_anatomy_or_real_behavior_claim":true,
 "modes":rows,
 "observer_unsupported_acceptances":[]string{"horizontal_mirror","camera_shift_right_12"},
 }
}
func enc(t *testing.T,p map[string]any)[]byte{t.Helper();b,err:=json.Marshal(p);if err!=nil{t.Fatal(err)};return b}
func valid(t *testing.T,p map[string]any)Result{
 t.Helper();r,err:=evaluate(enc(t,p));if err!=nil{t.Fatal(err)};return r
}
func TestOriginalSourcePositiveAndOODZeroPromotions(t *testing.T){
 for _,actor:=range []string{"lumen","morrow"}{
  t.Run(actor,func(t *testing.T){
   r:=valid(t,originalPacket(actor)).Report
   if r["scientific_status"]!="HARD_RED_OOD_OBSERVER_ACCEPTANCE"{t.Fatal("out-of-profile positive was quietly accepted")}
   if r["camera_profile_only_positives"]!=1{t.Fatal("false source-camera promotion")}
   rows:=r["per_treatment"].([]any)
   for i,x:=range rows{
    item:=x.(map[string]any)
    if i==0&&item["admission"]!="ADMITTED_SOURCE_ORIGINAL_VISIBLE_FEATURES_ONLY"{t.Fatal("identity lost")}
    if i==1||i==2{
     if item["admission"]!="HARD_RED_OBSERVER_OOD_FALSE_APPROVAL"{t.Fatal("OOD unchanged RGB detector promoted")}
    }
    if i>2&&item["admission"]!="UNKNOWN_UNADMITTED_CAMERA_OR_COLOR"{t.Fatal("unsupported video became admitted")}
   }
  })
 }
}
func TestForgedRightsCameraClockModelAndVideoCASHold(t *testing.T){
 for name,change:=range map[string]func(map[string]any){
  "real-person-rights":func(x map[string]any){x["rights"]="PRIVATE_REAL_CHARACTER"},
  "case-alias-rights":func(x map[string]any){x["Rights"]=rights},
  "source-sha-forgery":func(x map[string]any){x["original_h264_sha256"]=strings.Repeat("a",64)},
  "wrong-actor":func(x map[string]any){x["actor"]="unknown_person"},
  "model-switch":func(x map[string]any){x["source_observer_pinned_pr"]=sourcePR+1},
  "source-timing-switch":func(x map[string]any){x["source_original_qualified_run"]=sourceRun+1},
  "forged-media-kind":func(x map[string]any){x["source_kind"]="PRIVATE_VIDEO"},
  "wrong-verified-camera":func(x map[string]any){x["source_camera_calibration"]="AUTO_DETECTED"},
  "data-leak":func(x map[string]any){x["mutation_ever_used_original_rig_or_manifest"]=true},
  "profile-hold-erasure":func(x map[string]any){x["policy"]="CERTIFIED_ANY_CAMERA"},
  "biology-hold-erasure":func(x map[string]any){x["no_anatomy_or_real_behavior_claim"]=false},
  "null-admission":func(x map[string]any){x["modes"].([]any)[0].(map[string]any)["source_camera_profile_admitted"]=nil},
  "mirrored-spoof-original-profile":func(x map[string]any){x["modes"].([]any)[1].(map[string]any)["source_camera_profile_admitted"]=true},
  "mode-data-source-forgery":func(x map[string]any){x["modes"].([]any)[2].(map[string]any)["retained_source_h264_sha256"]=strings.Repeat("d",64)},
  "claim-suppression":func(x map[string]any){x["observer_unsupported_acceptances"]=[]string{}},
  "abstained-but-has-events":func(x map[string]any){x["modes"].([]any)[4].(map[string]any)["observer_candidate_event_labels"]=[]string{"FALSE_ACTIVITY"}},
  "unknown-camera-positive":func(x map[string]any){x["modes"].([]any)[4].(map[string]any)["observer_status"]="VISUAL_FEATURES_UNCALIBRATED"},
  "wrong-camera-time":func(x map[string]any){x["modes"].([]any)[7].(map[string]any)["observer_status"]="VISUAL_FEATURES_UNCALIBRATED"},
  "missing-first":func(x map[string]any){delete(x,"modes")},
  "missing-sample-count":func(x map[string]any){delete(x["modes"].([]any)[3].(map[string]any),"observed_unique_frames")},
  "noncanonical-case-field":func(x map[string]any){x["modes"].([]any)[3].(map[string]any)["Mode"]="grayscale_desaturate"},
  "nan-type-sample":func(x map[string]any){x["modes"].([]any)[0].(map[string]any)["observed_unique_frames"]="48"},
 }{
  t.Run(name,func(t *testing.T){
   p:=originalPacket("lumen");change(p)
   if _,err:=evaluate(enc(t,p));err==nil{t.Fatal("unapproved source/model/CAS/clock accepted")}
  })
 }
}
func TestDuplicateKeysTrailingAndDepthBudget(t *testing.T){
 raw:=enc(t,originalPacket("lumen"))
 tamper:=[][]byte{
  bytes.Replace(raw,[]byte(`"rights":`),[]byte(`"rights":"PRIVATE","rights":`),1),
  bytes.Replace(raw,[]byte(`"mode":"identity"`),[]byte(`"mode":"identity","mode":"camera_shift_right_12"`),1),
  append(append([]byte(nil),raw...),[]byte("{}")...),
  bytes.Repeat([]byte(" "),1048577),
 }
 for _,b:=range tamper{if _,err:=evaluate(b);err==nil{t.Fatal("ambiguous JSON input accepted")}}
 nested:=[]byte("0")
 for i:=0;i<45;i++{nested=append(append([]byte("["),nested...),']')}
 if _,err:=evaluate(nested);err==nil{t.Fatal("unbounded nesting")}
}
func TestNoPhysiologyOrCryptographicOriginAssertion(t *testing.T){
 r:=valid(t,originalPacket("lumen")).Report
 if r["source_provenance_security"]!="SOURCE_PINNED_NOT_CRYPTOGRAPHIC_CAPTURE_ATTESTATION"{t.Fatal("fabricated signature")}
 if r["body_anatomy_or_identity_acceptance"]!="HOLD"{t.Fatal("false anatomy admission")}
 if r["source_camera_inferred_from_images"]!=false{t.Fatal("invented camera calibration")}
}
