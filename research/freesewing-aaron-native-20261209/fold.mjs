import { Aaron } from '@freesewing/aaron'
import { pluginTheme } from '@freesewing/plugin-theme'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { curvePlan } from './curve_refine.mjs'
import { req, hash, base, dist, pxy, signedArea, integralArea, flatten, extract, triangulate } from './semantic.mjs'
const eq=(a,b)=>dist(a,b)<1e-7
const names=['fold','hem','side','armhole','shoulder','neck']
function semanticHalf(part,prefix){
  const landmarks=[prefix+'Neck',prefix+'Hem','hem','armhole','strapRight','strapLeft'].map(k=>pxy(part.points[k]))
  const {segments,zero}=extract(part.paths.seam)
  req(segments.length===6,'unexpected native seam segmentation')
  for(let i=0;i<6;i++)req(eq(segments[i][0],landmarks[i])&&eq(segments[i].at(-1),landmarks[(i+1)%6]),'native landmark mismatch '+names[i])
  req(segments[0].length===2,'fold not straight')
  return {segments,zero}
}
function lengthBounds(p){
  let out=[p[0]];const [lo,hi]=flatten(p,.005,out);return {lo,hi,mid:(lo+hi)/2}
}
function expanded(half){
  const seg=half.segments,fold=seg[0],A=fold[0],B=fold[1],v=[B[0]-A[0],B[1]-A[1]],l2=v[0]*v[0]+v[1]*v[1]
  req(l2>0,'zero fold')
  const reflect=p=>{const t=((p[0]-A[0])*v[0]+(p[1]-A[1])*v[1])/l2;return [2*(A[0]+t*v[0])-p[0],2*(A[1]+t*v[1])-p[1]]}
  const chain=seg.slice(1)
  const mirror=chain.slice().reverse().map(p=>p.slice().reverse().map(reflect))
  const full=chain.concat(mirror)
  let poly=[full[0][0]],lo=0,hi=0,area=0
  for(let i=0;i<full.length;i++){
    const p=full[i];req(eq(p.at(-1),full[(i+1)%full.length][0]),'expanded contour discontinuity')
    const [l,h]=flatten(p,.005,poly);lo+=l;hi+=h;area+=integralArea(p)
  }
  req(eq(poly[0],poly.at(-1)),'unfolded contour open');poly.pop()
  poly=poly.filter((p,i)=>i===0||dist(p,poly[i-1])>1e-8)
  const mesh=triangulate(poly)
  const halfArea=Math.abs(seg.reduce((a,p)=>a+integralArea(p),0))
  const doubledArea=Math.abs(area),polygonArea=Math.abs(signedArea(poly))
  req(Math.abs(doubledArea-2*halfArea)<1e-8*Math.max(1,doubledArea),'mirror area')
  req(Math.abs(doubledArea-polygonArea)<Math.max(1,.0005*doubledArea),'unfolded curve mesh area')
  const expected=2*chain.reduce((s,p)=>s+lengthBounds(p).mid,0)
  req(expected>=lo-.02&&expected<=hi+.02,'expanded perimeter oracle')
  const landmarks={hem:['foldHem','hem'],side:['hem','armhole'],armhole:['armhole','strapRight'],shoulder:['strapRight','strapLeft'],neck:['strapLeft','foldNeck']}
  const semantic=[...names.slice(1).map(role=>({copy:'original',role,landmarks:landmarks[role]})),...names.slice(1).reverse().map(role=>({copy:'mirrored',role,landmarks:landmarks[role].slice().reverse()}))]
  return {segments:full,semantic,vertices:poly,faces:mesh.tri,half_area_mm2:halfArea,area_mm2:doubledArea,
    polygon_area_mm2:polygonArea,perimeter_bounds_mm:[lo,hi],mesh_area_mm2:mesh.area}
}
function binding(part){
  const {segments}=extract(part.paths.seam)
  req(segments.length===4&&segments.every(s=>s.length===2),'nonrectangular native binding')
  const w=dist(pxy(part.points.topLeft),pxy(part.points.topRight)),l=dist(pxy(part.points.topLeft),pxy(part.points.bottomLeft))
  req(w>0&&l>0,'binding size')
  const area=Math.abs(segments.reduce((s,p)=>s+integralArea(p),0))
  req(Math.abs(area-w*l)<1e-7*Math.max(1,area),'binding area')
  return {width_mm:w,length_mm:l,segments}
}
function pairMetrics(front,back,role,copy){
  const find=p=>p.semantic.findIndex(s=>s.role===role&&s.copy===copy)
  const a=find(front),b=find(back)
  req(a>=0&&b>=0,'missing semantic pair')
  const l=lengthBounds(front.segments[a]),r=lengthBounds(back.segments[b])
  return {role,copy,front:a,back:b,front_mm:l.mid,back_mm:r.mid,absolute_gap_mm:Math.abs(l.mid-r.mid),
    endpoint_map:'same_landmark_parameter',front_landmarks:front.semantic[a].landmarks,back_landmarks:back.semantic[b].landmarks,screen:'CANDIDATE_ONLY'}
}
function validatePair(p,f,b){
  req(['side','shoulder'].includes(p.role)&&['original','mirrored'].includes(p.copy),'invalid pair semantics')
  req(f.semantic[p.front]?.role===p.role&&b.semantic[p.back]?.role===p.role&&
      f.semantic[p.front].copy===p.copy&&b.semantic[p.back].copy===p.copy,'wrong segment identity')
  req(p.endpoint_map==='same_landmark_parameter','wrong landmark parameter direction')
  const a=f.semantic[p.front].landmarks,z=b.semantic[p.back].landmarks
  req(JSON.stringify(a)===JSON.stringify(z)&&JSON.stringify(p.front_landmarks)===JSON.stringify(a)&&JSON.stringify(p.back_landmarks)===JSON.stringify(z),'endpoint landmark mismatch')
}
// Arc-length correspondence preserves original endpoint semantics; it is
// not an assumption that equal fractions imply equal absolute seam lengths.
function splitAt(p,t){
  const mix=(a,b)=>a.map((x,i)=>x+(b[i]-x)*t)
  if(p.length===2){const m=mix(...p);return [[p[0],m],[m,p[1]]]}
  const a=mix(p[0],p[1]),b=mix(p[1],p[2]),c=mix(p[2],p[3]),d=mix(a,b),e=mix(b,c),m=mix(d,e)
  return [[p[0],a,d,m],[m,e,c,p[3]]]
}
function arc(p,t=1){
  if(t===0)return [0,0]
  const x=t===1?p:splitAt(p,t)[0],out=[x[0]]
  return flatten(x,.0001,out)
}
function simpson(p,t){
  if(p.length===2)return t*dist(p[0],p[1])
  const speed=u=>Math.hypot(...p[0].map((_,k)=>3*((1-u)**2*(p[1][k]-p[0][k])+2*u*(1-u)*(p[2][k]-p[1][k])+u*u*(p[3][k]-p[2][k]))))
  const n=512,dt=t/n
  let sum=speed(0)+speed(t)
  for(let i=1;i<n;i++)sum+=(i%2?4:2)*speed(i*dt)
  return sum*dt/3
}
function arcNode(p,f,total){
  if(f===0)return {t:0,point:p[0],bounds:[0,0],replay:0}
  if(f===1)return {t:1,point:p.at(-1),bounds:total,replay:0}
  const target=f*(total[0]+total[1])/2
  let lo=0,hi=1
  for(let i=0;i<32;i++){
    const m=(lo+hi)/2,b=arc(p,m)
    if((b[0]+b[1])/2<target)lo=m;else hi=m
  }
  const t=(lo+hi)/2,bounds=arc(p,t),point=splitAt(p,t)[0].at(-1)
  const replay=Math.abs(simpson(p,t)-f*simpson(p,1))
  req(replay<.001,'arc fraction replay')
  req(bounds[0]<=f*total[1]+.0002&&bounds[1]>=f*total[0]-.0002,'arc fraction bounds')
  return {t,point,bounds,replay}
}
function lengthDiagnostic(A,B){
  const signed=[A[0]-B[1],A[1]-B[0]]
  const raw=signed[0]>0||signed[1]<0?'DISJOINT_LENGTH_BOUNDS':'OVERLAPPING_LENGTH_BOUNDS'
  // Floating chord/control-polygon estimates are not directed-rounded
  // intervals. A small computed separation is unresolved, not certified.
  // This margin is an exploratory numerical diagnostic, not fit tolerance.
  const margin=.0001
  const gap=Math.max(signed[0],-signed[1],0)
  return {signed,raw,margin,classification:gap>margin?'OBSERVED_SEPARATION_ABOVE_DIAGNOSTIC_MARGIN':'NUMERICALLY_UNRESOLVED'}
}
function matchedSeam(front,back,pair,pitch){
  validatePair(pair,front,back)
  req(Number.isFinite(pitch)&&pitch>0,'invalid pitch')
  const a=front.segments[pair.front],b=back.segments[pair.back],A=arc(a),B=arc(b)
  req(A[0]>0&&B[0]>0,'degenerate seam')
  const L=simpson(a,1),R=simpson(b,1)
  req(L>=A[0]-.0001&&L<=A[1]+.0001&&R>=B[0]-.0001&&R<=B[1]+.0001,'independent length bounds')
  const n=Math.ceil(Math.max(A[1],B[1])/pitch)
  req(n>0&&n<=2000,'stitch count bound')
  let previous=null,maxReplay=0,maxLocalGap=0
  const samples=[]
  for(let i=0;i<=n;i++){
    const f=i/n,x=arcNode(a,f,A),y=arcNode(b,f,B)
    if(previous){
      req(x.t>previous.x.t&&y.t>previous.y.t,'nonmonotonic correspondence')
      const left=simpson(a,x.t)-simpson(a,previous.x.t),right=simpson(b,y.t)-simpson(b,previous.y.t)
      req(left<=pitch+.002&&right<=pitch+.002&&left>0&&right>0,'stitch pitch')
      maxLocalGap=Math.max(maxLocalGap,Math.abs(left-right))
    }
    maxReplay=Math.max(maxReplay,x.replay,y.replay)
    samples.push({fraction:f,front_t:x.t,back_t:y.t,front_point:x.point,back_point:y.point})
    previous={x,y}
  }
  const diagnostic=lengthDiagnostic(A,B),signed=diagnostic.signed,lengthClass=diagnostic.classification
  return {role:pair.role,copy:pair.copy,pitch_mm:pitch,intervals:n,front_bounds_mm:A,back_bounds_mm:B,
    independent_front_mm:L,independent_back_mm:R,signed_gap_bounds_mm:signed,length_class:lengthClass,
    raw_length_class:diagnostic.raw,diagnostic_margin_mm:diagnostic.margin,
    max_local_gap_mm:maxLocalGap,max_fraction_replay_mm:maxReplay,samples,physical_sewing:'NOT_RUN'}
}
function matchingControls(){
  const p=[[0,0],[1,0],[2,0],[3,0]],q=[[0,0],[3,0]],a=arcNode(p,.25,arc(p))
  req(Math.abs(a.point[0]-.75)<1e-7,'linear cubic oracle')
  req(Math.abs(simpson(q,1)-3)<1e-12,'line oracle')
  const stretched=[[0,0],[0,2],[4,2],[4,0]]
  const l=arc(stretched),m=simpson(stretched,1)
  req(l[0]<=m+.0001&&m<=l[1]+.0001,'curved arc oracle')
  const reverse=stretched.slice().reverse()
  req(dist(arcNode(stretched,.25,l).point,arcNode(reverse,.75,arc(reverse)).point)<.001,'reversal oracle')
  req(lengthDiagnostic([60,60],[60+2e-14,60+2e-14]).classification==='NUMERICALLY_UNRESOLVED','roundoff false separation')
  req(lengthDiagnostic([60,60],[72,72]).classification==='OBSERVED_SEPARATION_ABOVE_DIAGNOSTIC_MARGIN','genuine absolute mismatch hidden')
  req(lengthDiagnostic([59.999,60.001],[60,60.002]).classification==='NUMERICALLY_UNRESOLVED','overlap is not equivalence')
  return 7
}
// Remesh each full panel at the matched seam samples, not merely a
// correspondence table beside an unrelated triangulation. Non-seam curves
// retain the original flattening rule. No sewing or absolute fit claim.
function boundaryMesh(panel,pairs,matches,side,pitch){
  const poly=[], chains=[]
  for(let i=0;i<panel.segments.length;i++){
    const p=panel.segments[i],pair=pairs.find(x=>x[side]===i)
    let nodes
    if(pair){
      const m=matches.find(x=>x.role===pair.role&&x.copy===pair.copy&&x.pitch_mm===pitch)
      req(m&&m.samples.length===m.intervals+1,'missing seam nodes')
      nodes=m.samples.map(x=>x[side+'_point'])
    }else{
      nodes=[p[0]];flatten(p,.005,nodes)
      nodes=nodes.filter((x,j)=>j===0||dist(x,nodes[j-1])>1e-8)
    }
    req(nodes.length>=2&&eq(nodes[0],p[0])&&eq(nodes.at(-1),p.at(-1)),'boundary endpoints')
    const start=poly.length
    poly.push(...nodes.slice(0,-1))
    chains.push({segment:i,indices:Array.from({length:nodes.length},(_,j)=>start+j)})
  }
  for(const c of chains)c.indices=c.indices.map(i=>i%poly.length)
  const mesh=triangulate(poly),faces=mesh.tri
  const areaError=Math.abs(mesh.area-panel.area_mm2)
  req(areaError<=Math.max(1,.01*panel.area_mm2),'remesh curve area budget')
  const result={vertices:poly,faces,chains,area_mm2:mesh.area,curve_area_mm2:panel.area_mm2,area_error_mm2:areaError}
  verifyBoundary(result)
  return result
}
function verifyBoundary(mesh){
  const {vertices:v,faces,chains}=mesh,n=v.length
  req(n>=3&&faces.length===n-2,'disk triangle count')
  const edges=new Map(),key=(a,b)=>a<b?a+':'+b:b+':'+a
  let area=0
  for(const t of faces){
    req(t.length===3&&new Set(t).size===3&&t.every(i=>Number.isInteger(i)&&i>=0&&i<n),'invalid triangle index')
    const [a,b,c]=t.map(i=>v[i])
    const z=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    req(z>1e-8,'triangle winding');area+=z/2
    for(let i=0;i<3;i++){const k=key(t[i],t[(i+1)%3]);edges.set(k,(edges.get(k)||0)+1)}
  }
  const boundary=new Set(v.map((_,i)=>key(i,(i+1)%n)))
  req(edges.size===2*n-3&&[...edges].every(([k,c])=>c===(boundary.has(k)?1:2))&&[...boundary].every(k=>edges.get(k)===1),'disk incidence')
  const observed=new Set()
  for(const c of chains)for(let j=1;j<c.indices.length;j++){
    const a=c.indices[j-1],b=c.indices[j]
    req(Number.isInteger(a)&&a>=0&&a<n&&b===(a+1)%n,'chain order')
    const k=key(a,b);req(!observed.has(k)&&edges.get(k)===1,'chain incidence');observed.add(k)
  }
  req(observed.size===n&&Math.abs(area-Math.abs(signedArea(v)))<=1e-7*Math.max(1,area),'coverage/area')
}
function verifyCorrespondence(f,b,p,m){
  const A=f.chains[p.front].indices,B=b.chains[p.back].indices
  req(A.length===B.length&&A.length===m.samples.length,'seam chain count')
  for(let i=0;i<A.length;i++){
    req(eq(f.vertices[A[i]],m.samples[i].front_point)&&eq(b.vertices[B[i]],m.samples[i].back_point),'seam node binding')
  }
  return {role:p.role,copy:p.copy,front_indices:A,back_indices:B}
}
const meshRows=[]
function remesh(front,back,pairs,matches,pitch){
  const f=boundaryMesh(front,pairs,matches,'front',pitch),b=boundaryMesh(back,pairs,matches,'back',pitch)
  const links=pairs.map(p=>verifyCorrespondence(f,b,p,matches.find(x=>x.role===p.role&&x.copy===p.copy&&x.pitch_mm===pitch)))
  let rejected=0
  const mutate=(x,fn)=>{const a=JSON.parse(JSON.stringify(x));fn(a);return a}
  const bad=[
    ()=>verifyBoundary(mutate(f,x=>x.faces.pop())),
    ()=>verifyBoundary(mutate(f,x=>x.faces[0].reverse())),
    ()=>verifyBoundary(mutate(f,x=>x.chains[0].indices.reverse())),
    ()=>verifyCorrespondence(f,mutate(b,x=>x.chains[pairs[0].back].indices.reverse()),pairs[0],matches.find(x=>x.role===pairs[0].role&&x.copy===pairs[0].copy&&x.pitch_mm===pitch))
  ]
  for(const test of bad){try{test()}catch{rejected++}}
  req(rejected===bad.length,'remesh negative control')
  return {pitch,front:f,back:b,links,rejected}
}
const matchingRows=[]
function draft(scale,chest,sa){
  const measurements={}
  for(const [k,v] of Object.entries(base))measurements[k]=k==='shoulderSlope'?v:Math.round(v*scale*(k==='chest'?chest:1))
  const pattern=new Aaron({measurements,units:'metric',sa,expand:true}).use(pluginTheme)
  req(pattern.getConfig().measurements.every(k=>Number.isFinite(measurements[k])&&measurements[k]>0),'missing native measurement')
  pattern.draft()
  const parts=pattern.parts[0]
  const get=n=>{const p=parts['aaron.'+n]??Object.values(parts).find(p=>p.name==='aaron.'+n);req(p?.paths?.seam,'missing native '+n);return p}
  const fh=semanticHalf(get('front'),'cf'),bh=semanticHalf(get('back'),'cb')
  const front=expanded(fh),back=expanded(bh)
  const arm=binding(get('armBinding')),neck=binding(get('neckBinding'))
  const seamPairs=['side','shoulder'].flatMap(role=>['original','mirrored'].map(copy=>pairMetrics(front,back,role,copy)))
  for(const p of seamPairs)validatePair(p,front,back)
  const matches=seamPairs.flatMap(p=>[5,10].map(pitch=>matchedSeam(front,back,p,pitch)))
  let matchRejected=0
  for(const pitch of [0,-1,NaN]){try{matchedSeam(front,back,seamPairs[0],pitch)}catch{matchRejected++}}
  req(matchRejected===3,'invalid matching pitch accepted')
  matchingRows.push({scale,chest,sa,matchRejected,matches})
  meshRows.push({scale,chest,sa,meshes:[5,10].map(pitch=>remesh(front,back,seamPairs,matches,pitch))})
  const armLength=lengthBounds(fh.segments[3]).mid+lengthBounds(bh.segments[3]).mid
  const neckLength=2*(lengthBounds(fh.segments[5]).mid+lengthBounds(bh.segments[5]).mid)
  const armGap=arm.length_mm-.95*armLength,neckGap=neck.length_mm-.95*neckLength
  // These are independent observations, not silently calibrated to the donor's design rules.
  req(Number.isFinite(armGap)&&Number.isFinite(neckGap),'binding discrepancy not finite')
  const artifact={schema:'research.aaron.folded-seam-geometry.v1',units:'mm',source:'FreeSewing Aaron 4.10.2',
    treatments:{scale,chest,sa},front,back,arm,neck,seamPairs,cutline_status:'NOT_QUALIFIED',physical_fit_status:'NOT_RUN'}
  const encoded=JSON.stringify(artifact),decoded=JSON.parse(encoded)
  if(process.argv.includes('--exact-curve-receipt')&&sa===0&&((scale===.9&&chest===.96)||(scale===1&&chest===1.04)||(scale===1.1&&chest===1.04))){
    const plans=[6,12].map(cap=>curvePlan(front,back,seamPairs,cap,{splitAt,arc,arcNode}))
    const payload=JSON.stringify({source_json:encoded,source_sha256:createHash('sha256').update(encoded).digest('hex'),plans})
    console.log('EXACT_CURVE_PAIR '+payload)
  }
  req(JSON.stringify(decoded)===encoded&&decoded.units==='mm','serialization roundtrip')
  for(const p of decoded.seamPairs)validatePair(p,decoded.front,decoded.back)
  for(const panel of [decoded.front,decoded.back]){
    req(panel.faces.every(t=>t.length===3&&t.every(i=>Number.isInteger(i)&&i>=0&&i<panel.vertices.length)),'invalid roundtrip face')
    const area=Math.abs(panel.segments.reduce((s,p)=>s+integralArea(p),0))
    req(Math.abs(area-panel.area_mm2)<1e-8*Math.max(1,area),'roundtrip curve area')
  }
  let negative=0
  const p=seamPairs[0]
  for(const bad of [{...p,back:back.semantic.findIndex(s=>s.role==='shoulder'&&s.copy===p.copy)},{...p,endpoint_map:'reverse_boundary_parameter'},{...p,back_landmarks:p.back_landmarks.slice().reverse()}]){try{validatePair(bad,front,back)}catch{negative++}}
  req(negative===3,'semantic pair negative')
  return {scale,chest,sa,serialized_bytes:Buffer.byteLength(encoded),geometry_sha256:hash(decoded),negative,
    front:{vertices:front.vertices.length,triangles:front.faces.length,half_area_mm2:front.half_area_mm2,area_mm2:front.area_mm2,polygon_area_mm2:front.polygon_area_mm2},
    back:{vertices:back.vertices.length,triangles:back.faces.length,half_area_mm2:back.half_area_mm2,area_mm2:back.area_mm2,polygon_area_mm2:back.polygon_area_mm2},
    seamPairs,arm_binding_mm:arm.length_mm,neck_binding_mm:neck.length_mm,arm_opening_mm:armLength,neck_opening_mm:neckLength,arm_expected_95_gap_mm:armGap,neck_expected_95_gap_mm:neckGap}
}
const rows=[]
for(const scale of [.9,1,1.1])for(const chest of [.96,1.04])for(const sa of [0,10])rows.push(draft(scale,chest,sa))
const lock=readFileSync(new URL('./package-lock.json',import.meta.url),'utf8')
console.log('FOLD_RECEIPT_BEGIN')
console.log(JSON.stringify({scope:'native half seam expansion, explicit candidate correspondence, internal canonical geometry roundtrip; not cutline or physical fit',cases:rows.length,full_panels:rows.length*2,
  negative_controls:rows.reduce((s,r)=>s+r.negative,0),rows,lock_sha256:createHash('sha256').update(lock).digest('hex')}))
