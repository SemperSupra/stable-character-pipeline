// PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL. Mechanism topology is illustrative,
// not recovered anatomical geometry, calibrated physiology or vocal synthesis.
export const SCHEMA = 'vocal_mechanism_graph.v0';
export const PROJECTION_SCHEMA = 'vocal_mechanism_projection.v0';
export const CLASSIFICATION = 'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL';
const ROLE = Object.freeze({
  driver: new Set(['airflow','muscle','electrical','hypothetical']),
  exciter: new Set(['glottal_fold','syringeal_labium','phonic_lip','sonic_muscle','tymbal_snap','oscillator','invented_membrane']),
  coupler: new Set(['oral_nasal_tract','trachea_beak','nasal_resonator','swimbladder','body_resonator','electronic_filter','imaginary_cavity']),
  radiator: new Set(['mouth_nose','beak','underwater_head','fish_body','exoskeleton','loudspeaker','imaginary_aperture']),
});
const NEXT = Object.freeze({driver:'exciter',exciter:'coupler',coupler:'radiator'});
const TRANSFER = Object.freeze({driver:'actuation',exciter:'oscillation',coupler:'radiation'});
const ID = /^[a-z][a-z0-9_-]{0,47}$/;
const MODES = new Set(['human','avian','cetacean','fish','insect','robot','alien']);
const MEDIA = new Set(['air','water','hypothetical']);
const PROJECTIONS = new Set(['airway_area_schematic','mechanism_network']);
// v0 named exemplars are deliberately narrow; a hypothetical hybrid needs a new
// explicit type rather than smuggling an insect source into a 'human' scene.
const FAMILY = Object.freeze({
  human:['airflow','glottal_fold','oral_nasal_tract','mouth_nose','air'],
  avian:['airflow','syringeal_labium','trachea_beak','beak','air'],
  cetacean:['airflow','phonic_lip','nasal_resonator','underwater_head','water'],
  fish:['muscle','sonic_muscle','swimbladder','fish_body','water'],
  insect:['muscle','tymbal_snap','body_resonator','exoskeleton','air'],
  robot:['electrical','oscillator','electronic_filter','loudspeaker','air'],
  alien:['hypothetical','invented_membrane','imaginary_cavity','imaginary_aperture','hypothetical'],
});
const assert = (p,reason) => {if(!p) throw new RangeError(reason);};
const fields = (obj, keys, label) => {
  assert(obj && typeof obj==='object' && !Array.isArray(obj),`${label}: object required`);
  assert(Object.keys(obj).sort().join('|')===keys.slice().sort().join('|'),`${label}: missing or unknown fields`);
};

export function validateGraph(graph) {
  fields(graph,['schema','kind','classification','scientific_status','medium','projection_policy','nodes','edges'],'graph');
  assert(graph.schema===SCHEMA,'unsupported graph schema');
  assert(MODES.has(graph.kind),'unknown production system');
  assert(graph.classification===CLASSIFICATION,'unsafe classification');
  assert(graph.scientific_status==='schematic_unvalidated','unqualified scientific claim');
  assert(MEDIA.has(graph.medium),'unsupported medium');
  assert(graph.medium===FAMILY[graph.kind][4],'family/medium mismatch');
  assert(PROJECTIONS.has(graph.projection_policy),'unsupported projection');
  assert(graph.projection_policy!=='airway_area_schematic'||graph.kind==='human','nonhuman cannot inherit human tract');
  assert(Array.isArray(graph.nodes) && graph.nodes.length>=4 && graph.nodes.length<=32,'node budget');
  assert(Array.isArray(graph.edges) && graph.edges.length>=3 && graph.edges.length<=64,'edge budget');
  const nodes=new Map();const counts={driver:0,exciter:0,coupler:0,radiator:0};
  for(const n of graph.nodes){
    fields(n,['id','role','mechanism','solver_state'],'node');
    assert(typeof n.id==='string'&&ID.test(n.id)&&!nodes.has(n.id),'invalid or duplicate node id');
    assert(Object.hasOwn(ROLE,n.role)&&ROLE[n.role].has(n.mechanism),'invalid node role/mechanism');
    assert(n.mechanism===FAMILY[graph.kind][['driver','exciter','coupler','radiator'].indexOf(n.role)],'family/organ mismatch');
    assert(n.solver_state==='not_integrated','unsupported real solver claim');
    counts[n.role]++;nodes.set(n.id,n);
  }
  assert(counts.driver>=1&&counts.exciter>=1&&counts.exciter<=4&&counts.coupler>=1&&counts.radiator>=1,'incomplete source topology');
  const pairs=new Set(),inbound=new Map(),outbound=new Map();
  for(const e of graph.edges){
    fields(e,['from','to','transfer'],'edge');
    const a=nodes.get(e.from),b=nodes.get(e.to);
    assert(a&&b&&e.from!==e.to,'dangling or self edge');
    assert(NEXT[a.role]===b.role&&TRANSFER[a.role]===e.transfer,'unsupported causal transfer');
    const key=`${e.from}/${e.to}`;
    assert(!pairs.has(key),'duplicate edge');pairs.add(key);
    inbound.set(e.to,(inbound.get(e.to)||0)+1);outbound.set(e.from,(outbound.get(e.from)||0)+1);
  }
  for(const n of nodes.values()){
    if(n.role!=='driver')assert((inbound.get(n.id)||0)>0,`disconnected input ${n.id}`);
    if(n.role!=='radiator')assert((outbound.get(n.id)||0)>0,`disconnected output ${n.id}`);
  }
  return Object.freeze({schema:SCHEMA,kind:graph.kind,exciter_count:counts.exciter,driver_count:counts.driver,
    medium:graph.medium,projection_policy:graph.projection_policy,scientific_status:graph.scientific_status});
}

