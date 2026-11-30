"""R05 independent real PCM16 waveform-onset observer; no producer import, no truth.
No speech, vocal identity, phoneme, respiratory physiology or swallowing inference.
"""
import argparse
import hashlib
import io
import json
import math
import struct
import wave
from pathlib import Path

RATE=48000
SAMPLES=96000
BUCKET=120
SOUND_THRESHOLD=0.012

def inspect_wav(data):
 if len(data)>500000:raise ValueError("AUDIO_BUDGET")
 try:
  with wave.open(io.BytesIO(data),"rb") as w:
   if w.getnchannels()!=1 or w.getframerate()!=RATE or w.getsampwidth()!=2 or w.getnframes()!=SAMPLES or w.getcomptype()!="NONE":
    raise ValueError("UNSUPPORTED_PCM_SOURCE")
   pcm=w.readframes(SAMPLES)
   if len(pcm)!=SAMPLES*2:raise ValueError("TRUNCATED_PCM")
 except (EOFError,wave.Error,struct.error) as e:
  raise ValueError("INVALID_WAVE_HEADER") from e
 values=struct.unpack("<"+str(SAMPLES)+"h",pcm)
 peak=max(abs(v) for v in values)
 if peak>32000:raise ValueError("AUDIO_CLIPPING")
 rms=[]
 for start in range(0,SAMPLES,BUCKET):
  v=values[start:start+BUCKET]
  e=math.sqrt(sum(float(x)*x for x in v)/len(v))/32768
  rms.append(e)
 return rms,peak

def detect(rms):
 active=[r>=SOUND_THRESHOLD for r in rms]
 # Allow a single acoustic analysis window to dip below threshold.
 for i in range(1,len(active)-1):
  if active[i-1] and active[i+1]:active[i]=True
 groups=[]
 start=None
 for i,on in enumerate(active+[False]):
  if on and start is None:start=i
  if not on and start is not None:
   end=i
   if end-start>=4:
    groups.append((start*BUCKET,end*BUCKET,max(rms[start:end])))
   start=None
 return groups

def observe(data):
 rms,peak=inspect_wav(data)
 bands=detect(rms)
 return {
  "schema":"scp.r05.waveform_only_acoustic_observations.v0",
  "rights":"ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC",
  "status":"AUDIO_EVENT_TIMING_OBSERVED_UNCLASSIFIED" if bands else "ABSTAIN_SILENT_OR_NONDETECTABLE",
  "source_type":"ACTUAL_48KHZ_PCM16_MONO_WAV_BYTES",
  "wav_sha256":hashlib.sha256(data).hexdigest(),
  "audio_hz":RATE,"duration_samples":SAMPLES,
  "bucket_samples":BUCKET,"energy_threshold_unitless":SOUND_THRESHOLD,
  "peak_pcm16":peak,
  "events":[
   {"id":"observed_%02d"%(i+1),"start_sample":start,"end_sample":end,
    "peak_rms":round(ampl,6),"origin":"inferred_from_pcm_energy","semantic_label":"UNKNOWN"}
   for i,(start,end,ampl) in enumerate(bands)],
  "abstention_or_limits":[
    "AUDIO_ONLY_EVENTS_NO_UNIQUE_ACTION_IDENTITY",
    "NO_PERSON_OR_VOICE_IDENTITY",
    "NO_SWALLOW_OR_BREATH_PHYSIOLOGY_INFERRED",
    "NO_PHONEME_OR_TTS_RECOGNITION",
    "NO_SOURCE_EVENT_SCRIPT_OBSERVED"]
 }
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--wav",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 if a.out.exists() or a.wav.resolve()==a.out.resolve():raise SystemExit("OUTPUT_MUST_BE_NEW")
 raw=a.wav.read_bytes()
 result=observe(raw)
 a.out.write_text(json.dumps(result,indent=2)+"\n")
 print("R05_REAL_PCM_ONLY_OBSERVER",result["status"],"detected",len(result["events"]),"sha256",result["wav_sha256"])
if __name__=="__main__":main()
