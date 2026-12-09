#!/usr/bin/env python3
"""Independent prespecified mutant replay on actual R11-A Go-produced WAV/JSON.
PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL; no private data or physiological claims.
"""
import copy
import importlib.util
import itertools
import json
from pathlib import Path
import sys

modfile = Path(__file__).with_name('oracle.py')
spec = importlib.util.spec_from_file_location('r11a_oracle', modfile)
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)

def run(source, receipt, wave):
    return oracle.verify(source, receipt, wave)

def must_reject(name, source, receipt, wave):
    try:
        run(source, receipt, wave)
    except AssertionError:
        return
    raise AssertionError('MUTANT_FALSE_PASS: ' + name)

def main():
    if len(sys.argv) != 4:
        raise SystemExit('usage: oracle_contract_test.py <envelope.json> <receipt.json> <wav>')
    source = json.loads(Path(sys.argv[1]).read_text())
    receipt = json.loads(Path(sys.argv[2]).read_text())
    wave = Path(sys.argv[3]).read_bytes()
    valid_frames = run(source, receipt, wave)
    assert valid_frames > 0
    reversed_receipt = copy.deepcopy(receipt)
    reversed_receipt['sweeps'].reverse()
    assert run(source, reversed_receipt, wave) == valid_frames
    # Pairwise rate replacement: structurally valid but omits one required rate.
    rate_rejections = 0
    for target, donor in itertools.product(range(10), repeat=2):
        if target == donor:
            continue
        bad = copy.deepcopy(receipt)
        bad['sweeps'][target] = copy.deepcopy(receipt['sweeps'][donor])
        must_reject('omitted rate '+str(target)+' replaced '+str(donor), source, bad, wave)
        rate_rejections += 1
    # Equal-value bool and float mutants were accepted by Python numeric equality.
    mutations = [
      ('source_rate_float', lambda s,r: s.__setitem__('sample_rate_hz', 48000.0)),
      ('source_duration_float', lambda s,r: s.__setitem__('audio_samples', float(s['audio_samples']))),
      ('source_cadence_float', lambda s,r: s.__setitem__('state_interval_samples', 240.0)),
      ('source_origin_false', lambda s,r: s.__setitem__('time_origin_sample', False)),
      ('source_first_index_false', lambda s,r: s['state_indices'].__setitem__(0, False)),
      ('receipt_rate_float', lambda s,r: r.__setitem__('sample_rate_hz', 48000.0)),
      ('receipt_duration_float', lambda s,r: r.__setitem__('duration_samples', float(r['duration_samples']))),
      ('receipt_cadence_float', lambda s,r: r.__setitem__('cadence_samples', 240.0)),
      ('fps_num_float', lambda s,r: r['sweeps'][0]['rate'].__setitem__('fps_num', float(r['sweeps'][0]['rate']['fps_num']))),
      ('fps_den_float', lambda s,r: r['sweeps'][0]['rate'].__setitem__('fps_den', float(r['sweeps'][0]['rate']['fps_den']))),
      ('frame0_false', lambda s,r: r['sweeps'][0]['frames'][0].__setitem__('frame_index', False)),
      ('frame_start_false', lambda s,r: r['sweeps'][0]['frames'][0].__setitem__('frame_start_sample', False)),
      ('state_index_float', lambda s,r: r['sweeps'][0]['frames'][1].__setitem__('state_sample_index', float(r['sweeps'][0]['frames'][1]['state_sample_index']))),
      ('state_effective_float', lambda s,r: r['sweeps'][0]['frames'][1].__setitem__('state_effective_sample', float(r['sweeps'][0]['frames'][1]['state_effective_sample']))),
      ('state_age_float', lambda s,r: r['sweeps'][0]['frames'][1].__setitem__('state_age_samples', float(r['sweeps'][0]['frames'][1]['state_age_samples']))),
    ]
    for name, mutation in mutations:
        bad_source, bad_receipt = copy.deepcopy(source), copy.deepcopy(receipt)
        mutation(bad_source, bad_receipt)
        must_reject(name, bad_source, bad_receipt, wave)
    print(f'PASS_R11A_HARDENED_ORACLE valid_frames={valid_frames} valid_permutations=2 missing_rate_rejections={rate_rejections} numeric_type_rejections={len(mutations)} python_optimized=TESTED_SEPARATELY')

if __name__ == '__main__':
    main()
