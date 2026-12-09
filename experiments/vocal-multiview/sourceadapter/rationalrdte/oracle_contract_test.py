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
import subprocess
import tempfile
import hashlib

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
    source = oracle.parse_document(Path(sys.argv[1]).read_bytes())
    receipt = oracle.parse_document(Path(sys.argv[2]).read_bytes())
    wave = Path(sys.argv[3]).read_bytes()
    valid_frames = run(source, receipt, wave)
    oracle.require(valid_frames > 0, 'VALID_FRAME_COUNT')
    reversed_receipt = copy.deepcopy(receipt)
    reversed_receipt['sweeps'].reverse()
    oracle.require(run(source, reversed_receipt, wave) == valid_frames, 'VALID_PERMUTATION')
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
    # Exercise both real command-line entrypoints in the caller's optimization mode.
    # Rebind corrupted PCM hashes so rejection cannot be attributed to digest drift.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        src, rec, wav = (base / name for name in ('source.json', 'receipt.json', 'source.wav'))
        normal_source = json.dumps(source, allow_nan=False).encode('utf-8')
        normal_receipt = json.dumps(receipt, allow_nan=False).encode('utf-8')
        malformed = bytearray(wave); malformed[0:4] = b'RIFX'
        rebound_source, rebound_receipt = copy.deepcopy(source), copy.deepcopy(receipt)
        rebound_source['audio_sha256'] = rebound_receipt['source_sha256'] = hashlib.sha256(malformed).hexdigest()
        duplicate_src = b'{"source_id":' + json.dumps(source['source_id']).encode('utf-8') + b',' + normal_source[1:]
        duplicate_rec = b'{"source_id":' + json.dumps(receipt['source_id']).encode('utf-8') + b',' + normal_receipt[1:]
        cases = (
            (duplicate_src, normal_receipt, wave, 'JSON_DUPLICATE_KEY:'),
            (normal_source, duplicate_rec, wave, 'JSON_DUPLICATE_KEY:'),
            (json.dumps(rebound_source).encode('utf-8'), json.dumps(rebound_receipt).encode('utf-8'), malformed, 'PCM_CHUNK_ID'),
        )
        for rawsrc, rawrec, rawwav, label in cases:
            src.write_bytes(rawsrc); rec.write_bytes(rawrec); wav.write_bytes(rawwav)
            for entrypoint in (modfile, Path(__file__)):
                cmd = [sys.executable] + ([] if __debug__ else ['-O']) + [str(entrypoint), str(src), str(rec), str(wav)]
                completed = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                oracle.require(completed.returncode != 0 and label in completed.stderr,
                               'CLI_MUTANT_FALSE_PASS:' + entrypoint.name + ':' + label)
    print('PASS_R12_STRICT_ENTRYPOINTS negative_cli=6 per_mode=1')
    print(f'PASS_R11A_HARDENED_ORACLE valid_frames={valid_frames} valid_permutations=2 missing_rate_rejections={rate_rejections} numeric_type_rejections={len(mutations)} python_optimized=PARITY_TESTED')

if __name__ == '__main__':
    main()
