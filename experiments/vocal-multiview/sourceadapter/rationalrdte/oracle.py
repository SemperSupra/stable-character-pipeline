#!/usr/bin/env python3
"""Independent exact-Fraction oracle for R11-A host-verified Go receipts.
No external libraries and no private source. Not an anatomy or pitch critic.
"""
import copy
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import sys


RATES = ((20,1),(24,1),(30,1),(60,1),(120,1),(25,1),(24000,1001),(30000,1001),(60000,1001),(120000,1001))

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

def verify(source: dict, result: dict, wav: bytes) -> int:
    require(result['schema'] == 'vocal_rational_clock_sweep.v0')
    require(result['classification'] == 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL')
    require(result['source_id'] == source['source_id'])
    require(result['source_version'] == source['source_version'])
    require(result['source_sha256'] == hashlib.sha256(wav).hexdigest() == source['audio_sha256'])
    require(result['source_semantics'] == source['state_semantics'])
    require(result['duration_samples'] == source['audio_samples'])
    require(result['sample_rate_hz'] == source['sample_rate_hz'] == 48000)
    require(result['cadence_samples'] == source['state_interval_samples'] == 240)
    require(result['result'] == 'PASS_SYNTHETIC_RATIONAL_CLOCK_ONLY')
    require(result['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE')
    require(len(result['sweeps']) == 10)
    coverage(result["sweeps"])
    integer_fields(source, ("audio_samples","sample_rate_hz","state_interval_samples","time_origin_sample"))
    integer_fields(result, ("duration_samples","sample_rate_hz","cadence_samples"))
    require(source["time_origin_sample"]==0,"SOURCE_ORIGIN")
    semantics = source['state_semantics']
    require(semantics in ('sample_start', 'sample_end'))
    require(len(source['state_indices']) in (400, 601))
    duration_expected = 96000 if semantics=="sample_end" else 144000
    require(source["audio_samples"]==duration_expected,"FIXTURE_DURATION")
    expected_indices=list(range(0,duration_expected+(1 if semantics=="sample_start" else 0),240))
    require(all(type(x) is int for x in source["state_indices"]) and source["state_indices"]==expected_indices,"STATE_COVERAGE")
    observed = 0
    for sweep in result['sweeps']:
        fps = sweep['rate']; n, d = fps['fps_num'], fps['fps_den']
        ratio = Fraction(n, d)
        duration = Fraction(source['audio_samples'], 48000)
        frame_count_fraction = duration * ratio
        frames_expected = (frame_count_fraction.numerator + frame_count_fraction.denominator - 1) // frame_count_fraction.denominator
        require(len(sweep['frames']) == frames_expected)
        for index, frame in enumerate(sweep['frames']):
            integer_fields(frame, ("frame_index","frame_start_sample"), ("state_sample_index","state_effective_sample","state_age_samples"))
            target = Fraction(index * 48000 * d, n)
            sample = target.numerator // target.denominator
            require(sample < source['audio_samples'])
            require(frame['schema'] == 'vocal_source_frame_receipt.v0')
            require(frame['source_id'] == source['source_id'])
            require(frame['frame_index'] == index)
            require(frame['frame_start_sample'] == sample)
            require(frame['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE')
            require(frame['clock_unit'] == 'source_pcm_sample')
            adjusted = sample - (1 if semantics == 'sample_end' else 0)
            if adjusted < 0:
                require(frame['status'] == 'HOLD_NO_PRIOR_SOURCE_STATE')
                require(frame['state_sample_index'] is None)
                require(frame['state_effective_sample'] is None)
                require(frame['state_age_samples'] is None)
            else:
                observed_index = (adjusted // 240) * 240
                effective = observed_index + (1 if semantics == 'sample_end' else 0)
                require(frame['status'] == 'READY_CAUSAL_SOURCE_STATE')
                require(frame['state_sample_index'] == observed_index)
                require(frame['state_effective_sample'] == effective)
                require(frame['state_age_samples'] == sample - effective)
                require(0 <= sample - effective < 240)
                require(observed_index in source['state_indices'])
            observed += 1
    require(observed==(1026 if semantics=='sample_end' else 1539),'FRAME_TOTAL')
    return observed


def main():
    if len(sys.argv) != 4:
        raise SystemExit('usage: oracle.py <envelope.json> <receipt.json> <wav>')
    manifest, receipt, wave = map(Path, sys.argv[1:])
    source = json.loads(manifest.read_text())
    result = json.loads(receipt.read_text())
    count = verify(source, result, wave.read_bytes())
    # The independent oracle must be sensitive to deliberate corruptions.
    shifted = copy.deepcopy(result)
    shifted['sweeps'][0]['frames'][1]['frame_start_sample'] += 1
    try:
        verify(source, shifted, wave.read_bytes())
    except AssertionError:
        pass
    else:
        raise AssertionError('oracle admitted one-sample drift')
    spoof = copy.deepcopy(result)
    spoof['source_id'] = 'another_source'
    try:
        verify(source, spoof, wave.read_bytes())
    except AssertionError:
        pass
    else:
        raise AssertionError('oracle admitted identity substitution')
    def rejects(src, bad):
        try:
            verify(src,bad,wave.read_bytes())
        except AssertionError:
            return
        raise AssertionError("coverage/type mutant admitted")
    reverse=copy.deepcopy(result)
    reverse["sweeps"].reverse()
    require(verify(source,reverse,wave.read_bytes())==count)
    for i in range(10):
        bad=copy.deepcopy(result)
        bad["sweeps"][i]=copy.deepcopy(bad["sweeps"][(i+1)%10])
        rejects(source,bad)
    for key in ("fps_num","fps_den"):
        bad=copy.deepcopy(result)
        bad["sweeps"][0]["rate"][key]=float(bad["sweeps"][0]["rate"][key])
        rejects(source,bad)
    bad=copy.deepcopy(result); bad["sweeps"][0]["frames"][0]["frame_index"]=False
    rejects(source,bad)
    badsrc=copy.deepcopy(source); badsrc["state_indices"][-1]=badsrc["state_indices"][-2]
    rejects(badsrc,result)
    print("PASS_COVERAGE_CONTROLS duplicate_rates=10 clock_types=3 state_coverage=1 valid_reorder=1")
    print(f'PASS_FRACTION_ORACLE source={source["source_id"]} checked_frames={count} rates={len(result["sweeps"])}; scientific_claims=NOT_QUALIFIED')

if __name__ == '__main__':
    main()
