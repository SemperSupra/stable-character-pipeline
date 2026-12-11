#!/usr/bin/env python3
"""Original synthetic quiet 48k one-track two-pulse source. No voice or private material."""
import argparse, hashlib, json, os, struct, wave
from pathlib import Path

def make(root):
    p=Path(root); p.mkdir(parents=True,exist_ok=False)
    frames=96000
    pcm=[0]*frames
    for start in (4800,95760):
        for k in range(240): pcm[start+k]=10000
    wav=p/'dry.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(48000)
        f.writeframes(struct.pack('<%dh'%frames,*pcm))
    sha=hashlib.sha256(wav.read_bytes()).hexdigest()
    m={'schema':'scene_audio.v1','id':'original_latency_doe','classification':'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL','duration_ms':2000,'sample_rate_hz':48000,'channels':1,'tracks':[{'id':'one','category':'human_voice','asset':'dry.wav','sha256':sha,'start_ms':0,'offset_ms':0,'duration_ms':2000,'gain_db':0,'fade_in_ms':0,'fade_out_ms':0}],'events':[{'id':'first','track_id':'one','entity_id':'fictional_latency_source','kind':'synthetic_marker','time_ms':100,'position_m':[0,0,0]},{'id':'end','track_id':'one','entity_id':'fictional_latency_source','kind':'synthetic_marker','time_ms':1995,'position_m':[0,0,0]}]}
    (p/'scene.json').write_text(json.dumps(m,separators=(',',':'))+'\n')
    print(json.dumps({'wav_sha256':sha,'source_samples':frames,'source_pulses':[4800,95760],'schema':'vocal_latency_doe.v0'}))

if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('out');make(q.parse_args().out)
