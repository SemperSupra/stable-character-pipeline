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
