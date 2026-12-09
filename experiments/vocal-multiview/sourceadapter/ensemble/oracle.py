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


RATES = ((20,1),(30000,1001),(60000,1001))

def require(condition, label="ORACLE_CONTRACT"):
    if not condition:
        raise AssertionError(label)

def integer_fields(row, fields, nullable=()):
    for key in fields:
        require(type(row[key]) is int, "CLOCK_TYPE:"+key)
    for key in nullable:
        require(row[key] is None or type(row[key]) is int, "CLOCK_TYPE:"+key)

def coverage(sweeps):
    for cell in sweeps:
        integer_fields(cell["rate"], ("fps_num","fps_den"))
    require(sorted((x["rate"]["fps_num"],x["rate"]["fps_den"]) for x in sweeps)==sorted(RATES), "RATE_COVERAGE")

def verify(receipt: dict, directory: Path) -> int:
    require(receipt['schema'] == 'vocal_ensemble_timeline.v0')
    require(receipt['classification'] == 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL')
    require(receipt['result'] == 'PASS_SYNTHETIC_CAUSAL_ENSEMBLE_ONLY')
    require(receipt['scene_id'] == 'original_synthetic_overlap')
    require(receipt['sample_rate_hz'] == 48000)
    require(receipt['duration_samples'] == 192000)
    require(receipt['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE')
    integer_fields(receipt, ("sample_rate_hz","duration_samples"))
    coverage(receipt["sweeps"])
    src = receipt['sources']
    require(len(src) == 3)
    require([s['actor_id'] for s in src] == ['alpha','beta','gamma'])
    require([(s['source_start_sample'],s['source_duration_samples'],s['state_semantics']) for s in src] == [(0,96000,'sample_end'),(4800,144000,'sample_start'),(24000,48000,'sample_end')])
    hashes=[]
    for s in src:
        integer_fields(s, ("source_start_sample","source_duration_samples","state_cadence_samples"))
        require(s['actor_id']==s['source_id'])
        require(s['source_version']=='mock_v1')
        require(s['state_cadence_samples']==240)
        p=directory/(s['actor_id']+'.wav')
        blob=p.read_bytes()
        digest=hashlib.sha256(blob).hexdigest()
        require(digest==s['wav_sha256'])
        hashes.append(digest)
        with wave.open(str(p),'rb') as f:
            require((f.getframerate(),f.getnframes(),f.getsampwidth(),f.getnchannels())==(48000,s['source_duration_samples'],2,1))
            require(any(f.readframes(f.getnframes())))
    require(len(set(hashes))==3)
    require(len(receipt['sweeps'])==3)
    frame_count=0
    for sweep in receipt['sweeps']:
        n,d=sweep['rate']['fps_num'],sweep['rate']['fps_den']
        require((n,d) in ((20,1),(30000,1001),(60000,1001)))
        length=Fraction(192000*n,48000*d)
        expected_frames=(length.numerator+length.denominator-1)//length.denominator
        require(len(sweep['frames'])==expected_frames)
        for i,frame in enumerate(sweep['frames']):
            integer_fields(frame, ("frame_index","global_sample"))
            target=Fraction(i*48000*d,n)
            sample=target.numerator//target.denominator
            require(frame['frame_index']==i)
            require(frame['global_sample']==sample<192000)
            require(len(frame['actors'])==3)
            for s,observed in zip(src,frame['actors']):
                integer_fields(observed, (), ("local_start_sample","state_sample_index","state_effective_sample","state_age_samples"))
                require(observed['actor_id']==s['actor_id'])
                require(observed['source_id']==s['source_id'])
                require(observed['scientific_status']=='SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE')
                local=sample-s['source_start_sample']
                if local<0:
                    require(observed['status']=='NOT_STARTED')
                    require(observed['local_start_sample'] is None)
                    require(observed['state_sample_index'] is None)
                    require(observed['state_effective_sample'] is None)
                    require(observed['state_age_samples'] is None)
                elif local>=s['source_duration_samples']:
                    require(observed['status']=='ENDED')
                    require(observed['local_start_sample'] is None)
                    require(observed['state_sample_index'] is None)
                    require(observed['state_effective_sample'] is None)
                    require(observed['state_age_samples'] is None)
                else:
                    require(observed['local_start_sample']==local)
                    adjusted=local - (1 if s['state_semantics']=='sample_end' else 0)
                    if adjusted<0:
                        require(observed['status']=='HOLD_NO_PRIOR_SOURCE_STATE')
                        require(observed['state_sample_index'] is None)
                        require(observed['state_effective_sample'] is None)
                        require(observed['state_age_samples'] is None)
                    else:
                        index=(adjusted//240)*240
                        effective=index+(1 if s['state_semantics']=='sample_end' else 0)
                        age=local-effective
                        require(observed['status']=='READY_CAUSAL_SOURCE_STATE')
                        require(observed['state_sample_index']==index)
                        require(observed['state_effective_sample']==effective)
                        require(observed['state_age_samples']==age)
                        require(0<=age<240)
            frame_count+=1
    require(frame_count==440,'FRAME_TOTAL')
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
    from itertools import product
    invalid=0; valid=0
    for selection in product(range(3),repeat=3):
        changed=copy.deepcopy(receipt)
        changed["sweeps"]=[receipt["sweeps"][i] for i in selection]
        if len(set(selection))==3:
            require(verify(changed,directory)==440); valid+=1
        else:
            assert_rejects("duplicate/omitted rate",changed,directory); invalid+=1
    for key in ("sample_rate_hz","duration_samples"):
        bad=copy.deepcopy(receipt); bad[key]=float(bad[key]); assert_rejects(key,bad,directory)
    for key in ("frame_index","global_sample"):
        bad=copy.deepcopy(receipt); bad["sweeps"][0]["frames"][0][key]=False; assert_rejects(key,bad,directory)
    for key in ("source_start_sample","state_cadence_samples"):
        bad=copy.deepcopy(receipt); bad["sources"][0][key]=float(bad["sources"][0][key]); assert_rejects(key,bad,directory)
    bad=copy.deepcopy(receipt); bad["sweeps"][0]["frames"][0]["actors"][0]["local_start_sample"]=False
    assert_rejects("local clock bool",bad,directory)
    bad=copy.deepcopy(receipt); row=next(x["actors"][0] for x in bad["sweeps"][0]["frames"] if x["actors"][0]["state_age_samples"] is not None)
    row["state_age_samples"]=float(row["state_age_samples"]); assert_rejects("age float",bad,directory)
    print(f"PASS_COVERAGE_CONTROLS invalid_rate_sets={invalid} valid_permutations={valid} clock_types=8")
    print(f'PASS_FRACTION_ENSEMBLE_ORACLE sources=3 exact_frames={n} negative_controls=4 scientific_claims=NOT_QUALIFIED')

if __name__=='__main__':main()
