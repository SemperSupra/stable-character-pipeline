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

# Never let -O erase this oracle's assertions; fail closed at import time.
if not __debug__:
    raise RuntimeError('optimized Python disables oracle evidence checks')

EXPECTED_RATES = ((20,1), (24,1), (30,1), (60,1), (120,1), (25,1), (24000,1001), (30000,1001), (60000,1001), (120000,1001))
def exact_int(value):
    return type(value) is int

def optional_int(value):
    return value is None or exact_int(value)



def verify(source: dict, result: dict, wav: bytes) -> int:
    assert isinstance(source, dict) and isinstance(result, dict)
    assert all(exact_int(source[k]) for k in ('sample_rate_hz', 'audio_samples', 'state_interval_samples', 'time_origin_sample'))
    assert source['time_origin_sample'] == 0
    assert isinstance(source['state_indices'], list) and all(exact_int(v) for v in source['state_indices'])
    assert all(exact_int(result[k]) for k in ('sample_rate_hz', 'duration_samples', 'cadence_samples'))
    assert isinstance(result['sweeps'], list) and len(result['sweeps']) == len(EXPECTED_RATES)
    found_rates = []
    for sweep in result['sweeps']:
        assert isinstance(sweep, dict) and isinstance(sweep['rate'], dict)
        fps = sweep['rate']
        assert exact_int(fps['fps_num']) and exact_int(fps['fps_den'])
        found_rates.append((fps['fps_num'], fps['fps_den']))
        assert isinstance(sweep['frames'], list)
        for frame in sweep['frames']:
            assert exact_int(frame['frame_index']) and exact_int(frame['frame_start_sample'])
            assert all(optional_int(frame[k]) for k in ('state_sample_index','state_effective_sample','state_age_samples'))
    assert sorted(found_rates) == sorted(EXPECTED_RATES), 'missing, repeated, or unexpected rate'

    assert result['schema'] == 'vocal_rational_clock_sweep.v0'
    assert result['classification'] == 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'
    assert result['source_id'] == source['source_id']
    assert result['source_version'] == source['source_version']
    assert result['source_sha256'] == hashlib.sha256(wav).hexdigest() == source['audio_sha256']
    assert result['source_semantics'] == source['state_semantics']
    assert result['duration_samples'] == source['audio_samples']
    assert result['sample_rate_hz'] == source['sample_rate_hz'] == 48000
    assert result['cadence_samples'] == source['state_interval_samples'] == 240
    assert result['result'] == 'PASS_SYNTHETIC_RATIONAL_CLOCK_ONLY'
    assert result['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE'
    assert len(result['sweeps']) == 10
    semantics = source['state_semantics']
    assert semantics in ('sample_start', 'sample_end')
    assert len(source['state_indices']) in (400, 601)
    observed = 0
    for sweep in result['sweeps']:
        fps = sweep['rate']; n, d = fps['fps_num'], fps['fps_den']
        ratio = Fraction(n, d)
        duration = Fraction(source['audio_samples'], 48000)
        frame_count_fraction = duration * ratio
        frames_expected = (frame_count_fraction.numerator + frame_count_fraction.denominator - 1) // frame_count_fraction.denominator
        assert len(sweep['frames']) == frames_expected, (n, d, len(sweep['frames']), frames_expected)
        for index, frame in enumerate(sweep['frames']):
            target = Fraction(index * 48000 * d, n)
            sample = target.numerator // target.denominator
            assert sample < source['audio_samples']
            assert frame['schema'] == 'vocal_source_frame_receipt.v0'
            assert frame['source_id'] == source['source_id']
            assert frame['frame_index'] == index
            assert frame['frame_start_sample'] == sample
            assert frame['scientific_status'] == 'SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE'
            assert frame['clock_unit'] == 'source_pcm_sample'
            adjusted = sample - (1 if semantics == 'sample_end' else 0)
            if adjusted < 0:
                assert frame['status'] == 'HOLD_NO_PRIOR_SOURCE_STATE'
                assert frame['state_sample_index'] is None
                assert frame['state_effective_sample'] is None
                assert frame['state_age_samples'] is None
            else:
                observed_index = (adjusted // 240) * 240
                effective = observed_index + (1 if semantics == 'sample_end' else 0)
                assert frame['status'] == 'READY_CAUSAL_SOURCE_STATE'
                assert frame['state_sample_index'] == observed_index
                assert frame['state_effective_sample'] == effective
                assert frame['state_age_samples'] == sample - effective
                assert 0 <= sample - effective < 240
                assert observed_index in source['state_indices']
            observed += 1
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
    print(f'PASS_FRACTION_ORACLE source={source["source_id"]} checked_frames={count} rates={len(result["sweeps"])}; scientific_claims=NOT_QUALIFIED')

if __name__ == '__main__':
    main()
