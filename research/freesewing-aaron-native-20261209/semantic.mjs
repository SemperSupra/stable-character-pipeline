import { createHash } from 'node:crypto'
import { Aaron } from '@freesewing/aaron'
import { pluginTheme } from '@freesewing/plugin-theme'
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
const req=(ok,msg)=>{if(!ok)throw Error(msg)}
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
const base={biceps:330,chest:1000,hips:980,hpsToWaistBack:470,hpsToBust:255,waistToArmpit:235,neck:390,shoulderSlope:15,shoulderToShoulder:440,waistToHips:175}
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
const mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2]
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
const pxy=p=>{req(p&&Number.isFinite(p.x)&&Number.isFinite(p.y),'invalid native point');return [p.x,p.y]}
function signedArea(poly){return poly.reduce((sum,p,i)=>{const q=poly[(i+1)%poly.length];return sum+p[0]*q[1]-p[1]*q[0]},0)/2}
function integralArea(p){
  // Exact polynomial Green integral for lines/cubic Beziers, separate from polygon triangulation.
  let a
  if(p.length===2)a=[p[0],p[1].map((x,i)=>x-p[0][i])]
  else a=[p[0],p[1].map((x,i)=>3*(x-p[0][i])),p[2].map((x,i)=>3*(p[0][i]-2*p[1][i]+x)),p[3].map((x,i)=>x-p[0][i]+3*(p[1][i]-p[2][i]))]
  let sum=0
  for(let i=0;i<a.length;i++)for(let j=1;j<a.length;j++)sum+=j*(a[i][0]*a[j][1]-a[i][1]*a[j][0])/(i+j)
  return sum/2
}
function flatten(p,tol,output,depth=0){
  const chord=dist(p[0],p.at(-1)),upper=p.slice(1).reduce((s,q,i)=>s+dist(p[i],q),0)
  if(p.length===2 || (upper-chord<tol && (chord<1e-10 || Math.max(...p.slice(1,-1).map(q=>Math.abs(cross(p[0],p.at(-1),q))/chord))<.035))){
    output.push(p.at(-1));return [chord,upper]
  }
  req(depth<24,'subdivision limit')
  const ab=mid(p[0],p[1]),bc=mid(p[1],p[2]),cd=mid(p[2],p[3]),abc=mid(ab,bc),bcd=mid(bc,cd),m=mid(abc,bcd)
  const l=flatten([p[0],ab,abc,m],tol/2,output,depth+1),r=flatten([m,bcd,cd,p[3]],tol/2,output,depth+1)
  return [l[0]+r[0],l[1]+r[1]]
}
function extract(path){
  req(path&&Array.isArray(path.ops)&&path.ops[0]?.type==='move'&&path.ops.at(-1)?.type==='close','one closed native seam required')
  let start=pxy(path.ops[0].to),cur=start,segments=[],zero=0
  for(let i=1;i<path.ops.length;i++){
    const op=path.ops[i];let p
    if(op.type==='line')p=[cur,pxy(op.to)]
    else if(op.type==='curve')p=[cur,pxy(op.cp1),pxy(op.cp2),pxy(op.to)]
    else if(op.type==='close'&&i===path.ops.length-1)p=[cur,start]
    else throw Error('unsupported seam operation '+op.type)
    if(p.every(x=>dist(x,p[0])<1e-10))zero++
    else segments.push(p)
    cur=p.at(-1)
  }
  req(segments.length>=3&&dist(cur,start)<1e-9,'open/degenerate seam')
  return {segments,zero}
}
function orient(a,b,c){const x=cross(a,b,c);return x>1e-8?1:x< -1e-8?-1:0}
function on(a,b,p){return orient(a,b,p)===0&&p[0]>=Math.min(a[0],b[0])-1e-8&&p[0]<=Math.max(a[0],b[0])+1e-8&&p[1]>=Math.min(a[1],b[1])-1e-8&&p[1]<=Math.max(a[1],b[1])+1e-8}
function intersects(a,b,c,d){let x=orient(a,b,c),y=orient(a,b,d),z=orient(c,d,a),w=orient(c,d,b);return (x*y<0&&z*w<0)||on(a,b,c)||on(a,b,d)||on(c,d,a)||on(c,d,b)}
function simple(poly){
  for(let i=0;i<poly.length;i++)for(let j=i+1;j<poly.length;j++){
    if(j===i+1||(i===0&&j===poly.length-1))continue
    if(intersects(poly[i],poly[(i+1)%poly.length],poly[j],poly[(j+1)%poly.length]))return false
  }
  return true
}
function triangulate(poly){
  req(poly.length>=3&&simple(poly),'self-intersecting or degenerate polygon')
  let ids=poly.map((_,i)=>i),tri=[]
  if(signedArea(poly)<0)ids.reverse()
  while(ids.length>3){
    let found=false
    for(let i=0;i<ids.length;i++){
      const a=ids[(i+ids.length-1)%ids.length],b=ids[i],c=ids[(i+1)%ids.length]
      if(cross(poly[a],poly[b],poly[c])<=1e-8)continue
      if(ids.some(j=>![a,b,c].includes(j)&&[cross(poly[a],poly[b],poly[j]),cross(poly[b],poly[c],poly[j]),cross(poly[c],poly[a],poly[j])].every(x=>x>=-1e-8)))continue
      tri.push([a,b,c]);ids.splice(i,1);found=true;break
    }
    req(found,'no valid ear')
  }
  req(cross(...ids.map(i=>poly[i]))>1e-8,'degenerate final triangle')
  tri.push(ids.slice())
  const edgeCount=new Map()
  for(const t of tri)for(let i=0;i<3;i++){const k=[t[i],t[(i+1)%3]].sort((a,b)=>a-b).join(':');edgeCount.set(k,(edgeCount.get(k)||0)+1)}
  const boundary=new Set(poly.map((_,i)=>[i,(i+1)%poly.length].sort((a,b)=>a-b).join(':')))
  req(tri.length===poly.length-2&&[...edgeCount].every(([k,n])=>n===(boundary.has(k)?1:2))&&[...boundary].every(k=>edgeCount.get(k)===1),'mesh boundary incidence')
  const area=tri.reduce((s,t)=>s+cross(...t.map(i=>poly[i]))/2,0)
  req(Math.abs(area-Math.abs(signedArea(poly)))<1e-7*Math.max(1,area),'mesh area conservation')
  return {tri,area}
}
function qualify(path){
  const {segments,zero}=extract(path);let poly=[segments[0][0]],lo=0,hi=0,exact=0
  for(const p of segments){const [l,h]=flatten(p,.005,poly);lo+=l;hi+=h;exact+=integralArea(p)}
  req(dist(poly[0],poly.at(-1))<1e-8,'flattened contour open');poly.pop()
  poly=poly.filter((p,i)=>i===0||dist(p,poly[i-1])>1e-8)
  req(poly.length>=3&&simple(poly),'native seam self intersects')
  const len=path.length(),area=Math.abs(exact),pa=Math.abs(signedArea(poly))
  req(Number.isFinite(len)&&len>=lo-.1&&len<=hi+.1,'native length outside independent arc bounds')
  req(area>0&&Math.abs(pa-area)<=Math.max(1,.0005*area),'sampled area error')
  const mesh=triangulate(poly)
  // Deterministic canonical geometry receipt retains cubic segments, not rendered annotation paths.
  return {segments:segments.length,cubics:segments.filter(p=>p.length===4).length,zero_segments:zero,length_mm:len,
    lower_mm:lo,upper_mm:hi,exact_area_mm2:area,polygon_area_mm2:pa,mesh_area_mm2:mesh.area,
    vertices:poly.length,triangles:mesh.tri.length,curve_sha256:hash(segments),mesh_sha256:hash([poly,mesh.tri])}
}
function draft(scale,chest,sa){
  const measurements={}
  for(const [k,v] of Object.entries(base))measurements[k]=k==='shoulderSlope'?v:Math.round(v*scale*(k==='chest'?chest:1))
  const pattern=new Aaron({measurements,units:'metric',sa,expand:true}).use(pluginTheme)
  req(pattern.getConfig().measurements.every(k=>Number.isFinite(measurements[k])&&measurements[k]>0),'missing native measurement')
  pattern.draft()
  const parts=pattern.parts[0],names=['aaron.front','aaron.back','aaron.armBinding','aaron.neckBinding'],out={}
  for(const name of names){
    const part=parts[name]??Object.values(parts).find(p=>p.name===name)
    req(part&&part.paths?.seam,'missing named native seam '+name+' observed '+Object.keys(parts))
    const row=qualify(part.paths.seam)
    const allowance=Object.entries(part.paths).filter(([k,p])=>/^sa(?:[A-Z]|$)/.test(k)&&!p.hidden).map(([k,p])=>({name:k,closed:p.ops.at(-1)?.type==='close',length_mm:p.length()}))
    req(allowance.every(a=>Number.isFinite(a.length_mm)&&a.length_mm>=0),'invalid allowance component')
    out[name]={...row,allowance_components:allowance,other_paths:Object.keys(part.paths).length-1-allowance.length}
  }
  return {scale,chest,sa,parts:out}
}
export { req, hash, base, dist, pxy, signedArea, integralArea, flatten, extract, triangulate }
function main(){
let rows=[]
for(const scale of [.9,1,1.1])for(const chest of [.96,1.04])for(const sa of [0,10])rows.push(draft(scale,chest,sa))
const pairs=[]
for(const scale of [.9,1,1.1])for(const chest of [.96,1.04]){
  const a=rows.find(x=>x.scale===scale&&x.chest===chest&&x.sa===0),b=rows.find(x=>x.scale===scale&&x.chest===chest&&x.sa===10)
  const invariant=['aaron.front','aaron.back'].every(n=>a.parts[n].curve_sha256===b.parts[n].curve_sha256)
  req(invariant,'seam allowance unexpectedly changed garment seam geometry')
  pairs.push({scale,chest,body_seams_unchanged:invariant,allowance_paths_before:Object.values(a.parts).reduce((s,p)=>s+p.allowance_components.length,0),allowance_paths_after:Object.values(b.parts).reduce((s,p)=>s+p.allowance_components.length,0)})
}
let negative=0
for(const p of [[[0,0],[1,1],[0,1],[1,0]],[[0,0],[0,0],[0,0]]]){try{triangulate(p)}catch(e){negative++}}
req(negative===2,'invalid polygon negatives not rejected')
const lock=readFileSync(new URL('./package-lock.json',import.meta.url),'utf8')
console.log('RECEIPT_BEGIN')
console.log(JSON.stringify({scope:'native half-pattern seam contours and independent planar triangulation; not cutline reconstruction, sewing or physical fit',cases:rows.length,panel_count:rows.length*4,negative_controls:negative,pairs,rows,lock_sha256:createHash('sha256').update(lock).digest('hex')}))
console.log('RECEIPT_END')

}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main()
