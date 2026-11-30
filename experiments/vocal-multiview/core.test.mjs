import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {MODES,RATE,DURATION_S,TRACE_STEP,frameAt,traceFor,waveFor} from './core.mjs';

for (const mode of Object.keys(MODES)) {
  test(`${mode}: same sample clock drives 2D, 2.5D, 3D`, () => {
    const trace=traceFor(mode);
    assert.equal(trace.frames.length,1 + RATE*DURATION_S/TRACE_STEP);
    assert.equal(trace.frames.at(-1).sample_index,RATE*DURATION_S);
    for(const frame of trace.frames){
      assert.equal(frame.areas_cm2.length,10);
      assert.ok(frame.areas_cm2.every(a=>Number.isFinite(a)&&a>0));
      assert.equal(frame.path_length_cm,MODES[mode].length_cm);
      assert.equal(frame.classification,'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL');
      assert.equal(frame.pressure_field,'not_measured');
      assert.equal(frame.velocity_field,'not_measured');
      assert.ok(frame.excitation_hz>0 && Number.isFinite(frame.excitation_hz));
    }
    assert.deepEqual(frameAt(mode,48000),frameAt(mode,48000));
    assert.notDeepEqual(frameAt(mode,0).areas_cm2,frameAt(mode,48000).areas_cm2);
  });
  test(`${mode}: real deterministic 3s PCM16 WAV`, () => {
    const w=waveFor(mode);
    const dv=new DataView(w.bytes.buffer);
    assert.equal(Buffer.from(w.bytes.slice(0,4)).toString(),'RIFF');
    assert.equal(Buffer.from(w.bytes.slice(8,12)).toString(),'WAVE');
    assert.equal(dv.getUint16(22,true),1);
    assert.equal(dv.getUint32(24,true),RATE);
    assert.equal(dv.getUint32(40,true),RATE*DURATION_S*2);
    assert.equal(w.bytes.length,44+RATE*DURATION_S*2);
    assert.ok(w.peak>0.05 && w.peak<0.95);
    assert.equal(createHash('sha256').update(w.bytes).digest('hex'),createHash('sha256').update(waveFor(mode).bytes).digest('hex'));
  });
}
test('cross-mode sounds differ and unsupported states fail closed',()=>{
  const hashes=Object.keys(MODES).map(m=>createHash('sha256').update(waveFor(m).bytes).digest('hex'));
  assert.equal(new Set(hashes).size,3);
  assert.throws(()=>frameAt('unknown',0),RangeError);
  assert.throws(()=>frameAt('human',NaN),TypeError);
  assert.throws(()=>waveFor('unknown'),RangeError);
  assert.throws(()=>traceFor('unknown'),RangeError);
});
