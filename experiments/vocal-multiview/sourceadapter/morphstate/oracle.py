#!/usr/bin/env python3
"""Independent exact-source/clock and metric-volume contract witness.
Uses Python integer time and independently recomputes tetra volume, not Go code.
NO tissue/anatomical/voice validity, all examples invented and public.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables source-geometry evidence checks')
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import wave

EXPECTED = (0, 1, 1200, 2400, 4800, 9600)

def check(test, why):
    if not test: raise AssertionError(why)

def independent_tetra(scale, shift):
    v = ((shift, 0, 0), (shift+.02*scale,0,0), (shift,.02,0),(shift,0,.02))
    t = ((0,2,1),(0,1,3),(0,3,2),(1,2,3))
    total = 0.0
    for a,b,c in t:
        p,q,r = v[a],v[b],v[c]
        total += (p[0]*(q[1]*r[2]-q[2]*r[1])+p[1]*(q[2]*r[0]-q[0]*r[2])+p[2]*(q[0]*r[1]-q[1]*r[0]))/6
    return total

def verify(source, receipt, rawwav):
    check(type(source) is dict and type(receipt) is dict,'typed objects')
    for key in ('schema','source_id','source_sha256','geometric_kind','scientific_status'):
        check(type(receipt.get(key)) is str,key)
    check(receipt['schema']=='vocal_morph_readback.v0','schema')
    check(receipt['source_id']==source['source_id']=='mock_post_source','source identity')
    check(receipt['source_sha256']==source['audio_sha256']==hashlib.sha256(rawwav).hexdigest(),'external WAV sha')
    check(type(receipt['sample_rate_hz']) is int and receipt['sample_rate_hz']==source['sample_rate_hz']==48000,'rate')
    check(receipt['geometric_kind']=='INVENTED_CLOSED_TETRAHEDRON_NOT_ANATOMY','geometry kind')
    check(receipt['scientific_status']=='SYNTHETIC_MESH_VOLUME_ONLY_MATERIAL_UNMEASURED','unmeasured material')
    check(type(receipt['frames']) is list and len(receipt['frames'])==len(EXPECTED),'frame count')
    base=independent_tetra(1,0)
    for f,idx in zip(receipt['frames'],EXPECTED):
        check(type(f['sample_index']) is int and f['sample_index']==idx,'sample index')
        s=f['status']; idxref=f['causal_source_state_sample'];eff=f['causal_state_effective_sample'];age=f['source_state_age_samples']
        if idx==0:
            check(s=='HOLD_NO_PRIOR_SOURCE_STATE' and idxref is eff is age is None and f['signed_volume_m3'] is None,'invented t0 state')
        else:
            si=((idx-1)//240)*240
            check(type(idxref) is int and idxref==si and type(eff) is int and eff==si+1 and type(age) is int and age==idx-si-1,'future/stale causal state')
            if idx==1200:
                check(s=='HOLD_NO_EXACT_SOURCE_GEOMETRY' and f['signed_volume_m3'] is None,'fabricated interpolation')
            else:
                check(s=='READY_CAUSAL_SOURCE_STATE' and f['component_id']=='fictional_cavity_a','unbound component')
                scale=.8 if idx==4800 else 1
                shift={1:.01,2400:.02,4800:.02,9600:.08}[idx]
                volume=independent_tetra(scale,shift)
                check(math.isclose(float(f['signed_volume_m3']),volume,rel_tol=1e-10,abs_tol=1e-13),'volume')
                deviation=100*(volume/base-1)
                check(math.isclose(float(f['relative_volume_deviation_pct']),deviation,rel_tol=1e-9,abs_tol=1e-8),'volume percent')
                check(f['geometry_status']==('VOLUME_CHANGE_OBSERVED_MATERIAL_UNKNOWN' if idx==4800 else 'VOLUME_STABLE_NUMERICAL_ONLY'),'false physics claim')
    return len(EXPECTED)

def main():
    if len(sys.argv)!=4:raise SystemExit('usage: oracle.py <source-envelope.json> <actual-wav> <morph-state-receipt.json>')
    src=json.loads(Path(sys.argv[1]).read_text()); wav=Path(sys.argv[2]).read_bytes(); r=json.loads(Path(sys.argv[3]).read_text())
    with wave.open(str(sys.argv[2]),'rb') as w:check((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())==(48000,1,2,96000),'actual RIFF/PCM')
    n=verify(src,r,wav)
    mutants=[
      ('false_ready_t0',lambda x:x['frames'][0].__setitem__('status','READY_CAUSAL_SOURCE_STATE')),
      ('future_source_borrow',lambda x:x['frames'][3].__setitem__('causal_source_state_sample',2400)),
      ('invented_mid_mesh',lambda x:x['frames'][2].__setitem__('status','READY_CAUSAL_SOURCE_STATE')),
      ('suppress_20pct_volume',lambda x:x['frames'][4].__setitem__('signed_volume_m3',x['frames'][3]['signed_volume_m3'])),
      ('false_material',lambda x:x.__setitem__('scientific_status','ANATOMY_PHYSICAL_PASS')),
      ('wrong_digest',lambda x:x.__setitem__('source_sha256','0'*64)),
      ('bool_sample',lambda x:x['frames'][0].__setitem__('sample_index',False)),
      ('rate_float',lambda x:x.__setitem__('sample_rate_hz',48000.0)),
    ]
    for name,change in mutants:
        bad=copy.deepcopy(r);change(bad)
        try:verify(src,bad,wav)
        except AssertionError:pass
        else:raise AssertionError('MUTANT_FALSE_PASS '+name)
    print(f'PASS_R18_SOURCE_NEUTRAL_3D_METRIC sample_checks={n} mutants_rejected={len(mutants)} t0=HOLD volume_delta_pct=-20.0 material=UNMEASURED')

if __name__=='__main__':main()
