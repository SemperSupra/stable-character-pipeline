import test from 'node:test';
import assert from 'node:assert/strict';
import {traceFor,waveFor} from '../core.mjs';
import {auditBundle,SCHEMA} from './audit.mjs';
const modes=['human','avian','alien'];
const sample = mode => ({mode,wav:waveFor(mode).bytes,trace:traceFor(mode)});
const clone=x=>structuredClone(x);
for(const mode of modes)test(`${mode}: auditable source-bound real 48k PCM WAV + 601 state frames`,()=>{
  const source=sample(mode),r=auditBundle({...source,viewReceipt:{target_sample:48000,view_2d_sample:48000,view_2_5d_sample:48000,view_3d_sample:48000}});
  assert.equal(r.schema,SCHEMA);
  assert.equal(r.status,'PASS_SYNTHETIC_EXACT_SOURCE_ONLY');
  assert.equal(r.view_status,'DECLARED_CLOCK_MATCH_ONLY_NOT_BROWSER_HIL');
  assert.equal(r.pcm.frames,144000);
  assert.equal(r.sample_clock.frames,601);
  assert.equal(r.scientific_claims,'NOT_QUALIFIED');
  assert.equal(r.wav_sha256,auditBundle(source).wav_sha256);
  assert.equal(auditBundle(source).view_status,'NOT_OBSERVED');
});
test('different WAV modes may not masquerade as each other',()=>{
  const s=sample('human');s.wav=waveFor('avian').bytes;
  assert.throws(()=>auditBundle(s),/differs/);
});
test('reject bad WAV header, frame length, extra bytes, silence, clipping and corruption',()=>{
  const a=sample('human');
  const mutations=[
    w=>w[0]=0,
    w=>w[40]^=1,
    w=>w[24]=0,
    w=>w[100]^=1,
    w=>w.fill(0,44),
    w=>{w[44]=255;w[45]=127;},
  ];
  for(const m of mutations){const s={...a,wav:a.wav.slice()};m(s.wav);assert.throws(()=>auditBundle(s),RangeError);}
  assert.throws(()=>auditBundle({...a,wav:a.wav.slice(0,-2)}),RangeError);
  const long=new Uint8Array(a.wav.length+2);long.set(a.wav);
  assert.throws(()=>auditBundle({...a,wav:long}),RangeError);
});
test('reject altered state, clock, provenance, length and mode',()=>{
  const s=sample('human');
  const mutations=[
    t=>t.rate_hz=44100,
    t=>t.frames.pop(),
    t=>t.frames[200].sample_index++,
    t=>t.frames[200].excitation_hz++,
    t=>t.frames[12].epistemic_status='measured',
    t=>t.frames[55].classification='PRIVATE_FINAL_CHARACTER_VOICE',
    t=>t.frames[0].mode='alien',
    t=>t.frames[0].extra='forged',
  ];
  for(const m of mutations){const t=clone(s.trace);m(t);assert.throws(()=>auditBundle({...s,trace:t}),RangeError);}
});
test('reject declared view drift and fabricated view payload',()=>{
  const s=sample('human');
  const v={target_sample:48000,view_2d_sample:48000,view_2_5d_sample:48000,view_3d_sample:48000};
  for(const field of ['view_2d_sample','view_2_5d_sample','view_3d_sample']){
    const r={...v,[field]:48001};assert.throws(()=>auditBundle({...s,viewReceipt:r}),RangeError);
  }
  assert.throws(()=>auditBundle({...s,viewReceipt:{...v,measured:true}}),RangeError);
});
