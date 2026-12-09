// Research-only resampling of original line/cubic contours, not a cutline generator.
import { req, dist } from './semantic.mjs'
function pointSegment(p,a,b){
  const v=b.map((x,i)=>x-a[i]),den=v.reduce((s,x)=>s+x*x,0)
  const t=den?Math.max(0,Math.min(1,v.reduce((s,x,i)=>s+x*(p[i]-a[i]),0)/den)):0
  return dist(p,a.map((x,i)=>x+t*v[i]))
}
function subcurve(p,a,b,splitAt){
  const q=b===1?p:splitAt(p,b)[0]
  return a===0?q:splitAt(q,a/b)[1]
}
function bounds(p,a,b,splitAt){
  const q=subcurve(p,a,b,splitAt)
  return {length:q.slice(1).reduce((s,x,i)=>s+dist(q[i],x),0),
    deviation:Math.max(...q.map(x=>pointSegment(x,q[0],q.at(-1))))}
}
function node(p,t,splitAt){return {t,point:t===0?p[0]:t===1?p.at(-1):splitAt(p,t)[0].at(-1)}}
function acceptable(p,a,b,cap,splitAt){
  const q=bounds(p,a,b,splitAt)
  return q.length<=cap && q.deviation<=.05
}
export function curvePlan(front,back,pairs,cap,helpers){
  const {splitAt,arc,arcNode}=helpers
  req(cap>0,'bad cap')
  const sampled=[new Map(),new Map()],links=[]
  for(const p of pairs){
    const a=front.segments[p.front],b=back.segments[p.back],A=arc(a),B=arc(b)
    const at=f=>({fraction:f,a:arcNode(a,f,A),b:arcNode(b,f,B)})
    const output=[at(0)]
    function subdivide(l,r,depth){
      req(depth<24,'paired subdivision depth')
      if(acceptable(a,l.a.t,r.a.t,cap,splitAt)&&acceptable(b,l.b.t,r.b.t,cap,splitAt)){output.push(r);return}
      const m=at((l.fraction+r.fraction)/2)
      req(l.a.t<m.a.t&&m.a.t<r.a.t&&l.b.t<m.b.t&&m.b.t<r.b.t,'nonmonotone shared arc subdivision')
      subdivide(l,m,depth+1);subdivide(m,r,depth+1)
    }
    subdivide(output[0],at(1),0)
    const fractions=output.map(q=>q.fraction)
    sampled[0].set(p.front,output.map(q=>({t:q.a.t,point:q.a.point})))
    sampled[1].set(p.back,output.map(q=>({t:q.b.t,point:q.b.point})))
    links.push({role:p.role,copy:p.copy,front_segment:p.front,back_segment:p.back,fractions})
  }
  const panels=[front,back].map((panel,side)=>{
    let vertices=[],chains=[]
    for(let i=0;i<panel.segments.length;i++){
      const p=panel.segments[i];let nodes=sampled[side].get(i)
      if(!nodes){
        nodes=[node(p,0,splitAt)]
        function recurse(a,b,depth){
          req(depth<24,'curve subdivision depth')
          if(acceptable(p,a,b,cap,splitAt)){nodes.push(node(p,b,splitAt));return}
          const m=(a+b)/2;recurse(a,m,depth+1);recurse(m,b,depth+1)
        }
        recurse(0,1,0)
      }
      req(nodes.length>=2&&nodes[0].t===0&&nodes.at(-1).t===1,'source endpoints')
      const start=vertices.length
      vertices.push(...nodes.slice(0,-1).map(q=>q.point))
      chains.push({segment:i,t:nodes.map(q=>q.t),indices:nodes.map((q,j)=>start+j)})
    }
    for(const c of chains)c.indices=c.indices.map(i=>i%vertices.length)
    return {vertices,chains}
  })
  for(const p of links){
    p.front_indices=panels[0].chains[p.front_segment].indices
    p.back_indices=panels[1].chains[p.back_segment].indices
    req(p.front_indices.length===p.back_indices.length&&p.fractions.length===p.front_indices.length,'paired source counts')
  }
  return {cap_mm:cap,deviation_mm:.05,panels,links}
}
