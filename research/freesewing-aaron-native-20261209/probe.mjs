import { createHash } from 'node:crypto'
import { Aaron } from '@freesewing/aaron'
import { pluginTheme } from '@freesewing/plugin-theme'
import { readFileSync } from 'node:fs'

const check=(condition,message)=>{if(!condition)throw Error(message)}
const sha=s=>createHash('sha256').update(s).digest('hex')
const base={biceps:330,chest:1000,hips:980,hpsToWaistBack:470,hpsToBust:255,waistToArmpit:235,neck:390,shoulderSlope:15,shoulderToShoulder:440,waistToHips:175}
function finiteTree(x,seen=new Set()){
  if(typeof x==='number')check(Number.isFinite(x),'nonfinite pattern value')
  if(x && typeof x==='object' && !seen.has(x)){seen.add(x);for(const y of Object.values(x))finiteTree(y,seen)}
}
function settings(scale,chestFactor,sa){
  const measurements={}
  for(const [k,v] of Object.entries(base))measurements[k]=k==='shoulderSlope'?v:Math.round(v*scale*(k==='chest'?chestFactor:1))
  check(Object.values(measurements).every(v=>Number.isFinite(v)&&v>0),'invalid dimensions')
  check(Number.isFinite(sa)&&sa>=0,'invalid seam allowance')
  return {measurements,units:'metric',sa}
}
function draft(s){
  const pattern=new Aaron(structuredClone(s)).use(pluginTheme)
  const required=pattern.getConfig().measurements
  check(Array.isArray(required)&&required.length>0,'missing native measurement contract')
  const missing=required.filter(k=>!Number.isFinite(s.measurements[k])||s.measurements[k]<=0)
  check(missing.length===0,'missing required native measurements: '+missing.join(','))
  pattern.draft()
  const props=pattern.getRenderProps()
  const parts=pattern.parts?.[0]
  check(parts && Object.keys(parts).length>0,'empty native drafted parts')
  check(props.stacks && Object.keys(props.stacks).length>0,'empty native render stacks: '+JSON.stringify(pattern.getLogs()).slice(0,2000))
  finiteTree(props.stacks)
  const svg=pattern.render()
  check(typeof svg==='string' && /<svg\b/.test(svg) && !/\b(?:NaN|Infinity)\b/.test(svg),'invalid SVG')
  const paths=[...svg.matchAll(/<path\b[^>]*?\bd=["']([^"']+)["']/g)].map(m=>m[1])
  check(paths.length>1 && paths.every(x=>x.length>0),'empty native path output')
  const coords=paths.flatMap(p=>[...p.matchAll(/[-+]?(?:\d*\.\d+|\d+\.?)(?:e[-+]?\d+)?/gi)].map(m=>Number(m[0])))
  check(coords.length>6 && coords.every(Number.isFinite),'invalid path numbers')
  return {parts:Object.keys(parts).length,stacks:Object.keys(props.stacks).length,required_measurements:required,paths:paths.length,coordinate_count:coords.length,geometry_sha256:sha(JSON.stringify(paths)),svg_bytes:Buffer.byteLength(svg)}
}
let rows=[]
for(const scale of [.9,1,1.1])for(const chestFactor of [.96,1.04])for(const sa of [0,10]){
  const s=settings(scale,chestFactor,sa)
  const first=draft(s),second=draft(s)
  check(first.geometry_sha256===second.geometry_sha256,'same input path geometry drift')
  rows.push({scale,chestFactor,sa,...first})
}
let changed=0
for(const chestFactor of [.96,1.04])for(const sa of [0,10]){
  const a=rows.filter(x=>x.chestFactor===chestFactor&&x.sa===sa)
  check(new Set(a.map(x=>x.geometry_sha256)).size===3,'uniform measurement variation did not change native paths')
  changed++
}
let malformed=false
try{settings(NaN,1,0)}catch(e){malformed=true}
check(malformed,'nonfinite adapter input not rejected')
let missingRejected=false
try{const bad=settings(1,1,0);delete bad.measurements.hpsToBust;draft(bad)}catch(e){missingRejected=String(e).includes('missing required native measurements')}
check(missingRejected,'required measurement control not rejected')
const lock=readFileSync(new URL('./package-lock.json',import.meta.url),'utf8')
const resolved=Object.entries(JSON.parse(lock).packages).filter(([k])=>k).map(([name,v])=>({name,version:v.version,integrity:v.integrity??null,license:v.license??null}))
check(resolved.every(x=>x.version && x.integrity),'missing registry integrity')
console.log('RECEIPT_BEGIN')
console.log(JSON.stringify({scope:'native donor drafting and path-output sensitivity only, no physical fit',design:'Aaron',package_version:'4.10.2',node:process.version,case_count:rows.length,repeated_drafts:rows.length*2,measurement_strata_changed:changed,malformed_rejected:malformed,missing_measurement_rejected:missingRejected,lock_sha256:sha(lock),resolved,rows}))
console.log('RECEIPT_END')
