#!/usr/bin/env python3
"""Independent Python sample-level oracle for actual native Go scene render.
FFmpeg may add bounded COMMON pipeline latency: this must be measured, not hidden.
No protected source or biological/acoustic correctness is inferred.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables independent PCM observer assertions')
import hashlib
import json
from pathlib import Path
import struct
import sys
import wave

def digest(blob):return hashlib.sha256(blob).hexdigest()
def groups(samples):
    found=[]; start=None;end=None;peak=0
    for i,x in enumerate(samples):
        a=abs(x)
        if a>=3000:
            if start is None:start=i;peak=0
            end=i+1
            peak=max(peak,a)
        elif start is not None and i-end>8:
            if end-start>=420:found.append((start,end,peak))
            start=None;end=None;peak=0
    if start is not None and end-start>=420:found.append((start,end,peak))
    return found

def verify(base):
    base=Path(base)
    expected=json.loads((base/'frozen-original-markers.json').read_text())
    manufactured=json.loads((base/'mock-fixtures'/'expected-generated.json').read_text())
    assert expected==manufactured, 'fixture drift from independent golden'
    scene=json.loads((base/'mock-fixtures'/'scene.json').read_text())
    plan=json.loads((base/'scene.plan.json').read_text())
    render=json.loads((base/'scene.render.json').read_text())
    inspected=json.loads((base/'critic.receipt.json').read_text())
    assert scene['schema']=='scene_audio.v1' and scene['classification']=='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'
    assert scene['id']==expected['scene_id']==inspected['scene_id']==plan['scene_id']==render['scene_id']
    assert (scene['sample_rate_hz'],scene['duration_ms'],scene['channels'])==(48000,4000,1)
    assert [(t['id'],t['start_ms'],t['duration_ms']) for t in scene['tracks']]==[('alpha',0,2000),('beta',100,3000),('gamma',500,1000)]
    assert [(x['entity_id'],x['track_id'],x['time_ms']) for x in scene['events']]==[(a,a,s) for a,s in [('alpha',0),('beta',100),('gamma',500)]]
    canonical=json.dumps(scene,separators=(',',':'),ensure_ascii=False).encode()
    assert digest(canonical)==plan['manifest_sha256']==render['manifest_sha256'], 'native Go plan does not match canonical source'
    assert inspected['schema']=='vocal_rendered_pcm_cue_critic.v0'
    assert inspected['status']=='PASS_ORIGINAL_SYNTHETIC_ACTOR_MARKERS_ONLY'
    assert inspected['classification']=='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL' and inspected['scientific_status']=='NOT_QUALIFIED'
    assert inspected['audible_quality']=='NOT_MEASURED'
    assert type(inspected['common_pipeline_latency_samples']) is int
    markers=expected['markers']; assert [m['actor_id'] for m in markers]==['alpha','beta','gamma']
    for i,m in enumerate(markers):
        p=base/'mock-fixtures'/(m['actor_id']+'.wav');b=p.read_bytes()
        assert digest(b)==m['wav_sha256']==scene['tracks'][i]['sha256']==plan['assets'][i]['sha256']
        with wave.open(str(p),'rb') as f:assert (f.getframerate(),f.getnframes(),f.getnchannels(),f.getsampwidth())==(48000,m['source_duration_samples'],1,2)
    mixed=base/'mixed.wav'; b=mixed.read_bytes()
    assert digest(b)==render['output_sha256']==inspected['rendered_wav_sha256']
    with wave.open(str(mixed),'rb') as f:
        assert (f.getframerate(),f.getnframes(),f.getnchannels(),f.getsampwidth())==(48000,192000,1,2)
        pcm=struct.unpack('<192000h',f.readframes(192000))
    found=groups(pcm);assert len(found)==3,found
    lats=[g[0]-m['source_start_sample']-m['local_marker_sample'] for g,m in zip(found,markers)]
    latency=sorted(lats)[1]
    assert 0<=latency<=expected['max_common_latency_samples']
    assert latency==inspected['common_pipeline_latency_samples']
    assert len(inspected['observations'])==3
    for i,(m,g,obs) in enumerate(zip(markers,found,inspected['observations'])):
        assert obs['actor_id']==m['actor_id']
        assert obs['expected_start_sample']==m['source_start_sample']+m['local_marker_sample']
        assert (obs['observed_start_sample'],obs['observed_peak_abs_pcm'],obs['observed_width_samples'])==g[:1]+(g[2],g[1]-g[0])
        assert obs['relative_latency_samples']==lats[i]-latency
        assert abs(lats[i]-latency)<=expected['max_relative_jitter_samples']
        assert abs(g[1]-g[0]-m['width_samples'])<=20
    peakratios=[g[2]/found[0][2] for g in found[1:]]
    for i,v in enumerate(peakratios,1):
        want=markers[i]['amplitude']/markers[0]['amplitude']
        assert abs(v/want-1)<=0.12
    print(f'PASS_INDEPENDENT_RENDERED_PCM sources=3 actual_native_markers=3 measured_common_latency_samples={latency} approx_ms={latency/48:.3f} source_hashes_and_native_plan_match=true no_anatomical_or_audition_claim=true')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: oracle.py <root-dir>')
    verify(sys.argv[1])
