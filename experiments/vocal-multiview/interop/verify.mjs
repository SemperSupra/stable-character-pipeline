// R08-A: use an ALREADY EXISTING independent, pinned original Go audio critic.
// This script never implements an alternate F0 algorithm and never imports donor source.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {validateWaveMeasurement,interpretPitch,EXPECTED_RATE,EXPECTED_SAMPLES} from './contract.mjs';

const [dir,pcmBin,pitchBin]=process.argv.slice(2);
if(!dir||!pcmBin||!pitchBin)throw Error('usage: node verify.mjs <R06-fixture-dir> <pinned-Go-wavcheck> <pinned-Go-pitch-audit>');
const sha=b=>createHash('sha256').update(b).digest('hex');
function tool(bin,bytes){
 const tmp=fs.mkdtempSync(path.join(dir,'critic-input-'));
 const input=path.join(tmp,'test.wav');
 try{
  fs.writeFileSync(input,bytes,{flag:'wx'});
  const r=spawnSync(bin,['-wav',input],{encoding:'utf8',timeout:14000,maxBuffer:800000,env:{...process.env,GOPROXY:'off',GOSUMDB:'off'}});
  if(r.error)throw r.error;
  let decoded=null;
  if(r.stdout?.trim()){try{decoded=JSON.parse(r.stdout)}catch{throw Error(bin+': invalid JSON output');}}
  return {status:r.status,json:decoded,stderr:String(r.stderr||'').slice(0,240)};
 }finally{fs.rmSync(tmp,{recursive:true,force:true});}
}
const receipt={schema:'vocal_r08_external_go_critic.v0',classification:'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL',
 donor_repo:'SemperSupra/stable-character-pipeline',donor_sha:'2bd16b09aa3acd9e66827e44ecaf732a8f4c4d00',donor_go_module:'research/audio-critic-cpu',
 status:'PASS_REAL_INDEPENDENT_GO_SIGNAL_OBSERVER',scientific_claims:'NOT_QUALIFIED',perceptual_quality:'NOT_MEASURED',
 source_mode:'R06_ILLUSTRATIVE_TOY_ONLY',pitch_domain_hz:[70,600],modes:[],hostile_controls:[]};
let hashes=new Set();
for(const mode of ['human','avian','alien']){
 const f=fs.readFileSync(path.join(dir,mode+'.wav'));
 const digest=sha(f);hashes.add(digest);
 assert.ok(digest.length===64&&f.length===44+EXPECTED_SAMPLES*2);
 const pcm=tool(pcmBin,f);assert.equal(pcm.status,0,'Go PCM critic rejects '+mode+': '+pcm.stderr);
 const admission=validateWaveMeasurement(pcm.json,digest);assert.equal(admission.ok,true,'Go measured audio invalid '+mode+': '+admission.reason);
 const pitch=tool(pitchBin,f);assert.equal(pitch.status,0,'Go pitch CLI invalid '+mode+': '+pitch.stderr);
 const result=interpretPitch(pitch.json,mode);assert.equal(result.ok,true,'Go pitch contract invalid '+mode+': '+result.reason);
 receipt.modes.push({mode,wav_sha256:digest,pcm:{frames:pcm.json.samples,rate_hz:pcm.json.sample_rate_hz,peak:pcm.json.peak_fraction_full_scale,rms:pcm.json.rms_fraction_full_scale,zero_energy:pcm.json.silent,clipped_samples:pcm.json.near_clipped_samples},
  pitch:{donor_status:pitch.json.status,donor_estimated_hz:pitch.json.estimated_f0_hz_if_supported,donor_candidate_count:pitch.json.candidates?.length??0,interpretation:result.decision,reason:result.reason}});
}
assert.equal(hashes.size,3);
const original=fs.readFileSync(path.join(dir,'human.wav'));
function hostile(name,make,expect){const b=Buffer.from(original);make(b);const result=tool(pcmBin,b);assert.ok(expect(result,b),name+' unexpected: '+JSON.stringify(result));receipt.hostile_controls.push(name);}
hostile('corrupt_RIFF_header_rejected',b=>b.write('WRNG',0),r=>r.status!==0);
hostile('fully_silent_WAV_rejected',b=>b.fill(0,44),r=>r.status===3&&r.json?.silent===true);
hostile('fullscale_clipping_rejected',b=>{for(let i=44;i<b.length;i+=2)b.writeInt16LE(32767,i)},r=>r.status===3&&r.json?.near_clipped_samples>0);
hostile('valid_format_byte_tamper_detected_via_SHA',b=>b[48]^=8,(r,b)=>r.status===0&&r.json?.sha256===sha(b)&&r.json.sha256!==sha(original));
hostile('retimed_valid_PCM_refused_by_product_clock',b=>{b.writeUInt32LE(44100,24);b.writeUInt32LE(88200,28)},(r,b)=>r.status===0&&validateWaveMeasurement(r.json,sha(b)).reason==='CLOCK_OR_DURATION_MISMATCH');
// Independent positive frequency oracle: 160Hz stationary sine, not the R06 emitter.
const sine=Buffer.alloc(44+48000*2);original.copy(sine,0,0,44);sine.writeUInt32LE(sine.length-8,4);sine.writeUInt32LE(48000*2,40);
for(let i=0;i<48000;i++)sine.writeInt16LE(Math.round(12000*Math.sin(2*Math.PI*160*i/48000)),44+2*i);
const cp=tool(pitchBin,sine);assert.equal(cp.status,0);
assert.equal(cp.json?.status,'spectral_supported_uncalibrated','independent 160Hz control did not resolve');
assert.ok(Math.abs(cp.json.estimated_f0_hz_if_supported-160)<2);
receipt.calibration={kind:'original_160hz_stationary_sine',status:cp.json.status,estimated_hz:cp.json.estimated_f0_hz_if_supported,tolerance_hz:2};
// Deterministic noise must abstain; never certify a songbird from noise.
const noise=Buffer.from(sine);let x=0x3151abba;
for(let i=0;i<48000;i++){x^=x<<13;x^=x>>>17;x^=x<<5;noise.writeInt16LE(((x>>>1)%16000)-8000,44+i*2);}
const np=tool(pitchBin,noise);assert.equal(np.status,0);
assert.equal(np.json?.estimated_f0_hz_if_supported,0,'noise falsely certified as a single F0');
receipt.hostile_controls.push('deterministic_noise_f0_abstained');
console.log(JSON.stringify(receipt));
