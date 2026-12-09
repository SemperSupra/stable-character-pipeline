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
import importlib.util

# Never let -O erase this oracle's assertions; fail closed at import time.
if not __debug__:
    raise RuntimeError('optimized Python disables oracle evidence checks')

EXPECTED_RATES = ((20,1), (30000,1001), (60000,1001))
def exact_int(value):
    return type(value) is int

def optional_int(value):
    return value is None or exact_int(value)

import wave

# Reuse the exact already-qualified parser and canonical PCM checker.
# Load by file location, not the current working directory or a same-named module.
_helper_path = Path(__file__).resolve().parents[1] / "rationalrdte" / "oracle.py"
_helper_spec = importlib.util.spec_from_file_location("r11a_admission_helpers", _helper_path)
_helpers = importlib.util.module_from_spec(_helper_spec)
_helper_spec.loader.exec_module(_helpers)
parse_document = _helpers.parse_document
verify_pcm = _helpers.verify_pcm
require = _helpers.require
exact_keys = _helpers.exact_keys

RECEIPT_KEYS = {"schema", "classification", "scene_id", "sample_rate_hz",
                "duration_samples", "scientific_status", "result", "sources", "sweeps"}
SOURCE_KEYS = {"actor_id", "source_id", "source_version", "wav_sha256",
               "source_start_sample", "source_duration_samples", "state_semantics", "state_cadence_samples"}
ACTOR_KEYS = {"actor_id", "source_id", "status", "local_start_sample", "state_sample_index",
              "state_effective_sample", "state_age_samples", "scientific_status"}

def require_shapes(receipt):
    # Closed exact versioned receipt schema from the original Go producer.
    exact_keys(receipt, RECEIPT_KEYS, "ensemble")
    require(type(receipt["sources"]) is list, "JSON_SHAPE:sources")
    for source in receipt["sources"]:
        exact_keys(source, SOURCE_KEYS, "source")
    require(type(receipt["sweeps"]) is list, "JSON_SHAPE:sweeps")
    for sweep in receipt["sweeps"]:
        exact_keys(sweep, {"rate", "frames"}, "cell")
        exact_keys(sweep["rate"], {"fps_num", "fps_den"}, "rate")
        require(type(sweep["frames"]) is list, "JSON_SHAPE:frames")
        for frame in sweep["frames"]:
            exact_keys(frame, {"frame_index", "global_sample", "actors"}, "frame")
            require(type(frame["actors"]) is list, "JSON_SHAPE:actors")
            for actor in frame["actors"]:
                exact_keys(actor, ACTOR_KEYS, "actor")


def verify(receipt: dict, directory: Path) -> int:
    require_shapes(receipt)
    assert isinstance(receipt, dict)
    assert all(exact_int(receipt[k]) for k in ('sample_rate_hz', 'duration_samples'))
    assert isinstance(receipt['sources'], list) and len(receipt['sources']) == 3
    for s in receipt['sources']:
        assert all(exact_int(s[k]) for k in ('source_start_sample', 'source_duration_samples', 'state_cadence_samples'))
    assert isinstance(receipt['sweeps'], list) and len(receipt['sweeps']) == len(EXPECTED_RATES)
    found_rates = []
    for sweep in receipt['sweeps']:
        assert isinstance(sweep, dict) and isinstance(sweep['rate'], dict)
        fps = sweep['rate']
        assert exact_int(fps['fps_num']) and exact_int(fps['fps_den'])
        found_rates.append((fps['fps_num'], fps['fps_den']))
        assert isinstance(sweep['frames'], list)
        for frame in sweep['frames']:
            assert exact_int(frame['frame_index']) and exact_int(frame['global_sample'])
            assert isinstance(frame['actors'], list)
            for actor in frame['actors']:
                assert all(optional_int(actor[k]) for k in ('local_start_sample','state_sample_index','state_effective_sample','state_age_samples'))
    assert sorted(found_rates) == sorted(EXPECTED_RATES), 'missing, repeated, or unexpected rate'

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
        require(verify_pcm(blob, s['source_duration_samples']) == s['source_duration_samples'], 'PCM_SAMPLE_COUNT')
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
    require(frame_count == 440, 'ENSEMBLE_FRAME_TOTAL')
    return frame_count

def assert_rejects(label, modified, directory):
    try:
        verify(modified,directory)
    except AssertionError:
        return
    raise AssertionError('oracle failed negative: '+label)

def main():
    if len(sys.argv)!=3:raise SystemExit('usage: oracle.py <ensemble.json> <wave-dir>')
    receipt=parse_document(Path(sys.argv[1]).read_bytes())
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
