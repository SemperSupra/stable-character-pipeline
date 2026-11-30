// PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL: deterministic teaching proxies, not anatomy.
export const RATE = 48000;
export const DURATION_S = 3;
export const TRACE_STEP = 240; // 5 ms at 48 kHz; the same sample clock governs all views.
export const MODEL_VERSION = 'vocal_multiview_proxy.v0';
export const MODES = Object.freeze({
  human: Object.freeze({label:'Human-inspired glottal source', exciter:'glottal_proxy', length_cm:17, base_f0_hz:160, area_cm2:[1.2,1.5,2.0,2.6,3.1,2.4,1.5,1.0,1.5,2.2], dual:false}),
  avian: Object.freeze({label:'Bird-inspired paired syrinx', exciter:'paired_syrinx_proxy', length_cm:8, base_f0_hz:640, area_cm2:[0.35,0.45,0.7,0.9,0.85,0.68,0.54,0.43,0.55,0.64], dual:true}),
  alien: Object.freeze({label:'Fictional dual-source alien', exciter:'fictional_dual_proxy', length_cm:22, base_f0_hz:110, area_cm2:[1.4,2.0,2.7,3.3,2.8,1.5,1.1,1.9,2.8,3.4], dual:true}),
});

export function clampSample(n) {
  if (!Number.isFinite(n)) throw new TypeError('sample must be finite');
  return Math.max(0, Math.min(RATE * DURATION_S, Math.floor(n)));
}

export function frameAt(mode, sample) {
  const m = MODES[mode];
  if (!m) throw new RangeError('unknown mode');
  const i = clampSample(sample);
  const seconds = i / RATE;
  const articulation = Math.sin(2 * Math.PI * (0.67 * seconds) + 0.25);
  const areas_cm2 = m.area_cm2.map((a,j) => {
    // Illustative area profiles; no anatomical inference or energy solver.
    const amount = 1 + 0.12 * articulation * Math.cos((j + 1) * 0.66);
    return Number((a * amount).toFixed(6));
  });
  const excitation_hz = Number((m.base_f0_hz * (1 + 0.045 * Math.sin(2 * Math.PI * 0.85 * seconds))).toFixed(6));
  return {sample_index:i, seconds:Number(seconds.toFixed(6)), mode, model_version:MODEL_VERSION,
    classification:'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL', epistemic_status:'illustrative_proxy_not_anatomical_measurement',
    exciter:m.exciter, dual_exciter:m.dual, path_length_cm:m.length_cm,
    excitation_hz, areas_cm2, branch_model:'not_resolved', pressure_field:'not_measured', velocity_field:'not_measured'};
}

export function traceFor(mode) {
  if (!MODES[mode]) throw new RangeError('unknown mode');
  const frames=[];
  for (let i=0;i<=RATE*DURATION_S;i+=TRACE_STEP) frames.push(frameAt(mode,i));
  return {schema:'vocal_visual_trace.v0', rate_hz:RATE, duration_samples:RATE*DURATION_S,
    step_samples:TRACE_STEP, frames};
}

export function waveFor(mode) {
  if (!MODES[mode]) throw new RangeError('unknown mode');
  const count=RATE*DURATION_S;
  const bytes=new Uint8Array(44+count*2);
  const dv=new DataView(bytes.buffer);
  function ascii(o,s){for(let j=0;j<s.length;j++)dv.setUint8(o+j,s.charCodeAt(j));}
  ascii(0,'RIFF');dv.setUint32(4,bytes.length-8,true);ascii(8,'WAVE');ascii(12,'fmt ');
  dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);
  dv.setUint32(24,RATE,true);dv.setUint32(28,RATE*2,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);
  ascii(36,'data');dv.setUint32(40,count*2,true);
  let phase=0, phase2=0, filter=0, peak=0;
  for(let i=0;i<count;i++) {
    const state=frameAt(mode,i);
    const hz=state.excitation_hz;
    phase+=2*Math.PI*hz/RATE;
    phase2+=2*Math.PI*(mode==='alien'?hz*1.41:hz*1.083)/RATE;
    // Deterministic additive synthetic oscillators. NOT a waveguide / real glottis or syrinx.
    let x=0.38*Math.sin(phase)+0.13*Math.sin(2*phase)+0.06*Math.sin(3*phase);
    if(MODES[mode].dual) x+=0.18*Math.sin(phase2);
    // Control-to-sound coupling is purely illustrative and disclosed.
    const areaMean=state.areas_cm2.reduce((a,b)=>a+b,0)/state.areas_cm2.length;
    const gain=0.58+0.10*Math.min(3.0,areaMean);
    const edge=Math.min(1,i/(RATE*0.06),(count-1-i)/(RATE*0.06));
    filter=0.65*filter+0.35*x;
    let y=Math.max(-0.95,Math.min(0.95,filter*gain*Math.max(0,edge)));
    peak=Math.max(peak,Math.abs(y));
    dv.setInt16(44+i*2,Math.round(y*32767),true);
  }
  return {bytes, frames:count, peak, sample_rate:RATE, mode, epistemic_status:'toy_audio_not_physical_synthesis'};
}
