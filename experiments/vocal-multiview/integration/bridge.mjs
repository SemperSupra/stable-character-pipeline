// R09 source-neutral research admission. Original public-synthetic fixtures only.
// This joins exact source / graph / trace / observer metadata, NOT real anatomy.
import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import { RATE, DURATION_S, TRACE_STEP, MODES, frameAt } from '../core.mjs';
import { exampleGraph, projectionAt, validateGraph } from '../topology/graph.mjs';
import { auditBundle } from '../witness/audit.mjs';
import { validateWaveMeasurement, interpretPitch } from '../interop/contract.mjs';

export const SCHEMA = 'vocal_crossworkcell_admission.v0';
const PUBLIC = 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL';
const IDENT = /^[a-z][a-z0-9_-]{0,47}$/;
const hex = data => createHash('sha256').update(data).digest('hex');
function requireTrue(condition, reason) { if (!condition) throw new RangeError(reason); }
const category = Object.freeze({human:'human_voice',avian:'fauna',alien:'alien_voice'});

export function sceneCandidate({mode, sceneId, entityId, wavSHA}) {
  requireTrue(Object.hasOwn(category, mode),'scene: unsupported public mode');
  requireTrue(IDENT.test(sceneId)&&IDENT.test(entityId),'scene: invalid identity handles');
  requireTrue(typeof wavSHA==='string'&&/^[a-f0-9]{64}$/.test(wavSHA),'scene: invalid digest');
  return {
    schema:'scene_audio.v1', id:sceneId, classification:PUBLIC,
    duration_ms:DURATION_S*1000, sample_rate_hz:RATE, channels:1,
    tracks:[{id:'dry_vocal',category:category[mode],asset:'dry.wav',sha256:wavSHA,
      start_ms:0,offset_ms:0,duration_ms:DURATION_S*1000,
      gain_db:0,fade_in_ms:0,fade_out_ms:0}],
    events:[{id:'vocal_start',track_id:'dry_vocal',entity_id:entityId,
      kind:'synthetic_vocalization',time_ms:0,position_m:[0,0,0]}]
  };
}

// No 'generic same 48k' substitution: EXACT mode, source revision, origin, waveform,
// trace, topology, event entity and scene asset digest all have to agree.
export function inspect({mode,sourceId,entityId,sceneId,originSample=0,
  wav,trace,graph,manifest,viewSample=48000,independentPCM=null,independentPitch=null}) {
  requireTrue(Object.hasOwn(MODES,mode),'unsupported source mode');
  requireTrue([sourceId,entityId,sceneId].every(x=>typeof x==='string'&&IDENT.test(x)), 'invalid source/actor/scene id');
  requireTrue(sourceId===`original_${mode}_source`, 'source ID is not bound to the exact original R06 producer');
  requireTrue(Number.isSafeInteger(originSample)&&originSample===0,
    'nonzero source time origin requires an explicit scene offset adapter');
  requireTrue(Number.isSafeInteger(viewSample)&&viewSample>=0&&viewSample<RATE*DURATION_S&&viewSample%TRACE_STEP===0,
    'view sample clock not aligned to source trace');
  requireTrue(wav instanceof Uint8Array,'WAV bytes required');
  requireTrue(trace && trace.frames && graph && manifest,'missing source evidence');
  const witness=auditBundle({mode,wav,trace,viewReceipt:{target_sample:viewSample,
    view_2d_sample:viewSample,view_2_5d_sample:viewSample,view_3d_sample:viewSample}});
  requireTrue(graph.kind===mode,'mechanism family differs from source');
  const topology=validateGraph(graph);
  const frame=trace.frames[viewSample/TRACE_STEP];
  requireTrue(frame.sample_index===viewSample && frame.mode===mode && frame.model_version==='vocal_multiview_proxy.v0',
    'sample-indexed source identity differs from visualization');
  const views=projectionAt(graph,{sample_index:viewSample,rate_hz:RATE,frame});
  for(const key of ['view_2d','view_2_5d','view_3d']) {
    requireTrue(views[key].sample_index===viewSample&&views[key].rate_hz===RATE,'view sample rate drift');
  }
  const expected=sceneCandidate({mode,sceneId,entityId,wavSHA:witness.wav_sha256});
  requireTrue(isDeepStrictEqual(manifest,expected),'scene entity, time origin, class or asset is not bound to source');
  let pcm='NOT_OBSERVED',pitch='NOT_OBSERVED';
  if(independentPCM!==null){
    const a=validateWaveMeasurement(independentPCM,witness.wav_sha256);
    requireTrue(a.ok,'independent PCM observer rejected: '+a.reason);
    pcm='EXTERNAL_RECEIPT_VALIDATED_NOT_EXECUTOR_ATTESTED';
  }
  if(independentPitch!==null){
    requireTrue(independentPCM!==null,'pitch cannot be admitted without measured PCM provenance');
    const a=interpretPitch(independentPitch,mode);
    requireTrue(a.ok,'independent pitch observer rejected: '+a.reason);
    pitch=a.decision;
  }
  return Object.freeze({schema:SCHEMA,status:'PASS_SYNTHETIC_CROSSWORKCELL_ONLY',
    source_id:sourceId,entity_id:entityId,scene_id:sceneId,
    source_model:'vocal_multiview_proxy.v0',mode,classification:PUBLIC,
    sample_rate_hz:RATE,duration_samples:RATE*DURATION_S,origin_sample:originSample,
    view_sample:viewSample,trace_interval_samples:TRACE_STEP,
    wav_sha256:witness.wav_sha256,trace_sha256:witness.trace_sha256,
    manifest_sha256:hex(Buffer.from(JSON.stringify(manifest))),
    graph_kind:topology.kind,mechanism_nodes:graph.nodes.length,
    projection_schema:views.schema,view_clock_status:witness.view_status,
    independent_pcm_status:pcm,independent_pitch_status:pitch,
    scene_status:'MANIFEST_CANDIDATE_SCENE_LOAD_PLAN_RENDER_NOT_RUN',
    anatomy_status:'NOT_MEASURED',perceptual_status:'NOT_MEASURED',
    source_authority:'PUBLIC_ORIGINAL_SYNTHETIC_DEMO_ONLY',
    true_physical_source_integrated:false});
}
