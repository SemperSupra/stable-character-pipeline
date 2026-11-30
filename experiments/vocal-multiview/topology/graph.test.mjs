import test from 'node:test';
import assert from 'node:assert/strict';
import {exampleGraph,validateGraph,projectionAt,SCHEMA} from './graph.mjs';
import {frameAt,RATE} from '../core.mjs';
const kinds=['human','avian','cetacean','fish','insect','robot','alien'];
const clone=x=>structuredClone(x);
for(const kind of kinds){
  test(`${kind}: complete causal driver/source/coupler/radiator graph`,()=>{
    const g=exampleGraph(kind),d=validateGraph(g);
    assert.equal(g.schema,SCHEMA);assert.equal(d.kind,kind);
    assert.ok(d.exciter_count>=1);
    assert.equal(g.edges.length,d.exciter_count*2+1);
    assert.equal(g.classification,'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL');
    const frame=['human','avian','alien'].includes(kind)?frameAt(kind,48000):null;
    const v=projectionAt(g,{sample_index:48000,rate_hz:RATE,frame});
    assert.equal(v.view_2d.sample_index,v.view_3d.sample_index);
    assert.equal(v.view_2_5d.rate_hz,RATE);
    assert.equal(v.view_3d.measured_pressure,'not_measured');
    assert.equal(v.can_synthesize_biological_voice,false);
    assert.equal(v.view_2d.mechanism_ids.length,g.nodes.length);
    if(kind==='human'){
      assert.equal(v.view_2d.representation,'sagittal_schematic');
      assert.equal(v.view_2_5d.areas_cm2.length,10);
    }else{
      assert.equal(v.view_2d.representation,'mechanism_schematic');
      assert.equal(v.view_2_5d.areas_cm2,null);
    }
  });
}
test('mode-dependent multiple independent exciters and underwater media',()=>{
  assert.equal(validateGraph(exampleGraph('avian')).exciter_count,2);
  assert.equal(validateGraph(exampleGraph('alien')).exciter_count,3);
  assert.equal(validateGraph(exampleGraph('fish')).medium,'water');
  assert.equal(validateGraph(exampleGraph('cetacean')).medium,'water');
});
test('reject forged biological solver, measured-fields and private classification',()=>{
  const g=exampleGraph('human');
  for(const [field,value] of [['scientific_status','calibrated'],['classification','PRIVATE_FINAL_CHARACTER_VOICE']]){
    const h=clone(g);h[field]=value;assert.throws(()=>validateGraph(h),RangeError);
  }
  const h=clone(g);h.nodes[0].solver_state='real_3d';assert.throws(()=>validateGraph(h),RangeError);
  const p=clone(g);p.nodes[0].unknown='extra';assert.throws(()=>validateGraph(p),RangeError);
});
test('reject disconnected sources and missing or duplicate edges',()=>{
  for(const mutation of [
    g=>g.edges.pop(),
    g=>g.edges.push(clone(g.edges[0])),
    g=>g.edges[0].to='missing',
    g=>g.edges[0].transfer='radiation',
    g=>g.nodes.push(clone(g.nodes[0])),
  ]){const g=exampleGraph('human');mutation(g);assert.throws(()=>validateGraph(g),RangeError);}
});
test('nonhuman cannot inherit human tract-area geometry or human sagittal labels',()=>{
  const g=exampleGraph('fish');g.projection_policy='airway_area_schematic';assert.throws(()=>validateGraph(g),RangeError);
  assert.equal(projectionAt(exampleGraph('avian'),{sample_index:0,rate_hz:RATE,frame:frameAt('avian',0)}).view_2_5d.areas_cm2,null);
});
test('reject unsupported mode, time, clock and mixed graph/trace modes',()=>{
  assert.throws(()=>exampleGraph('dragon'),RangeError);
  const g=exampleGraph('human');
  for(const t of [NaN,-1,0.2,Infinity])assert.throws(()=>projectionAt(g,{sample_index:t,rate_hz:RATE}),RangeError);
  assert.throws(()=>projectionAt(g,{sample_index:0,rate_hz:0}),RangeError);
  assert.throws(()=>projectionAt(g,{sample_index:0,rate_hz:RATE,frame:frameAt('avian',0)}),RangeError);
  assert.throws(()=>projectionAt(g,{sample_index:0,rate_hz:RATE,frame:{...frameAt('human',0),epistemic_status:'measured'}}),RangeError);
});

test('a human-labeled graph cannot silently contain insect organs or aquatic medium',()=>{
  const mixed=exampleGraph('human');mixed.nodes[1].mechanism='tymbal_snap';
  assert.throws(()=>validateGraph(mixed),/family\/organ mismatch/);
  const wrongMedium=exampleGraph('human');wrongMedium.medium='water';
  assert.throws(()=>validateGraph(wrongMedium),/family\/medium mismatch/);
});
test('R06 source-frame rate and duration are pinned, not relabeled by a viewer',()=>{
  const g=exampleGraph('human'),f=frameAt('human',48000);
  assert.throws(()=>projectionAt(g,{sample_index:48000,rate_hz:44100,frame:f}),/clock\/duration mismatch/);
  assert.throws(()=>projectionAt(g,{sample_index:48000,rate_hz:RATE,frame:{...f,model_version:'future_engine'}}),/clock\/duration mismatch/);
  assert.throws(()=>projectionAt(g,{sample_index:144001,rate_hz:RATE,frame:{...f,sample_index:144001}}),/clock\/duration mismatch/);
});