// Keep named mechanism examples separate from biology; templates are synthetic hypotheses.
const CONFIG={
  human:['airflow','glottal_fold',1,'oral_nasal_tract','mouth_nose','air','airway_area_schematic'],
  avian:['airflow','syringeal_labium',2,'trachea_beak','beak','air','mechanism_network'],
  cetacean:['airflow','phonic_lip',2,'nasal_resonator','underwater_head','water','mechanism_network'],
  fish:['muscle','sonic_muscle',1,'swimbladder','fish_body','water','mechanism_network'],
  insect:['muscle','tymbal_snap',2,'body_resonator','exoskeleton','air','mechanism_network'],
  robot:['electrical','oscillator',1,'electronic_filter','loudspeaker','air','mechanism_network'],
  alien:['hypothetical','invented_membrane',3,'imaginary_cavity','imaginary_aperture','hypothetical','mechanism_network'],
};
export function exampleGraph(kind){
  assert(Object.hasOwn(CONFIG,kind),'unknown graph template');
  const [d,x,n,c,r,medium,projection_policy]=CONFIG[kind];
  const nodes=[{id:'driver',role:'driver',mechanism:d,solver_state:'not_integrated'},
    ...Array.from({length:n},(_,i)=>({id:`source_${i+1}`,role:'exciter',mechanism:x,solver_state:'not_integrated'})),
    {id:'coupler',role:'coupler',mechanism:c,solver_state:'not_integrated'},
    {id:'radiator',role:'radiator',mechanism:r,solver_state:'not_integrated'}];
  const edges=[...Array.from({length:n},(_,i)=>({from:'driver',to:`source_${i+1}`,transfer:'actuation'})),
    ...Array.from({length:n},(_,i)=>({from:`source_${i+1}`,to:'coupler',transfer:'oscillation'})),
    {from:'coupler',to:'radiator',transfer:'radiation'}];
  const graph={schema:SCHEMA,kind,classification:CLASSIFICATION,scientific_status:'schematic_unvalidated',
    medium,projection_policy,nodes,edges};
  validateGraph(graph);return graph;
}

// Projection is a view contract over a source-neutral graph, NEVER a biomechanics solver.
// The area plot is permissible for the existing human educational proxy only.
export function projectionAt(graph,{sample_index,rate_hz,frame=null}) {
  const c=validateGraph(graph);
  assert(Number.isSafeInteger(sample_index)&&sample_index>=0,'invalid sample clock');
  assert(Number.isSafeInteger(rate_hz)&&rate_hz>=8000&&rate_hz<=192000,'invalid sample rate');
  if(frame!==null){
    assert(frame&&frame.sample_index===sample_index&&frame.mode===graph.kind,'trace and graph disagree');
    assert(frame.model_version==='vocal_multiview_proxy.v0'&&rate_hz===48000&&sample_index<=144000,'R06 frame model/clock/duration mismatch');
    assert(frame.classification===CLASSIFICATION&&frame.epistemic_status==='illustrative_proxy_not_anatomical_measurement','invalid source provenance');
  }
  const area=c.projection_policy==='airway_area_schematic'&&frame!==null?frame.areas_cm2:null;
  if(area!==null)assert(Array.isArray(area)&&area.length===10&&area.every(v=>Number.isFinite(v)&&v>0),'invalid illustrative tract areas');
  const shared={sample_index,rate_hz,mechanism_ids:graph.nodes.map(n=>n.id),
    measured_pressure:'not_measured',measured_velocity:'not_measured',scientific_status:c.scientific_status};
  return {schema:PROJECTION_SCHEMA,kind:c.kind,classification:CLASSIFICATION,
    view_2d:{...shared,representation:graph.kind==='human'?'sagittal_schematic':'mechanism_schematic'},
    view_2_5d:{...shared,representation:area?'illustrative_area_profile':'mechanism_network',areas_cm2:area?[...area]:null},
    view_3d:{...shared,representation:'procedural_mechanism_schematic_no_anatomical_mesh'},
    can_synthesize_biological_voice:false};
}
