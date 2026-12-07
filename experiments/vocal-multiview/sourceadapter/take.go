package sourceadapter

// Thin R04/R10 research seam. An independent source-owner take pin and an
// independent observer pin are required. No inference of common provenance
// from coincident rates/durations, nor anatomy or actor recognition.
import (
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "fmt"
)

type TakeBinding struct {
 SceneID string `json:"scene_id"`
 TakeID string `json:"take_id"`
 EntityID string `json:"entity_id"`
 RegionID string `json:"region_id"`
 EventID string `json:"event_id"`
 SourceRevision string `json:"source_revision"`
 AudioEnvelopeSHA256 string `json:"audio_envelope_sha256"`
 VideoSHA256 string `json:"video_sha256"`
 Classification string `json:"classification"`
}
type TakeReceipt struct {
 Status string `json:"status"`
 TakeSHA256 string `json:"take_sha256"`
 ObservationSHA256 string `json:"observation_sha256"`
 SourceActorMappingStatus string `json:"source_actor_mapping_status"`
 AnatomyStatus string `json:"anatomy_status"`
 Frames []FrameReceipt `json:"frames"`
}
type videoObservation struct {
 Schema string `json:"schema"`
 Status string `json:"status"`
 Rights string `json:"rights"`
 SourceVideoSHA256 string `json:"source_video_sha256"`
 SourceInputKind string `json:"source_input_kind"`
 FrameCount int64 `json:"frame_count"`
 FPSNum int64 `json:"fps_num"`
 FPSDen int64 `json:"fps_den"`
 AudioClockHz int64 `json:"audio_clock_hz"`
 Observations []struct{
  Frame int64 `json:"frame"`
  Sample int64 `json:"sample_48khz"`
 } `json:"observations"`
}
func digest(b []byte) string { h:=sha256.Sum256(b); return hex.EncodeToString(h[:]) }
func typedDigest(v any) (string,error) { b,err:=json.Marshal(v); if err!=nil{return "",err}; return digest(b),nil }

// BindObservedTake consumes typed source-owner data plus independent SHA pins.
// The caller must obtain the take pin from the same-event producer, and the
// observation pin from the qualified independent observer, not the inputs.
// Pins establish integrity relative to that authority, not its truthfulness.
// This does not decode video or establish shared physical/acoustic causality.
func BindObservedTake(t TakeBinding, expectedTakeSHA string, e Envelope, wav,video,observation []byte, expectedSource Expectation, expectedObservationSHA string) (TakeReceipt,error) {
 var out TakeReceipt
 reject:=func(reason string)(TakeReceipt,error){return TakeReceipt{},fmt.Errorf("%s",reason)}
 if !hashPattern.MatchString(expectedTakeSHA)||!hashPattern.MatchString(expectedObservationSHA){return reject("INDEPENDENT_PIN_REQUIRED")}
 takeSHA,err:=typedDigest(t);if err!=nil||takeSHA!=expectedTakeSHA{return reject("TAKE_PIN_MISMATCH")}
 for _,id:=range []string{t.SceneID,t.TakeID,t.EntityID,t.RegionID,t.EventID}{if !idPattern.MatchString(id){return reject("TAKE_IDENTITY_REQUIRED")}}
 if len(t.SourceRevision)!=40||!regexpCommit(t.SourceRevision)||t.Classification!=Classification{return reject("TAKE_SOURCE_OR_CUSTODY")}
 envSHA,err:=typedDigest(e);if err!=nil||envSHA!=t.AudioEnvelopeSHA256{return reject("AUDIO_ENVELOPE_MISMATCH")}
 a,err:=Admit(e,wav,expectedSource);if err!=nil{return reject("AUDIO_ADMISSION_REJECTED")}
 if len(video)==0||len(video)>8*1024*1024||digest(video)!=t.VideoSHA256{return reject("VIDEO_BYTES_MISMATCH")}
 if len(observation)==0||len(observation)>1024*1024||digest(observation)!=expectedObservationSHA{return reject("OBSERVATION_PIN_MISMATCH")}
 var o videoObservation
 if err:=json.Unmarshal(observation,&o);err!=nil{return reject("OBSERVATION_INVALID")}
 if o.Schema!="scp.r04.original_video_image_observation.v0"||o.Status!="IMAGE_VIDEO_DERIVED_UNCALIBRATED"||o.Rights!="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"||o.SourceInputKind!="ACTUAL_H264_RGB_FRAMES_NOT_SOURCE_SCRIPT"||o.SourceVideoSHA256!=t.VideoSHA256{return reject("OBSERVATION_PROVENANCE_OR_ABSTENTION")}
 if o.FrameCount!=48||o.FPSNum!=24||o.FPSDen!=1||o.AudioClockHz!=48000||e.AudioSamples!=96000||len(o.Observations)!=48{return reject("OBSERVATION_CLOCK_OR_DURATION")}
 frames:=make([]FrameReceipt,0,48)
 for i,row:=range o.Observations{
  r,err:=a.FrameAt(int64(i),24,1)
  if err!=nil||row.Frame!=int64(i+1)||row.Sample!=r.FrameStartSample{return reject("OBSERVATION_FRAME_CLOCK")}
  frames=append(frames,r)
 }
 out=TakeReceipt{Status:"PASS_PINNED_SYNTHETIC_TAKE_BINDING_ONLY",TakeSHA256:takeSHA,ObservationSHA256:expectedObservationSHA,SourceActorMappingStatus:"SOURCE_DECLARED_NOT_INDEPENDENTLY_OBSERVED",AnatomyStatus:"NOT_MEASURED",Frames:frames}
 return out,nil
}
func regexpCommit(s string)bool{for _,c:=range s{if !((c>='0'&&c<='9')||(c>='a'&&c<='f')){return false}};return true}
