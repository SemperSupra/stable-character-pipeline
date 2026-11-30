// PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL; source-bound, exact-byte verifier.
// This verifies deterministic renderer/trace integrity, NOT physical fidelity,
// source independence, measured anatomy or phoneme/perceptual correctness.
import {createHash} from 'node:crypto';
import {RATE,DURATION_S,TRACE_STEP,MODES,traceFor,waveFor} from '../core.mjs';
export const SCHEMA = 'vocal_multiview_witness.v0';
const SHA = bytes => createHash('sha256').update(bytes).digest('hex');
const assert = (test,reason) => {if(!test)throw new RangeError(reason);};
const fields = (obj,keys,label) => {
  assert(obj&&typeof obj==='object'&&!Array.isArray(obj),`${label}: object required`);
  assert(Object.keys(obj).sort().join('|')===keys.slice().sort().join('|'),`${label}: unknown or missing keys`);
};
function decodeStrictPCM16(wav){
  assert(wav instanceof Uint8Array,'WAV must be bytes');
  assert(wav.byteLength>=44,'truncated WAV');
  const b=Buffer.from(wav.buffer,wav.byteOffset,wav.byteLength);
  const d=new DataView(wav.buffer,wav.byteOffset,wav.byteLength);
  assert(b.toString('ascii',0,4)==='RIFF'&&b.toString('ascii',8,12)==='WAVE'&&b.toString('ascii',12,16)==='fmt '&&b.toString('ascii',36,40)==='data','invalid RIFF/WAV/PCM chunks');
  assert(d.getUint32(4,true)===wav.byteLength-8&&d.getUint32(16,true)===16,'RIFF length/fmt length inconsistent');
  assert(d.getUint16(20,true)===1&&d.getUint16(22,true)===1&&d.getUint32(24,true)===RATE,'unexpected PCM format/rate/channels');
  assert(d.getUint32(28,true)===RATE*2&&d.getUint16(32,true)===2&&d.getUint16(34,true)===16,'unexpected PCM byte rate/block align/bit depth');
  assert(d.getUint32(40,true)===RATE*DURATION_S*2&&wav.byteLength===44+RATE*DURATION_S*2,'wrong duration or trailing data');
  let sum=0,peak=0,clipped=0;
  for(let i=44;i<wav.byteLength;i+=2){
    const x=d.getInt16(i,true)/32768;
    sum+=x*x;peak=Math.max(peak,Math.abs(x));if(Math.abs(x)>0.95)clipped++;
  }
  const rms=Math.sqrt(sum/(RATE*DURATION_S));
  assert(rms>0.002 && peak>0.01,'silent / near-silent source');
  assert(clipped===0,'clipped source');
  return {frames:RATE*DURATION_S,sample_rate_hz:RATE,channels:1,rms:Math.round(rms*1e6)/1e6,
    peak:Math.round(peak*1e6)/1e6,clipped_samples:clipped};
}
function auditTrace(mode,trace){
  fields(trace,['schema','rate_hz','duration_samples','step_samples','frames'],'trace');
  assert(trace.schema==='vocal_visual_trace.v0'&&trace.rate_hz===RATE&&trace.duration_samples===RATE*DURATION_S&&trace.step_samples===TRACE_STEP,'trace clock/schema mismatch');
  assert(Array.isArray(trace.frames)&&trace.frames.length===1+RATE*DURATION_S/TRACE_STEP,'trace sample count');
  // A second independent check reads all frames, not just first/last or the trace hash.
  const original=traceFor(mode);
  for(let i=0;i<trace.frames.length;i++){
    const got=trace.frames[i],expected=original.frames[i];
    assert(got&&got.sample_index===i*TRACE_STEP,`trace frame index ${i} drift`);
    assert(JSON.stringify(got)===JSON.stringify(expected),`trace state mismatch ${i}`);
    assert(got.classification==='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'&&got.epistemic_status==='illustrative_proxy_not_anatomical_measurement',`trace scientific status ${i}`);
  }
  return {frames:trace.frames.length,step_samples:TRACE_STEP};
}
function auditViews(viewReceipt){
  if(viewReceipt===null)return 'NOT_OBSERVED';
  fields(viewReceipt,['target_sample','view_2d_sample','view_2_5d_sample','view_3d_sample'],'view receipt');
  assert(Number.isSafeInteger(viewReceipt.target_sample)&&viewReceipt.target_sample>=0&&viewReceipt.target_sample<=RATE*DURATION_S,'invalid view target');
  for(const key of ['view_2d_sample','view_2_5d_sample','view_3d_sample']){
    assert(Number.isSafeInteger(viewReceipt[key])&&viewReceipt[key]===viewReceipt.target_sample,`view clock drift ${key}`);
  }
  return 'DECLARED_CLOCK_MATCH_ONLY_NOT_BROWSER_HIL';
}
export function auditBundle({mode,wav,trace,viewReceipt=null}){
  assert(Object.hasOwn(MODES,mode),'unknown mode');
  const pcm=decodeStrictPCM16(wav),sampleClock=auditTrace(mode,trace),view_status=auditViews(viewReceipt);
  const expected=waveFor(mode).bytes;
  const observedHash=SHA(wav),expectedHash=SHA(expected);
  assert(observedHash===expectedHash,'WAV differs from pinned original R06 renderer');
  return Object.freeze({schema:SCHEMA,status:'PASS_SYNTHETIC_EXACT_SOURCE_ONLY',mode,
    classification:'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL',model_version:'vocal_multiview_proxy.v0',
    scientific_claims:'NOT_QUALIFIED',audio_critic:'SOURCE_BOUND_ONLY',
    view_status,pcm,sample_clock:sampleClock,
    wav_sha256:observedHash,trace_sha256:SHA(Buffer.from(JSON.stringify(trace)))});
}
