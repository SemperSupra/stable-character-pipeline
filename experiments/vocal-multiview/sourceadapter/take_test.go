package sourceadapter

import (
 "encoding/json"
 "strings"
 "testing"
)

// Test-only fabricated observer receipts and video bytes, NOT decoded media.
func takeFixture(t *testing.T)(TakeBinding,Envelope,[]byte,[]byte,videoObservation,Expectation){
 t.Helper()
 e,wav,x:=synthetic(t,96000,End)
 video:=[]byte("mock take a video bytes")
 envSHA,err:=typedDigest(e);if err!=nil{t.Fatal(err)}
 binding:=TakeBinding{SceneID:"scene_a",TakeID:"take_a",EntityID:"actor_a",RegionID:"mouth",EventID:"vocal_start",SourceRevision:strings.Repeat("a",40),AudioEnvelopeSHA256:envSHA,VideoSHA256:digest(video),Classification:Classification}
 var o videoObservation
 o.Schema="scp.r04.original_video_image_observation.v0"
 o.Status="IMAGE_VIDEO_DERIVED_UNCALIBRATED"
 o.Rights="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
 o.SourceInputKind="ACTUAL_H264_RGB_FRAMES_NOT_SOURCE_SCRIPT"
 o.SourceVideoSHA256=binding.VideoSHA256
 o.FrameCount=48;o.FPSNum=24;o.FPSDen=1;o.AudioClockHz=48000
 for i:=int64(0);i<48;i++{o.Observations=append(o.Observations,struct{Frame int64 `json:"frame"`;Sample int64 `json:"sample_48khz"`}{i+1,i*2000})}
 return binding,e,wav,video,o,x
}
func TestTakeBindingCausal24FPS(t *testing.T){
 b,e,wav,video,o,x:=takeFixture(t)
 pin,_:=typedDigest(b);obs,_:=json.Marshal(o)
 r,err:=BindObservedTake(b,pin,e,wav,video,obs,x,digest(obs))
 if err!=nil{t.Fatal(err)}
 if len(r.Frames)!=48||r.Frames[0].Status!=HoldNoInitial||r.Frames[0].StateSampleIndex!=nil||r.AnatomyStatus!="NOT_MEASURED"{t.Fatalf("invalid initial evidence: %+v",r)}
 f:=r.Frames[1]
 if f.FrameStartSample!=2000||f.StateEffectiveSample==nil||*f.StateEffectiveSample!=1921||*f.StateAgeSamples!=79||r.Frames[47].FrameStartSample!=94000{t.Fatalf("bad 24fps causal projection: %+v",f)}
}
func TestTakeBindingRejectsCrossTakeAndStateForgery(t *testing.T){
 b,e,wav,video,o,x:=takeFixture(t)
 pin,_:=typedDigest(b);obs,_:=json.Marshal(o);op:=digest(obs)
 // Both envelopes have exactly the same WAV and duration. Legacy Admit
 // alone cannot establish source-owned state semantics or common take.
 changed:=e;changed.StateSemantics=Start
 if _,err:=Admit(changed,wav,x);err!=nil{t.Fatalf("expected old boundary witness: %v",err)}
 cases:=[]struct{name string;binding TakeBinding;env Envelope;video,observation []byte;pin,observerPin string;reason string}{}
 otherVideo:=[]byte("mock take b video bytes")
 other:=b;other.TakeID="take_b";other.VideoSHA256=digest(otherVideo)
 otherO:=o;otherO.SourceVideoSHA256=other.VideoSHA256
 otherObs,_:=json.Marshal(otherO)
 cases=append(cases,
 struct{name string;binding TakeBinding;env Envelope;video,observation []byte;pin,observerPin string;reason string}{"cross_take",other,e,otherVideo,otherObs,pin,digest(otherObs),"TAKE_PIN_MISMATCH"},
 struct{name string;binding TakeBinding;env Envelope;video,observation []byte;pin,observerPin string;reason string}{"changed_semantics",b,changed,video,obs,pin,op,"AUDIO_ENVELOPE_MISMATCH"},
 struct{name string;binding TakeBinding;env Envelope;video,observation []byte;pin,observerPin string;reason string}{"video_swap",b,e,otherVideo,obs,pin,op,"VIDEO_BYTES_MISMATCH"},
 struct{name string;binding TakeBinding;env Envelope;video,observation []byte;pin,observerPin string;reason string}{"observer_swap",b,e,video,otherObs,pin,op,"OBSERVATION_PIN_MISMATCH"})
 for _,c:=range cases{t.Run(c.name,func(t *testing.T){r,err:=BindObservedTake(c.binding,c.pin,c.env,wav,c.video,c.observation,x,c.observerPin);if err==nil||err.Error()!=c.reason||len(r.Frames)!=0{t.Fatalf("wanted %s; got %v %+v",c.reason,err,r)}})}
}
func TestTakeBindingClockAndAbstentionControls(t *testing.T){
 b,e,wav,video,o,x:=takeFixture(t)
 pin,_:=typedDigest(b)
 for _,c:=range []struct{name,reason string;mutate func(*videoObservation)}{
  {"one_sample","OBSERVATION_FRAME_CLOCK",func(v *videoObservation){v.Observations[1].Sample++}},
  {"one_frame","OBSERVATION_FRAME_CLOCK",func(v *videoObservation){v.Observations[1].Frame++}},
  {"abstain","OBSERVATION_PROVENANCE_OR_ABSTENTION",func(v *videoObservation){v.Status="ABSTAIN_INSUFFICIENT_PIXEL_EVIDENCE"}},
  {"duration","OBSERVATION_CLOCK_OR_DURATION",func(v *videoObservation){v.FrameCount=47}},
 }{t.Run(c.name,func(t *testing.T){v:=o;v.Observations=append(v.Observations[:0:0],o.Observations...);c.mutate(&v);raw,_:=json.Marshal(v);r,err:=BindObservedTake(b,pin,e,wav,video,raw,x,digest(raw));if err==nil||err.Error()!=c.reason||len(r.Frames)!=0{t.Fatalf("wanted %s; got %v",c.reason,err)}})}
 b.EntityID="";pin,_=typedDigest(b);raw,_:=json.Marshal(o)
 if _,err:=BindObservedTake(b,pin,e,wav,video,raw,x,digest(raw));err==nil||err.Error()!="TAKE_IDENTITY_REQUIRED"{t.Fatalf("missing actor accepted: %v",err)}
}
