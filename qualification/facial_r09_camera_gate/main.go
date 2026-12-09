// R09 camera/media source admission: exact-source-only visual evidence.
// This gate is a deterministic scoped policy, NOT camera pose estimation,
// a cryptographically signed capture certificate, or activity recognition.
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
const schema="scp.r08.original_h264_camera_color_ood_challenge.v0"
const rights="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
const sourceRun=48316313753
const sourcePR=895
var sourceHashes=map[string]string{
 "lumen":"6320f657bc528fc384a271dec819a96d731717ff8da4a41d98608b5df7e33817",
 "morrow":"af5f062f33702e7d0f4b1cac33c3408d9cfdb571d9dbb3ef2b650c53362064af",
}
var modes=[]string{"identity","horizontal_mirror","camera_shift_right_12",
 "red_blue_channel_swap","grayscale_desaturate","global_frame_flicker",
 "static_image_corner_flicker","reverse_frame_order"}
func stringValue(m map[string]any,k string)(string,error){
 v,ok:=m[k].(string);if !ok||v==""{return "",fmt.Errorf("MISSING_OR_BAD_STRING_%s",k)}
 return v,nil
}
func intValue(m map[string]any,k string)(int,error){
 v,ok:=m[k].(float64);if !ok||v<0||v>1e15||float64(int(v))!=v{return 0,fmt.Errorf("MISSING_OR_BAD_INTEGER_%s",k)}
 return int(v),nil
}
func boolValue(m map[string]any,k string)(bool,error){
 v,ok:=m[k].(bool);if !ok{return false,fmt.Errorf("MISSING_OR_BAD_BOOL_%s",k)}
 return v,nil
}
func arrayValue(m map[string]any,k string)([]any,error){
 v,ok:=m[k].([]any);if !ok{return nil,fmt.Errorf("MISSING_OR_BAD_ARRAY_%s",k)}
 return v,nil
}
func exact(m map[string]any,fields []string)error{
 required:=map[string]bool{}
 for _,f:=range fields{required[f]=true;if v,ok:=m[f];!ok||v==nil{return fmt.Errorf("MISSING_CANONICAL_FIELD_%s",f)}}
 for k:=range m{if !required[k]{return fmt.Errorf("UNKNOWN_OR_NONCANONICAL_FIELD_%s",k)}}
 return nil
}
var rootFields=[]string{"schema","rights","actor","original_h264_sha256","source_kind",
 "source_original_qualified_run","source_observer_pinned_pr","source_camera_calibration",
 "mutation_ever_used_original_rig_or_manifest","modes","observer_unsupported_acceptances",
 "policy","no_anatomy_or_real_behavior_claim"}
var modeFields=[]string{"mode","source_camera_profile_admitted","transformed_rgb_sha256",
 "frame0_sha256","frame47_sha256","retained_source_h264_sha256","observer_status",
 "observer_candidate_event_labels","observer_accepted_unsupported_camera_color",
 "observed_unique_frames","abstention_reasons"}

