#!/usr/bin/env python3
"""Reproduce the exact R4 oracle coverage/type RED with actual Go-generated WAV.
No protected source, real voice or biological acceptance.
"""
import copy
import importlib.util
import itertools
import json
from pathlib import Path
import sys

modfile = Path(__file__).with_name('oracle.py')
spec = importlib.util.spec_from_file_location('r11b_oracle', modfile)
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)

def verify(receipt, directory):
    return oracle.verify(receipt, directory)

def must_reject(name, receipt, directory):
    try:
        verify(receipt, directory)
    except AssertionError:
        return
    raise AssertionError('MUTANT_FALSE_PASS: '+name)

def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: oracle_contract_test.py <receipt.json> <wavs-dir>')
    receipt = json.loads(Path(sys.argv[1]).read_text())
    directory = Path(sys.argv[2])
    assert verify(receipt,directory)==440
    all_rates = receipt['sweeps']
    valid = invalid = 0
    for seq in itertools.product(range(3),repeat=3):
        variant=copy.deepcopy(receipt)
        variant['sweeps']=[copy.deepcopy(all_rates[i]) for i in seq]
        if len(set(seq))==3:
            assert verify(variant,directory)==440
            valid+=1
        else:
            must_reject('duplicate_missing_rate_'+str(seq),variant,directory)
            invalid+=1
    assert (valid,invalid)==(6,21)
    # Keep R4's eight observational false-pass mutants precisely.
    mutations=[
      ('scene_rate_float',lambda r:r.__setitem__('sample_rate_hz',48000.0)),
      ('scene_duration_float',lambda r:r.__setitem__('duration_samples',192000.0)),
      ('source_start_false',lambda r:r['sources'][0].__setitem__('source_start_sample',False)),
      ('source_cadence_float',lambda r:r['sources'][0].__setitem__('state_cadence_samples',240.0)),
      ('frame_index_false',lambda r:r['sweeps'][0]['frames'][0].__setitem__('frame_index',False)),
      ('global_sample_false',lambda r:r['sweeps'][0]['frames'][0].__setitem__('global_sample',False)),
      ('actor_local_sample_false',lambda r:r['sweeps'][0]['frames'][0]['actors'][0].__setitem__('local_start_sample',False)),
      ('actor_age_float',lambda r:r['sweeps'][0]['frames'][1]['actors'][0].__setitem__('state_age_samples',float(r['sweeps'][0]['frames'][1]['actors'][0]['state_age_samples']))),
    ]
    for name, mutation in mutations:
        variant=copy.deepcopy(receipt);mutation(variant)
        must_reject(name,variant,directory)
    original=[
      ('one_sample_drift',lambda r:r['sweeps'][1]['frames'][3].__setitem__('global_sample',r['sweeps'][1]['frames'][3]['global_sample']+1)),
      ('fabricated_future_state',lambda r:r['sweeps'][0]['frames'][10]['actors'][2].__setitem__('status','READY_CAUSAL_SOURCE_STATE')),
      ('duplicated_identity',lambda r:r['sources'][1].__setitem__('source_id','alpha')),
      ('wrong_digest',lambda r:r['sources'][2].__setitem__('wav_sha256','0'*64)),
    ]
    for name,mutation in original:
        variant=copy.deepcopy(receipt);mutation(variant)
        must_reject(name,variant,directory)
    print(f'PASS_R11B_HARDENED_ORACLE positive={valid} missing_rate_rejections={invalid} numeric_type_rejections={len(mutations)} legacy_negatives={len(original)} python_optimized=TESTED_SEPARATELY')

if __name__=='__main__':
    main()
