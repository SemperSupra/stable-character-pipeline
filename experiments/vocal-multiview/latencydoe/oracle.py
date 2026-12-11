#!/usr/bin/env python3
"""Independent PCM oracle: source vs Go Render vs FFmpeg same-version controls.
Intentionally sparse synthetic signals. Not perceptual fidelity or species truth.
"""
if not __debug__: raise RuntimeError('optimized Python disabled limiter DOE checks')
import array,hashlib,json,sys,wave,copy
from pathlib import Path

def pcm(path):
    with wave.open(str(path),'rb') as f:
        assert (f.getframerate(),f.getsampwidth(),f.getnchannels(),f.getnframes())==(48000,2,1,96000)
        v=array.array('h');v.frombytes(f.readframes(96000))
        if sys.byteorder!='little':v.byteswap()
        return v

def regions(a):
    out=[];beg=None;last=None
    for i,x in enumerate(a):
        if abs(x)>=400:
            if beg is None:beg=i
            elif last is not None and i-last>40:
                out.append((beg,last+1));beg=i
            last=i
    if beg is not None:out.append((beg,last+1))
    return out

def witness(root):
    p=Path(root)
    src=pcm(p/'dry.wav');go=pcm(p/'go.wav');direct=pcm(p/'direct.wav');old=pcm(p/'old.wav')
    s=regions(src);g=regions(go);d=regions(direct);o=regions(old)
    assert len(s)==2 and len(g)==2 and len(d)==2 and len(o)==2,(s,g,d,o)
    assert [a for a,b in s]==[4800,95760],s
    assert [a for a,b in g]==[4800,95760],g
    assert [a for a,b in d]==[4800,95760],d
    # The same FFmpeg invocation and compensated limiter as Go's actual owner.
    assert list(go)==list(direct),'native Go and same-filter FFmpeg PCM differ'
    lag=o[0][0]-g[0][0]
    assert 180<=lag<=300,(lag,o,g)
    assert (o[-1][1]-o[-1][0]) < (g[-1][1]-g[-1][0]),(o,g)
    assert len(go)==len(old)==96000
    payload={'schema':'vocal_latency_doe_receipt.v0','result':'PASS_CONTROLLED_LIMITER_COMPENSATION_ONLY','sample_rate_hz':48000,'go_pulses':g,'direct_pulses':d,'uncompensated_pulses':o,'measured_uncompensated_common_lag_samples':lag,'go_pcm_matches_compensated_direct_pcm':True,'uncompensated_terminal_truncated':True,'science':'NOT_QUALIFIED','go_sha256':hashlib.sha256((p/'go.wav').read_bytes()).hexdigest()}
    (p/'witness.json').write_text(json.dumps(payload,sort_keys=True)+'\n')
    print('PASS_CONTROLLED_LIMITER common_lag_samples=',lag,' go_equals_same_filter_direct=true terminal_truncation=true')
    return payload

def negatives(root):
    p=Path(root);good=pcm(p/'go.wav')
    def must_reject(name,b):
        try:
            v=regions(b)
            assert len(v)==2
            assert [x for x,y in v]==[4800,95760]
            assert all(y-x>=235 for x,y in v)
        except AssertionError:return
        raise AssertionError('mutant falsely admitted '+name)
    a=array.array('h',good);a[:]=array.array('h',[0]*len(a));must_reject('mute',a)
    a=array.array('h',[0]*len(good));a[960:]=good[:-960];must_reject('20ms shift',a)
    a=array.array('h',good);a[24000:24240]=array.array('h',[9000]*240);must_reject('phantom pulse',a)
    print('PASS_LATENCY_NEGATIVES 3 altered PCM mutants rejected')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: oracle.py <render-directory>')
    witness(sys.argv[1]);negatives(sys.argv[1]);print('PASS_ORIGINAL_PUBLIC_SYNTHETIC_ONLY')