// Go json.Unmarshal alone accepts casing aliases and duplicate keys. Strict token
// recursion prevents source rights, admission flags and SHA shadowing.
func uniqueJSON(raw []byte)error{
 if len(raw)>1<<20{return errors.New("INPUT_TOO_LARGE")}
 decoder:=json.NewDecoder(strings.NewReader(string(raw)))
 var read func(int)error
 read=func(depth int)error{
  if depth>40{return errors.New("JSON_NESTING_LIMIT")}
  t,err:=decoder.Token();if err!=nil{return err}
  delim,ok:=t.(json.Delim);if !ok{return nil}
  switch delim{
  case '{':
   seen:=map[string]bool{}
   for decoder.More(){
    item,err:=decoder.Token();if err!=nil{return err}
    key,ok:=item.(string);if !ok{return errors.New("BAD_OBJECT_KEY")}
    if seen[key]{return errors.New("DUPLICATE_OBJECT_KEY")}
    seen[key]=true
    if err=read(depth+1);err!=nil{return err}
   }
   _,err=decoder.Token();return err
  case '[':
   for decoder.More(){if err:=read(depth+1);err!=nil{return err}}
   _,err:=decoder.Token();return err
  default:return errors.New("BAD_JSON_DELIMITER")
  }
 }
 if err:=read(0);err!=nil{return err}
 if _,err:=decoder.Token();err!=io.EOF{return errors.New("TRAILING_JSON")}
 return nil
}
func typedStrings(m map[string]any,key string)([]string,error){
 a,err:=arrayValue(m,key);if err!=nil{return nil,err}
 if len(a)>32{return nil,errors.New("UNBOUNDED_STRING_ARRAY")}
 out:=[]string{}
 for _,v:=range a{
  s,ok:=v.(string);if !ok||len(s)>100{return nil,errors.New("BAD_STRING_LIST_MEMBER")}
  out=append(out,s)
 }
 return out,nil
}
func digestField(m map[string]any,key string)(string,error){
 s,err:=stringValue(m,key);if err!=nil{return "",err}
 if len(s)!=64{return "",errors.New("HASH_LENGTH")}
 if _,err:=hex.DecodeString(s);err!=nil{return "",errors.New("HASH_ENCODING")}
 if strings.ToLower(s)!=s{return "",errors.New("NONCANONICAL_HASH")}
 return s,nil
}
type Result struct{
 Report map[string]any
}
func evaluate(raw []byte)(Result,error){
 if err:=uniqueJSON(raw);err!=nil{return Result{},err}
 var root map[string]any
 if err:=json.Unmarshal(raw,&root);err!=nil{return Result{},err}
 if err:=exact(root,rootFields);err!=nil{return Result{},err}
 s,_:=stringValue(root,"schema");r,_:=stringValue(root,"rights")
 if s!=schema||r!=rights{return Result{},errors.New("SOURCE_RIGHTS_OR_SCHEMA")}
 actor,_:=stringValue(root,"actor")
 sourceHash,valid:=sourceHashes[actor];if !valid{return Result{},errors.New("NOT_ADMITTED_SOURCE_ACTOR")}
 h,err:=digestField(root,"original_h264_sha256");if err!=nil||h!=sourceHash{return Result{},errors.New("ORIGINAL_MP4_CAS_MISMATCH")}
 kind,_:=stringValue(root,"source_kind")
 if kind!="ACTUAL_H264_DECODED_256_RGB_RAW_MUTATIONS"{return Result{},errors.New("SOURCE_INPUT_KIND")}
 run,err:=intValue(root,"source_original_qualified_run");if err!=nil||run!=sourceRun{return Result{},errors.New("SOURCE_RUN_NOT_ADMITTED")}
 pr,err:=intValue(root,"source_observer_pinned_pr");if err!=nil||pr!=sourcePR{return Result{},errors.New("OBSERVER_VERSION_NOT_ADMITTED")}
 camera,_:=stringValue(root,"source_camera_calibration")
 if camera!="EXACT_ORIGINAL_R06_FRONT_VIEW_24FPS"{return Result{},errors.New("CAMERA_PROFILE_UNKNOWN")}
 leaked,err:=boolValue(root,"mutation_ever_used_original_rig_or_manifest");if err!=nil||leaked{return Result{},errors.New("SOURCE_BLINDNESS_BROKEN")}
 originalPolicy,_:=stringValue(root,"policy")
 if originalPolicy!="UNKNOWN_OUTSIDE_ADMITTED_CAMERA_AND_COLOR_PROFILE"{return Result{},errors.New("ORIGINAL_PROFILE_HOLD_MISSING")}
 noBio,err:=boolValue(root,"no_anatomy_or_real_behavior_claim")
 if err!=nil||!noBio{return Result{},errors.New("UNAUTHORIZED_BIOLOGICAL_CLAIM")}
 entries,err:=arrayValue(root,"modes");if err!=nil||len(entries)!=len(modes){return Result{},errors.New("EXPECTED_EIGHT_TREATMENTS")}
 riskList,err:=typedStrings(root,"observer_unsupported_acceptances");if err!=nil{return Result{},err}
 risks:=[]string{};rows:=[]any{};positive:=0;abstain:=0
 for i,name:=range modes{
  m,ok:=entries[i].(map[string]any);if !ok{return Result{},errors.New("MODE_NOT_OBJECT")}
  if err:=exact(m,modeFields);err!=nil{return Result{},err}
  mode,_:=stringValue(m,"mode");if mode!=name{return Result{},errors.New("MODE_SEQUENCE_NOT_CANONICAL")}
  for _,key:=range []string{"transformed_rgb_sha256","frame0_sha256","frame47_sha256","retained_source_h264_sha256"}{
   if _,err:=digestField(m,key);err!=nil{return Result{},err}
  }
  source,err:=digestField(m,"retained_source_h264_sha256");if err!=nil||source!=h{return Result{},errors.New("MODE_SOURCE_MEDIA_MISMATCH")}
  admitted,err:=boolValue(m,"source_camera_profile_admitted");if err!=nil||admitted!=(name=="identity"){return Result{},errors.New("FORGED_CAMERA_ADMISSION")}
  status,_:=stringValue(m,"observer_status")
  if status!="VISUAL_FEATURES_UNCALIBRATED"&&status!="ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT"{return Result{},errors.New("INVALID_OBSERVER_STATUS")}
  unique,err:=intValue(m,"observed_unique_frames");if err!=nil||unique>48{return Result{},errors.New("INVALID_FRAME_COUNT")}
  detected:=status=="VISUAL_FEATURES_UNCALIBRATED"
  reported,err:=boolValue(m,"observer_accepted_unsupported_camera_color");if err!=nil||reported!=(detected&&!admitted){return Result{},errors.New("SOURCE_RISK_FLAG_DRIFT")}
  labels,err:=typedStrings(m,"observer_candidate_event_labels");if err!=nil{return Result{},err}
  causes,err:=typedStrings(m,"abstention_reasons");if err!=nil{return Result{},err}
  if detected{
   if len(labels)==0||len(causes)!=0{return Result{},errors.New("DETECTION_EVIDENCE_NOT_COHERENT")}
   positive++
  }else{
   if len(labels)!=0||len(causes)==0{return Result{},errors.New("ABSTENTION_EVIDENCE_NOT_COHERENT")}
   abstain++
  }
  if name=="identity"&&!detected{return Result{},errors.New("ORIGINAL_POSITIVE_REGRESSION")}
  if (name=="static_image_corner_flicker"||name=="reverse_frame_order")&&detected{return Result{},errors.New("SOURCE_NEGATIVE_CONTROL_FAIL")}
  verdict:="UNKNOWN_UNADMITTED_CAMERA_OR_COLOR"
  if admitted&&detected{verdict="ADMITTED_SOURCE_ORIGINAL_VISIBLE_FEATURES_ONLY"}
  if !admitted&&detected{verdict="HARD_RED_OBSERVER_OOD_FALSE_APPROVAL";risks=append(risks,name)}
  rows=append(rows,map[string]any{"mode":name,"admission":verdict,
   "raw_observer_status":status,"source_profile_admitted":admitted,
   "raw_observer_is_visual_positive":detected,
   "transformed_rgb_sha256":m["transformed_rgb_sha256"],
   "not_physical_or_semantic_truth":true})
 }
 if strings.Join(risks,"/")!=strings.Join(riskList,"/"){return Result{},errors.New("SOURCE_OOD_RISK_LIST_DRIFT")}
 sum:=sha256.Sum256(raw)
 return Result{Report:map[string]any{
  "schema":"scp.r09.exact_original_camera_admission_gate.v0",
  "rights":rights,"actor":actor,"original_source_h264_sha256":h,
  "challenge_sha256":hex.EncodeToString(sum[:]),
  "source_original_run":sourceRun,"pinned_observer_pr":sourcePR,
  "admission_policy":"EXACT_ORIGINAL_SOURCE_CAMERA_AND_COLOR_ONLY",
  "source_provenance_security":"SOURCE_PINNED_NOT_CRYPTOGRAPHIC_CAPTURE_ATTESTATION",
  "count_checked_transforms":len(entries),
  "camera_profile_only_positives":1,
  "raw_model_positive_modes_count":positive,
  "raw_model_abstained_modes_count":abstain,
  "out_of_profile_unsupported_visual_positives":risks,
  "scientific_status":func()string{if len(risks)>0{return "HARD_RED_OOD_OBSERVER_ACCEPTANCE"};return "CAMERA_ADMISSION_NOT_GENERAL_PERCEPTION"}(),
  "per_treatment":rows,
  "body_anatomy_or_identity_acceptance":"HOLD",
  "source_camera_inferred_from_images":false,
 }},nil
}
func main(){
 in:=flag.String("in","","actual source-original R08 visual challenge JSON")
 out:=flag.String("out","","new source-camera admission receipt JSON")
 flag.Parse()
 if *in==""||*out==""||*in==*out{fmt.Fprintln(os.Stderr,"usage: -in source-challenge -out new-receipt");os.Exit(2)}
 f,err:=os.Open(*in);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 defer f.Close()
 raw,err:=io.ReadAll(io.LimitReader(f,(1<<20)+1))
 if err!=nil||len(raw)>1<<20{fmt.Fprintln(os.Stderr,"INPUT_READ_BUDGET");os.Exit(1)}
 result,err:=evaluate(raw);if err!=nil{fmt.Fprintln(os.Stderr,"INPUT_NOT_ADMITTED:",err);os.Exit(1)}
 payload,err:=json.MarshalIndent(result.Report,"","  ");if err!=nil{panic(err)}
 d,err:=os.OpenFile(*out,os.O_CREATE|os.O_EXCL|os.O_WRONLY,0600);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
 defer d.Close()
 if _,err:=d.Write(append(payload,'\n'));err!=nil{panic(err)}
 list:=result.Report["out_of_profile_unsupported_visual_positives"].([]string)
 sort.Strings(list)
 fmt.Println("R09_SCOPED_CAMERA_ADMISSION_RETAINS_HARD_RED",result.Report["actor"],"ood_false_positives",list)
}