console.log('FOLD_RECEIPT_END')


req(matchingRows.length===12&&matchingRows.every(r=>r.matches.length===8),'matched seam DOE coverage')
console.log('MATCHED_SEAM_RECEIPT_BEGIN')
console.log(JSON.stringify({scope:'native donor seam geometry and independent arc-length correspondence; not stitched mesh boundary, cutline or physical sewing',
  cases:matchingRows.length,paired_discretizations:matchingRows.reduce((s,r)=>s+r.matches.length,0),analytic_controls:matchingControls(),rows:matchingRows}))
console.log('MATCHED_SEAM_RECEIPT_END')

req(meshRows.length===12&&meshRows.every(r=>r.meshes.length===2),'mesh DOE coverage')
// Retain compact per-case counts and one complete witness for each pitch;
// avoid printing enormous repeated native topology arrays into CI logs.
const meshSummary=meshRows.map((r,j)=>({...r,meshes:r.meshes.map(m=>({pitch:m.pitch,rejected:m.rejected,
  front:{vertices:m.front.vertices.length,faces:m.front.faces.length,area_error_mm2:m.front.area_error_mm2,curve_area_mm2:m.front.curve_area_mm2},
  back:{vertices:m.back.vertices.length,faces:m.back.faces.length,area_error_mm2:m.back.area_error_mm2,curve_area_mm2:m.back.curve_area_mm2},
  links:m.links,mesh_sha256:hash([m.front,m.back]),witness:j===0?{front:m.front,back:m.back}:null}))}))
console.log('MATCHED_BOUNDARY_RECEIPT_BEGIN')
console.log(JSON.stringify({scope:'native planar contour mesh with matched ordered boundary indices; no sewn topology or fit',cases:meshRows.length,rows:meshSummary}))
console.log('MATCHED_BOUNDARY_RECEIPT_END')

if(process.argv.includes('--full-mesh-receipt')){
  for(const r of meshRows)for(const m of r.meshes){
    const geometry_json=JSON.stringify([m.front,m.back])
    console.log('FULL_MESH_PAIR '+JSON.stringify({scale:r.scale,chest:r.chest,sa:r.sa,pitch:m.pitch,geometry_json,sha256:createHash('sha256').update(geometry_json).digest('hex')}))
  }
}
