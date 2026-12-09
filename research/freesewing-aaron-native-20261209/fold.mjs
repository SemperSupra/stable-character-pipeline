import { Aaron } from '@freesewing/aaron'
import { pluginTheme } from '@freesewing/plugin-theme'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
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
  const armLength=lengthBounds(fh.segments[3]).mid+lengthBounds(bh.segments[3]).mid
  const neckLength=2*(lengthBounds(fh.segments[5]).mid+lengthBounds(bh.segments[5]).mid)
  const armGap=arm.length_mm-.95*armLength,neckGap=neck.length_mm-.95*neckLength
  // These are independent observations, not silently calibrated to the donor's design rules.
  req(Number.isFinite(armGap)&&Number.isFinite(neckGap),'binding discrepancy not finite')
  const artifact={schema:'research.aaron.folded-seam-geometry.v1',units:'mm',source:'FreeSewing Aaron 4.10.2',
    treatments:{scale,chest,sa},front,back,arm,neck,seamPairs,cutline_status:'NOT_QUALIFIED',physical_fit_status:'NOT_RUN'}
  const encoded=JSON.stringify(artifact),decoded=JSON.parse(encoded)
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
