// Produce original example *contracts* for humans/automation/agents. No real voice.
import {exampleGraph,validateGraph,projectionAt} from './graph.mjs';
import {RATE,frameAt} from '../core.mjs';
for(const kind of ['human','avian','cetacean','fish','insect','robot','alien']){
  const graph=exampleGraph(kind);
  const trace=['human','avian','alien'].includes(kind)?frameAt(kind,RATE):null;
  const views=projectionAt(graph,{sample_index:RATE,rate_hz:RATE,frame:trace});
  console.log(JSON.stringify({schema:'vocal_mechanism_demo.v0',kind,
    graph,mechanism_validation:validateGraph(graph),views,
    evidence_level:'synthetic_schematic_only',real_audio_available:false}));
}
