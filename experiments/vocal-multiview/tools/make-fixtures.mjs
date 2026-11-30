import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {MODES,traceFor,waveFor} from '../core.mjs';
const dir=process.argv[2];
if (!dir) {console.error('usage: node tools/make-fixtures.mjs OUT_DIR');process.exit(2);}
fs.mkdirSync(dir,{recursive:true});
for(const mode of Object.keys(MODES)) {
  const wave=waveFor(mode);
  const wav=path.join(dir,`${mode}.wav`);
  const json=path.join(dir,`${mode}.trace.json`);
  fs.writeFileSync(wav,wave.bytes);
  fs.writeFileSync(json,JSON.stringify(traceFor(mode))+'\n');
  console.log(JSON.stringify({mode,frames:wave.frames,peak:wave.peak,wav_sha256:createHash('sha256').update(wave.bytes).digest('hex'),trace_sha256:createHash('sha256').update(fs.readFileSync(json)).digest('hex'),epistemic_status:wave.epistemic_status}));
}
