import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {waveFor,traceFor} from '../core.mjs';
import {exampleGraph} from '../topology/graph.mjs';
import {inspect,sceneCandidate} from './bridge.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');
function fixture(mode='human') {
  const wav=waveFor(mode).bytes;
  return {mode,sourceId:`original_${mode}_source`,entityId:`fictional_${mode}_1`,
    sceneId:`synthetic_scene_${mode}`,originSample:0,wav,trace:traceFor(mode),
    graph:exampleGraph(mode),manifest:sceneCandidate({mode,sceneId:`synthetic_scene_${mode}`,
      entityId:`fictional_${mode}_1`,wavSHA:sha(wav)})};
}
for(const mode of ['human','avian','alien']){
  test(`${mode}: exact R06 source joins topology, witness, view clock and scene candidate`,()=>{
    const x=inspect(fixture(mode));
    assert.equal(x.status,'PASS_SYNTHETIC_CROSSWORKCELL_ONLY');
    assert.equal(x.mode,mode);
    assert.equal(x.source_id,`original_${mode}_source`);
    assert.equal(x.scene_status,'MANIFEST_CANDIDATE_SCENE_LOAD_PLAN_RENDER_NOT_RUN');
    assert.equal(x.true_physical_source_integrated,false);
    assert.equal(x.independent_pcm_status,'NOT_OBSERVED');
    assert.equal(x.view_sample,48000);
  });
}
test('reject same-rate but different source WAV',()=>{
  const a=fixture('human');a.wav=waveFor('alien').bytes;
  assert.throws(()=>inspect(a),/WAV differs from pinned/);
});
test('reject a forged source ID on an otherwise byte-perfect WAV and matching trace',()=>{
  const a=fixture('human');a.sourceId='unrelated_human_source';
  assert.throws(()=>inspect(a),/source ID is not bound/);
});
test('reject source/graph mechanism-label forgery',()=>{
  const a=fixture('human');a.graph=exampleGraph('avian');
  assert.throws(()=>inspect(a),/mechanism family differs/);
});
test('reject source trace identity forgery',()=>{
  const a=fixture('human');a.trace=traceFor('avian');
  assert.throws(()=>inspect(a),/trace state mismatch/);
});
test('reject nonzero or noninteger time origin even when PCM shares sample rate',()=>{
  for(const originSample of [1,2400,-1,0.5]){
    const a=fixture('human');a.originSample=originSample;
    assert.throws(()=>inspect(a),/source time origin/);
  }
});
test('reject one-sample drift, off-grid and end-exclusive view sample',()=>{
  for(const viewSample of [48001,-1,NaN,144000,0.5]){
    const a=fixture('human');a.viewSample=viewSample;
    assert.throws(()=>inspect(a),/view sample clock/);
  }
});
test('reject reparented or retimed scene events even if track WAV hash correct',()=>{
  for(const mutation of [
    m=>m.events[0].entity_id='another_actor',
    m=>m.events[0].time_ms=20,
    m=>m.tracks[0].start_ms=20,
    m=>m.tracks[0].sha256='0'.repeat(64),
    m=>m.classification='PRIVATE_FINAL_CHARACTER_VOICE',
    m=>m.id='a_different_scene',
    m=>m.tracks[0].asset='../secret.wav',
  ]){
    const a=fixture('human');mutation(a.manifest);
    assert.throws(()=>inspect(a),/scene entity/);
  }
});
test('reject path/ID ambiguity, absent files and unknown source',()=>{
  for(const mutate of [x=>{x.sourceId='../escape'},x=>{x.entityId='bad entity'},
    x=>{x.sceneId='a'.repeat(90)},x=>{x.mode='fish'},x=>{x.manifest=null}]){
    const a=fixture('human');mutate(a);assert.throws(()=>inspect(a));
  }
});
test('reject external PCM observer forged hash and wrong clock',()=>{
  const a=fixture('human');a.independentPCM={sha256:sha(a.wav),sample_rate_hz:48000,samples:144000,
    duration_seconds:3,silent:false,near_clipped_samples:0,rms_fraction_full_scale:0.21,
    peak_fraction_full_scale:0.33,f0_hz_if_confident:160,f0_periodicity_confidence:0.85};
  assert.equal(inspect(a).independent_pcm_status,'EXTERNAL_RECEIPT_VALIDATED_NOT_EXECUTOR_ATTESTED');
  a.independentPCM.sample_rate_hz=44100;
  assert.throws(()=>inspect(a),/independent PCM observer rejected/);
  a.independentPCM.sample_rate_hz=48000;a.independentPCM.sha256='f'.repeat(64);
  assert.throws(()=>inspect(a),/independent PCM observer rejected/);
});
test('independent pitch cannot outrun PCM provenance or invent calibrated science',()=>{
  const a=fixture('human');a.independentPitch={status:'spectral_supported_uncalibrated',estimated_f0_hz_if_supported:160,candidates:[]};
  assert.throws(()=>inspect(a),/without measured PCM/);
});
