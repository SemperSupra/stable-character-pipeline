#!/usr/bin/env python3
"""Generate bounded PCM mutation controls from an actual native Go scene WAV.
Not a sound model. All assets are original synthetic and ephemeral.
"""
if not __debug__:raise RuntimeError('optimized Python disables PCM negative controls')
import json
from pathlib import Path
import struct
import sys
import wave

def main(root):
    root=Path(root)
    with wave.open(str(root/'mixed.wav'),'rb') as f:
        assert (f.getnframes(),f.getframerate(),f.getnchannels(),f.getsampwidth())==(192000,48000,1,2)
        s=list(struct.unpack('<192000h',f.readframes(192000)))
    expected=json.loads((root/'frozen-original-markers.json').read_text())['markers']
    dest=root/'mutants';dest.mkdir(mode=0o700,exist_ok=False)
    def save(name,pcm):
        with wave.open(str(dest/(name+'.wav')),'wb') as f:
            f.setparams((1,2,48000,0,'NONE','not compressed'))
            f.writeframes(struct.pack('<192000h',*pcm))
    # Preserve the measured native alimiter latency and only modify one actor.
    lag=sorted([next(i for i,v in enumerate(s[max(0,m['source_start_sample']+m['local_marker_sample']):],start=m['source_start_sample']+m['local_marker_sample']) if abs(v)>3000)-m['source_start_sample']-m['local_marker_sample'] for m in expected])[1]
    assert 0<=lag<=480
    second=expected[1];third=expected[2]
    c=s.copy();start=second['source_start_sample']+second['local_marker_sample']+lag
    c[start:start+480]=[0]*480;save('beta_muted',c)
    c=s.copy();start=third['source_start_sample']+third['local_marker_sample']+lag
    c[start:start+480]=[0]*480;c[start+960:start+1440]=[10000]*480;save('gamma_shifted_20ms',c)
    c=s.copy();c[170000:170480]=[8000]*480;save('phantom_fourth_actor',c)
    c=s.copy();stB=second['source_start_sample']+second['local_marker_sample']+lag
    c[stB:stB+480]=[10000]*480;c[start:start+480]=[7000]*480;save('actor_signature_swapped',c)
    print(f'PASS_SYNTHETIC_ADVERSARIAL_MUTANTS 4 source-local perturbations measured_common_latency_samples={lag} pipeline_version_dependent=true')
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: mutants.py <root>')
    main(sys.argv[1])
