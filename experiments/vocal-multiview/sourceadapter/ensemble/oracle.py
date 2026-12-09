#!/usr/bin/env python3
"""Independent exact Fraction and PCM/SHA oracle for the 3-source R11-B timeline.
Not an anatomy, articulation, speaker identity, auditory or AI source critic.
"""
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import wave


def verify(receipt: dict, directory: Path) -> int:
    assert receipt['schema'] == 'vocal_ensemble_timeline.v0'
    assert receipt['classification'] == 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'
    assert receipt['result'] == 'PASS_SYNTHETIC_CAUSAL_ENSEMBLE_ONLY'
    assert receipt['scene_id'] == 'original_synthetic_overlap'
    assert receipt['sample_rate_hz'] == 48000
    assert receipt['duration_samples'] == 192000
    assert receipt['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE'
    src = receipt['sources']; assert len(src) == 3
    assert [s['actor_id'] for s in src] == ['alpha','beta','gamma']
    assert [(s['source_start_sample'],s['source_duration_samples'],s['state_semantics']) for s in src] == [(0,96000,'sample_end'),(4800,144000,'sample_start'),(24000,48000,'sample_end')]
    hashes=[]
    for s in src:
        assert s['actor_id']==s['source_id']
        assert s['source_version']=='mock_v1'
        assert s['state_cadence_samples']==240
        p=directory/(s['actor_id']+'.wav')
        blob=p.read_bytes()
        digest=hashlib.sha256(blob).hexdigest()
        assert digest==s['wav_sha256']
        hashes.append(digest)
        with wave.open(str(p),'rb') as f:
            assert (f.getframerate(),f.getnframes(),f.getsampwidth(),f.getnchannels())==(48000,s['source_duration_samples'],2,1)
            assert any(f.readframes(f.getnframes()))
    assert len(set(hashes))==3
    assert len(receipt['sweeps'])==3
    frame_count=0
    for sweep in receipt['sweeps']:
        n,d=sweep['rate']['fps_num'],sweep['rate']['fps_den']
        assert (n,d) in ((20,1),(30000,1001),(60000,1001))
        length=Fraction(192000*n,48000*d)
        expected_frames=(length.numerator+length.denominator-1)//length.denominator
        assert len(sweep['frames'])==expected_frames
        for i,frame in enumerate(sweep['frames']):
            target=Fraction(i*48000*d,n)
            sample=target.numerator//target.denominator
            assert frame['frame_index']==i
            assert frame['global_sample']==sample<192000
            assert len(frame['actors'])==3
            for s,observed in zip(src,frame['actors']):
                assert observed['actor_id']==s['actor_id']
                assert observed['source_id']==s['source_id']
                assert observed['scientific_status']=='SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE'
                local=sample-s['source_start_sample']
                if local<0:
                    assert observed['status']=='NOT_STARTED'
                    assert observed['local_start_sample'] is None
                    assert observed['state_sample_index'] is None
                    assert observed['state_effective_sample'] is None
                    assert observed['state_age_samples'] is None
                elif local>=s['source_duration_samples']:
                    assert observed['status']=='ENDED'
                    assert observed['local_start_sample'] is None
                    assert observed['state_sample_index'] is None
                    assert observed['state_effective_sample'] is None
                    assert observed['state_age_samples'] is None
                else:
                    assert observed['local_start_sample']==local
                    adjusted=local - (1 if s['state_semantics']=='sample_end' else 0)
                    if adjusted<0:
                        assert observed['status']=='HOLD_NO_PRIOR_SOURCE_STATE'
                        assert observed['state_sample_index'] is None
                        assert observed['state_effective_sample'] is None
                        assert observed['state_age_samples'] is None
                    else:
                        index=(adjusted//240)*240
                        effective=index+(1 if s['state_semantics']=='sample_end' else 0)
                        age=local-effective
                        assert observed['status']=='READY_CAUSAL_SOURCE_STATE'
                        assert observed['state_sample_index']==index
                        assert observed['state_effective_sample']==effective
                        assert observed['state_age_samples']==age
                        assert 0<=age<240
            frame_count+=1
    return frame_count

def assert_rejects(label, modified, directory):
    try:
        verify(modified,directory)
    except AssertionError:
        return
    raise AssertionError('oracle failed negative: '+label)

def main():
    if len(sys.argv)!=3:raise SystemExit('usage: oracle.py <ensemble.json> <wave-dir>')
    receipt=json.loads(Path(sys.argv[1]).read_text())
    directory=Path(sys.argv[2])
    n=verify(receipt,directory)
    wrong=copy.deepcopy(receipt); wrong['sweeps'][1]['frames'][3]['global_sample']+=1
    assert_rejects('one-sample drift',wrong,directory)
    wrong=copy.deepcopy(receipt); wrong['sweeps'][0]['frames'][10]['actors'][2]['status']='READY_CAUSAL_SOURCE_STATE'
    assert_rejects('future borrowed from postprocessed gamma start',wrong,directory)
    wrong=copy.deepcopy(receipt); wrong['sources'][1]['source_id']='alpha'
    assert_rejects('source ID confusion',wrong,directory)
    wrong=copy.deepcopy(receipt); wrong['sources'][2]['wav_sha256']='0'*64
    assert_rejects('WAV substitution',wrong,directory)
    print(f'PASS_FRACTION_ENSEMBLE_ORACLE sources=3 exact_frames={n} negative_controls=4 scientific_claims=NOT_QUALIFIED')

if __name__=='__main__':main()
