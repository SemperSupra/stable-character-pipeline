// Writes original synthetic source+one single scene_audio.v1 candidate per mode.
// No package downloads, microphones, network, private identity or actual scene mix.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {waveFor,traceFor} from '../core.mjs';
import {exampleGraph} from '../topology/graph.mjs';
import {inspect,sceneCandidate} from './bridge.mjs';
const [root]=process.argv.slice(2);
if(!root||root.includes('\0'))throw Error('usage: node run.mjs <new-output-dir>');
fs.mkdirSync(root,{mode:0o700});
for(const mode of ['human','avian','alien']){
  const dir=path.join(root,mode);fs.mkdirSync(dir,{mode:0o700});
  const wav=waveFor(mode).bytes,trace=traceFor(mode);
  const entityId=`fictional_${mode}_1`,sceneId=`synthetic_scene_${mode}`;
  const m=sceneCandidate({mode,sceneId,entityId,wavSHA:createHash('sha256').update(wav).digest('hex')});
  const r=inspect({mode,sourceId:`original_${mode}_source`,entityId,sceneId,
    originSample:0,wav,trace,graph:exampleGraph(mode),manifest:m});
  fs.writeFileSync(path.join(dir,'dry.wav'),wav,{flag:'wx',mode:0o600});
  fs.writeFileSync(path.join(dir,'scene.json'),JSON.stringify(m,null,2)+'\n',{flag:'wx',mode:0o600});
  fs.writeFileSync(path.join(dir,'bridge.json'),JSON.stringify(r,null,2)+'\n',{flag:'wx',mode:0o600});
  console.log(JSON.stringify({mode,scene:sceneId,wav_sha256:r.wav_sha256,manifest_sha256:r.manifest_sha256,
    source_id:r.source_id,scene_status:r.scene_status}));
}
