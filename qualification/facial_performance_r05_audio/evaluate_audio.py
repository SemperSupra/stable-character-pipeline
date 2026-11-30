"""R05 independent analytic comparison of source-only audio estimates to withheld Go truth.
This scoring job never runs in the observation process.
"""
import argparse,hashlib,json,math
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--wav",type=Path,required=True)
p.add_argument("--observations",type=Path,required=True)
p.add_argument("--truth",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
a=p.parse_args()
if a.out.exists():raise SystemExit("OUTPUT_MUST_BE_NEW")
truth=json.loads(a.truth.read_text())
obs=json.loads(a.observations.read_text())
sha=hashlib.sha256(a.wav.read_bytes()).hexdigest()
assert truth["schema"]=="scp.r05.original_acoustic_event_truth.v0"
assert truth["rights"]==obs["rights"]=="ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
assert truth["script_sha256"]==hashlib.sha256(b"fictional-acoustic-activity-script-r05-v1\n").hexdigest()
assert truth["wav_sha256"]==obs["wav_sha256"]==sha
assert obs["source_type"]=="ACTUAL_48KHZ_PCM16_MONO_WAV_BYTES"
assert truth["audio_hz"]==obs["audio_hz"]==48000
assert truth["duration_samples"]==obs["duration_samples"]==96000
assert truth["audio_kind"]=="ORIGINAL_SYNTHETIC_TONES_NO_TTS_NO_VOICE"
assert obs["status"]=="AUDIO_EVENT_TIMING_OBSERVED_UNCLASSIFIED"
expected=truth["source_events"];actual=obs["events"]
assert len(expected)==len(actual)==3,(len(expected),len(actual))
errors=[]
for e,o in zip(expected,actual):
 assert o["semantic_label"]=="UNKNOWN" and o["origin"]=="inferred_from_pcm_energy"
 assert o["start_sample"]<o["end_sample"]
 start_err=abs(e["start_sample"]-o["start_sample"])
 end_err=abs(e["end_sample"]-o["end_sample"])
 assert start_err<=1200 and end_err<=1200,("BOUNDARY_TOO_FAR",e,o,start_err,end_err)
 errors.extend([start_err,end_err])
report={
 "schema":"scp.r05.independent_pcm_inverse_vs_hidden_source.v0",
 "status":"PASS_NARROW_ORIGINAL_48KHZ_ACOUSTIC_ENVELOPE",
 "source_pcm_sha256":sha,
 "observations_sha256":hashlib.sha256(a.observations.read_bytes()).hexdigest(),
 "hidden_truth_sha256":hashlib.sha256(a.truth.read_bytes()).hexdigest(),
 "observed_event_count":len(actual),
 "max_boundary_error_samples":max(errors),
 "mean_boundary_error_samples":round(sum(errors)/len(errors),3),
 "clock_hz":48000,
 "source_kind":"SYNTHETIC_ACOUSTIC_TONES_NOT_SPEECH",
 "source_only_hidden_truth_used_for_scoring":True,
 "allowed_claims":["ACTUAL_WAV_BYTES","SOURCE_BLIND_ACOUSTIC_ENVELOPE_ONSETS","SEPARATE_SOURCE_ALIGNMENT"],
 "unverified":["SIP_OR_SWALLOW_PHYSIOLOGY","REAL_PERSON_AUDIO","VOCAL_IDENTITY","SPEECH_ASR",
   "PHONEME_VISUAL_ALIGNMENT","HUMAN_ANATOMY_OR_CONTACT","HELD_OUT_GENERALIZATION"]
}
a.out.write_text(json.dumps(report,indent=2)+"\n")
print("R05_INDEPENDENT_PCM_SOURCE_SCORE_PASS",len(actual),"max_err_samples",max(errors))
