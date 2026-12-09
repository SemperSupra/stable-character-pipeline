#!/usr/bin/env python3
"""Compare exact versioned fixture shapes against the actual unmodified Go CLI
and prior independent Fraction oracle. Synthetic evidence only; not admission
of arbitrary manifests, speaker identity, or physical source provenance.
"""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"rationalrdte"))
import oracle as old

SOURCE_KEYS={"schema","classification","science_status","source_id","source_version",
             "audio_sha256","sample_rate_hz","audio_samples","time_origin_sample",
             "state_interval_samples","state_semantics","state_indices"}
FRAME_KEYS={"schema","source_id","status","frame_index","frame_start_sample",
            "state_sample_index","state_effective_sample","state_age_samples",
            "clock_unit","scientific_status"}

def strict(source_raw, receipt_raw, wav):
    src,rec=old.parse_document(source_raw),old.parse_document(receipt_raw)
    old.exact_keys(src,SOURCE_KEYS,"source")
    old.require(src["schema"]=="vocal_source_clock_adapter.v0","SOURCE_SCHEMA")
    old.require(src["classification"]=="PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL","SOURCE_CLASS")
    old.require(src["science_status"]=="SOURCE_SYNTHETIC_NOT_ANATOMICAL_EVIDENCE","SOURCE_SCIENCE")
    old.require(src["source_version"]=="synthetic_v0","SOURCE_VERSION")
    old.require(src["source_id"] in ("mock_post_source","mock_start_source"),"SOURCE_ID")
    old.require(src["source_id"]==("mock_post_source" if src["state_semantics"]=="sample_end" else "mock_start_source"),"SOURCE_MODE")
    old.require_shapes(src,rec)
    for cell in rec["sweeps"]:
        for frame in cell["frames"]:
            old.exact_keys(frame,FRAME_KEYS,"frame")
    return old.verify(src,rec,wav)

def prior(source_raw,receipt_raw,wav):
    return old.verify(old.parse_document(source_raw),old.parse_document(receipt_raw),wav)

def admission(fn,*args):
    try:
        return {"accepted":True,"frames":fn(*args)}
    except (AssertionError, KeyError, TypeError, ValueError) as err:
        return {"accepted":False,"error_type":type(err).__name__,"reason":str(err)}

def encode(obj):
    return json.dumps(obj,allow_nan=False).encode("utf-8")

def main():
    old.require(len(sys.argv)==4,"usage: comparison.py mock-cli rational-cli fixture-dir")
    mock,cli,root=map(Path,sys.argv[1:])
    subprocess.run([str(mock),"-out",str(root)],check=True,timeout=30)
    reports=[]
    for mode in ("post","start"):
        wavpath=root/(mode+".wav")
        wav=wavpath.read_bytes()
        srcraw=(root/(mode+".json")).read_bytes()
        src=old.parse_document(srcraw)
        # Expected identity is fixed by the experiment, never by mutant source.
        args=[str(cli),"-wav",str(wavpath),"-expected-source-id","mock_"+mode+"_source",
              "-expected-version","synthetic_v0","-expected-sha256",hashlib.sha256(wav).hexdigest()]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.json"
            def go(raw):
                path.write_bytes(raw)
                proc=subprocess.run(args+["-manifest",str(path)],capture_output=True,timeout=30)
                old.require(proc.returncode in (0,4),"unexpected CLI failure "+str(proc.returncode))
                return proc
            baseline=go(srcraw)
            old.require(baseline.returncode==0,"baseline Go")
            recraw=baseline.stdout
            rec=old.parse_document(recraw)
            count=strict(srcraw,recraw,wav)
            old.require(count==prior(srcraw,recraw,wav),"baseline frame parity")
            old.require(go(encode(dict(reversed(list(src.items()))))).stdout==recraw,"valid Go reordered source")
            old.require(strict(encode(dict(reversed(list(src.items())))),recraw,wav)==count,"valid strict reordered source")
            mutants=[]
            for key in ("schema","classification","science_status"):
                obj=copy.deepcopy(src); obj[key]="UNSUPPORTED";mutants.append(("changed_"+key,encode(obj)))
            obj=copy.deepcopy(src); obj["extra"]=1;mutants.append(("extra_source_key",encode(obj)))
            obj=copy.deepcopy(src); del obj["time_origin_sample"];mutants.append(("missing_zero_origin",encode(obj)))
            obj=copy.deepcopy(src); obj["time_origin_sample"]=None;mutants.append(("null_zero_origin",encode(obj)))
            obj=copy.deepcopy(src); obj["time_origin_sample"]=False;mutants.append(("bool_zero_origin",encode(obj)))
            obj=copy.deepcopy(src); obj["time_origin_sample"]=0.0;mutants.append(("float_zero_origin",encode(obj)))
            obj=copy.deepcopy(src); obj["TIME_ORIGIN_SAMPLE"]=obj.pop("time_origin_sample");mutants.append(("case_alias_origin",encode(obj)))
            mutants.append(("duplicate_origin",b'{"time_origin_sample":0,'+encode(src)[1:]))
            mutants.append(("escaped_duplicate_origin",br'{"time_origin_\u0073ample":0,'+encode(src)[1:]))
            mutants.append(("trailing_object",encode(src)+b'{}'))
            for name,raw in mutants:
                proc=go(raw)
                observed=proc.stdout if proc.returncode==0 else recraw
                a,b=prior,strict
                legacy=admission(a,raw,observed,wav)
                exact=admission(b,raw,observed,wav)
                old.require(not exact["accepted"],"strict accepted "+name)
                reports.append(dict(mode=mode,kind="source",case=name,go_accepted=proc.returncode==0,
                                    go_output_same=proc.stdout==recraw,prior=legacy,strict=exact))
            for name,field,value in (("extra_frame_key","unexpected",1),("missing_frame_key","clock_unit",None),
                                     ("missing_nullable","state_age_samples",None)):
                changed=copy.deepcopy(rec)
                f=changed["sweeps"][0]["frames"][0]
                if name.startswith("missing"):del f[field]
                else:f[field]=value
                raw=encode(changed)
                legacy=admission(prior,srcraw,raw,wav)
                exact=admission(strict,srcraw,raw,wav)
                old.require(not exact["accepted"],"strict frame accepted "+name)
                reports.append(dict(mode=mode,kind="frame",case=name,go_accepted=None,prior=legacy,strict=exact))
    old.require(len(reports)==30,"comparison census")
    print("RAW_ADMISSION_COMPARISON_BEGIN")
    print(json.dumps({"scope":"original public synthetic fixture only","observations":reports,
                      "go_false_accepts":sum(r["go_accepted"] is True for r in reports),
                      "prior_false_accepts":sum(r["prior"]["accepted"] for r in reports),
                      "strict_false_accepts":sum(r["strict"]["accepted"] for r in reports)},sort_keys=True))
    print("RAW_ADMISSION_COMPARISON_END")
    print("PASS_NARROW executed comparison; legacy false accepts are RED, not corrected production admission")

if __name__=="__main__":
    main()
