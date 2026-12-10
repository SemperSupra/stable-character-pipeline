#!/usr/bin/env python3
"""Independent disposable Python inspector of authentic native Go scene CLI output.
Checks source SHA, v1/v2 event sample metadata, actual PCM16 rendered stems,
and cross-language native scene.Plan canonical digest; not physiology or speech.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables audio admission assertions')
import hashlib
import json
from pathlib import Path
import sys
import wave

def sha(blob):return hashlib.sha256(blob).hexdigest()
def check(root):
    root=Path(root)
    audio=root/'mock-wavs'
    expected=json.loads((root/'frozen-original-sources.json').read_text())
    actual_hashes={p['actor_id']:p['wav_sha256'] for p in expected}
    for key in ('alpha','beta','gamma'):
        blob=(audio/(key+'.wav')).read_bytes()
        assert sha(blob)==actual_hashes[key],('source hash',key)
        with wave.open(str(audio/(key+'.wav')),'rb') as w:
            assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(48000,1,2)
    digest=[]
    for kind in ('v1','v2'):
        manifest=json.loads((root/(kind+'-scene')/'manifest.json').read_text())
        bridge=json.loads((root/(kind+'-scene')/'receipt.json').read_text())
        native=json.loads((root/(kind+'.plan.json')).read_text())
        rendered=json.loads((root/(kind+'.render.json')).read_text())
        assert manifest['schema']=='scene_audio.'+kind
        assert manifest['id']==bridge['scene_id']==native['scene_id']==rendered['scene_id']=='original_synthetic_overlap'
        assert bridge['source_count']==len(manifest['tracks'])==3
        assert bridge['manifest_sha256']==native['manifest_sha256']==rendered['manifest_sha256']
        assert manifest['sample_rate_hz']==bridge['source_pcm_rate']==48000
        assert manifest['duration_ms']==4000 and manifest['channels']==1
        assert manifest['classification']==bridge['classification']=='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'
        assert bridge['scientific_status']=='SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE'
        assert [(x['id'],x['start_ms'],x['duration_ms'],x['sha256']) for x in manifest['tracks']]==[
            ('alpha',0,2000,actual_hashes['alpha']),
            ('beta',100,3000,actual_hashes['beta']),
            ('gamma',500,1000,actual_hashes['gamma'])]
        assert len(manifest['events'])==(3 if kind=='v1' else 5)
        for actor, start, event in zip(('alpha','beta','gamma'),(0,4800,24000),manifest['events'][:3]):
            assert event['track_id']==event['entity_id']==actor
            assert event['time_ms']==start//48
            if kind=='v1':assert 'time_sample' not in event
            else:assert event['time_sample']==start
        if kind=='v2':
            assert [(e['time_sample'],e['time_ms']) for e in manifest['events'][3:]]==[(52000,1083),(70000,1458)]
            assert [e['entity_id'] for e in manifest['events'][3:]]==['gamma','beta']
        path=root/(kind+'.mixed.wav')
        with wave.open(str(path),'rb') as w:
            assert (w.getframerate(),w.getnframes(),w.getnchannels(),w.getsampwidth())==(48000,192000,1,2)
            pcm=w.readframes(w.getnframes())
            assert pcm!=b'\0'*len(pcm)
        h=sha(path.read_bytes());digest.append(h)
        assert h==rendered['output_sha256'] and rendered['output_bytes']==path.stat().st_size
        print(f'PASS_SCENE_{kind.upper()} native_scene_sha={native["manifest_sha256"]} mixed_wav_sha={h} events={len(manifest["events"])}')
    assert digest[0]==digest[1], 'event metadata must not change unchanged audio mix'
    print('PASS_R13_A_SOURCE_SCENE_GO_V1_V2 original=3 actor_tracks exact_cues=2 pcm_samples=192000 v1_v2_audio_identical=TRUE')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: oracle.py <root_with_wavs/manifests/native_receipts>')
    check(sys.argv[1])
