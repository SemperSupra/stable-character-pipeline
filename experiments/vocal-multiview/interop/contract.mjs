// R08-A exact cross-branch donor interpretation; no internal pitch estimator.
// Observe independent audio evidence, not speaker identity/anatomy.
export const EXPECTED_RATE=48000;
export const EXPECTED_SAMPLES=144000;
export const EXPECTED_DURATION=3;
export const DONOR_PITCH_RANGE_HZ=Object.freeze([70,600]);
export const CLASSIFICATION='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL';
const STATUSES=new Set(['spectral_supported_uncalibrated','silent','nonperiodic','insufficient_samples','insufficient_energy','no_local_period','missing_fundamental_or_ambiguous','octave_or_harmonic_ambiguous','unresolved']);
const hex64=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const finite=x=>typeof x==='number'&&Number.isFinite(x);
export function validateWaveMeasurement(m,expectedSha){
 if(!m||typeof m!=='object'||!hex64(expectedSha)||m.sha256!==expectedSha)return {ok:false,reason:'SHA_MISMATCH'};
 if(m.sample_rate_hz!==EXPECTED_RATE||m.samples!==EXPECTED_SAMPLES||m.duration_seconds!==EXPECTED_DURATION)return {ok:false,reason:'CLOCK_OR_DURATION_MISMATCH'};
 if(m.silent!==false||m.near_clipped_samples!==0)return {ok:false,reason:'SILENCE_OR_CLIPPING'};
 if(!finite(m.rms_fraction_full_scale)||!finite(m.peak_fraction_full_scale)||m.rms_fraction_full_scale<=0.001||m.peak_fraction_full_scale<=0.002||m.peak_fraction_full_scale>=0.99)return {ok:false,reason:'INVALID_LEVEL'};
 if(!finite(m.f0_hz_if_confident)||!finite(m.f0_periodicity_confidence))return {ok:false,reason:'INVALID_SOURCE_INDEPENDENT_F0_FIELDS'};
 return {ok:true,reason:'PASS_INDEPENDENT_PCM_OBSERVER'};
}
export function interpretPitch(p,mode){
 if(!p||typeof p!=='object'||!STATUSES.has(p.status)||!finite(p.estimated_f0_hz_if_supported))return {ok:false,reason:'INVALID_PITCH_RECEIPT'};
 if(!Array.isArray(p.candidates)){
  if(p.status==='silent'||p.status==='nonperiodic'||p.status==='insufficient_energy'||p.status==='insufficient_samples')return {ok:true,decision:'ABSTAIN',reason:p.status};
  return {ok:false,reason:'MISSING_CANDIDATES'};
 }
 if(p.candidates.length>4096||p.candidates.some(x=>!finite(x.hz)||!finite(x.periodicity_confidence)||!finite(x.spectral_fundamental_support)||x.hz<=0||x.periodicity_confidence<0||x.periodicity_confidence>1||x.spectral_fundamental_support<0||x.spectral_fundamental_support>1))return {ok:false,reason:'INVALID_CANDIDATES'};
 if(p.status!=='spectral_supported_uncalibrated'&&p.estimated_f0_hz_if_supported!==0)return {ok:false,reason:'FALSE_NONABSTAIN'};
 if(p.status==='spectral_supported_uncalibrated'&&(p.estimated_f0_hz_if_supported<DONOR_PITCH_RANGE_HZ[0]||p.estimated_f0_hz_if_supported>DONOR_PITCH_RANGE_HZ[1]))return {ok:false,reason:'ESTIMATE_OUTSIDE_DONOR_RANGE'};
 if(mode==='avian')return {ok:true,decision:'ABSTAIN',reason:'AVIAN_CONTROL_640HZ_OUTSIDE_DONOR_MAX_600HZ',diagnostic_candidate_hz:p.estimated_f0_hz_if_supported};
 if(mode==='alien')return {ok:true,decision:'ABSTAIN',reason:'FICTIONAL_DUAL_OSCILLATOR_NOT_SINGLE_F0',diagnostic_candidate_hz:p.estimated_f0_hz_if_supported};
 if(mode!=='human')return {ok:false,reason:'UNKNOWN_MODE'};
 return {ok:true,decision:p.status==='spectral_supported_uncalibrated'?'UNCALIBRATED_CANDIDATE_NOT_SOURCE_TRUTH':'ABSTAIN',reason:p.status,diagnostic_candidate_hz:p.estimated_f0_hz_if_supported};
}
