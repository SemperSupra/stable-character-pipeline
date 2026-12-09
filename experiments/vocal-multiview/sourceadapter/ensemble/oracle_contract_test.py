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
import struct
import hashlib
import tempfile
import subprocess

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
    receipt = oracle.parse_document(Path(sys.argv[1]).read_bytes())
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
    # Reuse actual producer receipt for ambiguity and exact-schema falsifiers.
    raw = json.dumps(receipt, allow_nan=False).encode("utf-8")
    duplicate = b'{"scene_id":' + json.dumps(receipt["scene_id"]).encode("utf-8") + b',' + raw[1:]
    oracle.require(json.loads(duplicate) == receipt, "BASELINE_DUPLICATE_CONTROL")
    malformed = (
        (duplicate, "JSON_DUPLICATE_KEY:"),
        (b'{"nested":{"x":1,"x":1}}', "JSON_DUPLICATE_KEY:"),
        (br'{"scene_id":"x","scene_\u0069d":"x"}', "JSON_DUPLICATE_KEY:"),
        (b'{"x":NaN}', "JSON_NONFINITE:"),
        (b'{"x":Infinity}', "JSON_NONFINITE:"),
        (b'{"x":-Infinity}', "JSON_NONFINITE:"),
        (b'{"x":1e999}', "JSON_NONFINITE:"),
        (b'{}{}', "JSON_SYNTAX"),
        (b'{"x":}', "JSON_SYNTAX"),
        (b'{"x":"\xff"}', "JSON_SYNTAX"),
        (b'[]', "JSON_ROOT_OBJECT"),
        (b'null', "JSON_ROOT_OBJECT"),
    )
    for mutant, label in malformed:
        try:
            oracle.parse_document(mutant)
        except AssertionError as error:
            oracle.require(str(error).startswith(label), "WRONG_JSON_FALSIFIER")
        else:
            raise AssertionError("malformed JSON admitted")
    assert verify(oracle.parse_document(json.dumps(receipt, sort_keys=True).encode("utf-8")), directory)==440
    shape_mutations = [
        lambda r:r.__setitem__("unexpected", 1),
        lambda r:r.pop("schema"),
        lambda r:r.__setitem__("sources", {}),
        lambda r:r["sources"][0].__setitem__("unexpected", 0),
        lambda r:r["sources"][0].pop("source_version"),
        lambda r:r.__setitem__("sweeps", {}),
        lambda r:r["sweeps"][0].__setitem__("unexpected", 0),
        lambda r:r["sweeps"][0]["rate"].__setitem__("unexpected", 0),
        lambda r:r["sweeps"][0].__setitem__("frames", {}),
        lambda r:r["sweeps"][0]["frames"][0].__setitem__("unexpected", 0),
        lambda r:r["sweeps"][0]["frames"][0].__setitem__("actors", {}),
        lambda r:r["sweeps"][0]["frames"][0]["actors"][0].pop("scientific_status"),
    ]
    for mutate in shape_mutations:
        variant=copy.deepcopy(receipt); mutate(variant)
        try:
            verify(variant, directory)
        except AssertionError as error:
            oracle.require(str(error).startswith("JSON_SHAPE:"), "WRONG_SHAPE_FALSIFIER")
        else:
            raise AssertionError("malformed ensemble schema admitted")
    pcm_cases=cli_cases=0
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)
        originals={s["actor_id"]:(directory/(s["actor_id"]+".wav")).read_bytes() for s in receipt["sources"]}
        for actor, blob in originals.items():
            (target/(actor+".wav")).write_bytes(blob)
        def reject_cli(raw_receipt, label):
            nonlocal cli_cases
            rec=target/"receipt.json"; rec.write_bytes(raw_receipt)
            for entrypoint in (modfile, Path(__file__)):
                proc=subprocess.run([sys.executable,str(entrypoint),str(rec),str(target)],capture_output=True,text=True,timeout=15)
                oracle.require(proc.returncode != 0 and label in proc.stderr, "CLI_MUTANT_FALSE_PASS:"+entrypoint.name+":"+label)
                cli_cases+=1
        reject_cli(duplicate,"JSON_DUPLICATE_KEY:")
        for i, source in enumerate(receipt["sources"]):
            actor=source["actor_id"]; blob=originals[actor]; dest=target/(actor+".wav")
            mutants=[]
            for offset,fmt,value in ((0,"4s",b"RIFX"),(4,"I",len(blob)-9),(8,"4s",b"AVI "),(12,"4s",b"JUNK"),
                                     (16,"I",18),(20,"H",3),(22,"H",2),(24,"I",44100),(28,"I",1),
                                     (32,"H",4),(34,"H",8),(36,"4s",b"JUNK"),(40,"I",len(blob)-45)):
                data=bytearray(blob); struct.pack_into("<"+fmt,data,offset,value); mutants.append(bytes(data))
            mutants.extend((blob[:43],blob[:-1],blob+b"\x00\x00",b"not a wav"))
            for j,data in enumerate(mutants):
                variant=copy.deepcopy(receipt); variant["sources"][i]["wav_sha256"]=hashlib.sha256(data).hexdigest()
                dest.write_bytes(data)
                try:
                    verify(variant,target)
                except AssertionError as error:
                    oracle.require(str(error).startswith("PCM_"),"WRONG_PCM_FALSIFIER")
                else:
                    raise AssertionError("rebound malformed PCM admitted")
                pcm_cases+=1
                if j==0: reject_cli(json.dumps(variant).encode("utf-8"),"PCM_CHUNK_ID")
            changed=bytearray(blob); changed[44:46]=b"\x01\x00"
            variant=copy.deepcopy(receipt); variant["sources"][i]["wav_sha256"]=hashlib.sha256(changed).hexdigest()
            dest.write_bytes(changed)
            assert verify(variant,target)==440
            dest.write_bytes(blob)
    oracle.require(pcm_cases==51 and cli_cases==8,"CONTROL_CENSUS")
    print(f'PASS_R11B_STRICT_ADMISSION malformed_json={len(malformed)} shapes={len(shape_mutations)} rebound_pcm={pcm_cases} cli_rejections={cli_cases} valid_reorders=1 valid_changed_payloads=3')
    print(f'PASS_R11B_HARDENED_ORACLE positive={valid} missing_rate_rejections={invalid} numeric_type_rejections={len(mutations)} legacy_negatives={len(original)} python_optimized=TESTED_SEPARATELY')

if __name__=='__main__':
    main()
