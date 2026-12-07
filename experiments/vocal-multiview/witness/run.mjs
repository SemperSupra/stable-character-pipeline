// On-demand standalone verifier. No file writes, network, secrets, microphones or private samples.
import {auditBundle} from './audit.mjs';
import {traceFor,waveFor} from '../core.mjs';
for(const mode of ['human','avian','alien']){
  const receipt=auditBundle({mode,wav:waveFor(mode).bytes,trace:traceFor(mode)});
  console.log(JSON.stringify(receipt));
}
