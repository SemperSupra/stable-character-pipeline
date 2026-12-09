// Original synthetic numerical controls only. No external data or dependencies.
// Match only the isolated scalar constraint's end-of-solve residual.
// This is not a calibrated physical material or a coupled solver equivalence.
function matchedPbdStiffness(hz, iterations, w, compliance=.00001) {
  if(!Number.isFinite(hz)||hz<=0||!Number.isInteger(iterations)||iterations<1||!Number.isFinite(w)||w<=0)throw Error("invalid calibration input");
  if(!Number.isFinite(compliance)||compliance<=0)throw Error("invalid compliance");
  const alpha=compliance*hz*hz;
  return 1-Math.pow(alpha/(w+alpha),1/iterations);
}
function clothCase(method, hz, iterations, collision, floor, n=6, clockNormalized=false, matchIsolated=false, acceleration=[0,0,-9.81], profile=null) {
  if(!Array.isArray(acceleration)||acceleration.length!==3||!acceleration.every(Number.isFinite))throw Error("invalid acceleration");
  if(profile!==null && (typeof profile!=="object"||!["structural","shear"].every(k=>Number.isFinite(profile[k])&&profile[k]>0)||!(profile.bend===null||(Number.isFinite(profile.bend)&&profile.bend>0))))throw Error("invalid family compliance");
  const dt=1/hz, spacing=.06, z=.18, N=n*n, inv=[], p=[], v=[], rest=[], edges=[];
  for(let y=0;y<n;y++) for(let x=0;x<n;x++){
    p.push([x*spacing,y*spacing,z]); rest.push([x*spacing,y*spacing,z]); v.push([0,0,0]); inv.push(y===0&&(x===0||x===n-1)?0:1);
    const i=y*n+x;
    if(x>0)edges.push([i,i-1,spacing,"structural"]);
    if(y>0)edges.push([i,i-n,spacing,"structural"]);
    if(x>0&&y>0)edges.push([i,i-n-1,Math.SQRT2*spacing,"shear"]);
    if(x<n-1&&y>0)edges.push([i,i-n+1,Math.SQRT2*spacing,"shear"]);
  }
  // Two-hop distance is a bending-sensitive proxy, not a dihedral constitutive law.
  if(profile!==null&&profile.bend!==null)for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const i=y*n+x;
    if(x>1)edges.push([i,i-2,2*spacing,"bend"]);
    if(y>1)edges.push([i,i-2*n,2*spacing,"bend"]);
  }
  let penetration=0, strain=0, anchor=0;
  const familyStrain={structural:0,shear:0,bend:0};
  const retention=clockNormalized?Math.pow(.99,60/hz):.99;
  for(let step=0;step<Math.round(.6*hz);step++){
    const prev=p.map(q=>q.slice()), lambda=edges.map(()=>0);
    for(let i=0;i<N;i++) if(inv[i]) {for(let k=0;k<3;k++){v[i][k]+=acceleration[k]*dt;p[i][k]+=v[i][k]*dt;}}
    for(let it=0;it<iterations;it++){
      edges.forEach(([i,j,L,family],e)=>{
        const d=p[i].map((x,k)=>x-p[j][k]), len=Math.hypot(...d), w=inv[i]+inv[j];
        if(!w||len<1e-12)return;
        const compliance=profile===null?.00001:profile[family];
        const alpha=method==="xpbd"?compliance/(dt*dt):0;
        const C=len-L, dl=method==="xpbd"?(-C-alpha*lambda[e])/(w+alpha):(-(matchIsolated?matchedPbdStiffness(hz,iterations,w,compliance):.35)*C/w);
        lambda[e]+=dl;
        for(let k=0;k<3;k++){const a=dl*d[k]/len;p[i][k]+=inv[i]*a;p[j][k]-=inv[j]*a;}
      });
      if(collision)for(let i=0;i<N;i++)if(inv[i])p[i][2]=Math.max(p[i][2],floor);
    }
    for(let i=0;i<N;i++){
      if(!p[i].every(Number.isFinite))throw Error("nonfinite");
      penetration=Math.max(penetration,floor-p[i][2]);
      if(!inv[i])anchor=Math.max(anchor,Math.hypot(...p[i].map((a,k)=>a-rest[i][k])));
      for(let k=0;k<3;k++)v[i][k]=retention*(p[i][k]-prev[i][k])/dt;
    }
    for(const [i,j,L,family] of edges){
      const error=Math.abs(Math.hypot(...p[i].map((x,k)=>x-p[j][k]))/L-1);
      strain=Math.max(strain,error);familyStrain[family]=Math.max(familyStrain[family],error);
    }
  }
  return {method,hz,iterations,collision,floor,n,penetration_m:penetration,max_edge_strain:strain,anchor_error_m:anchor,center_z_m:p[Math.floor(n/2)*n+Math.floor(n/2)][2],...(profile===null?{}:{familyStrain,edgeCounts:Object.fromEntries(["structural","shear","bend"].map(k=>[k,edges.filter(e=>e[3]===k).length]))})};
}
function hingeScreen(){
  // Restricted four-point hinge: three fixed points and one movable tip.
  // Exact angular coordinate, not a four-free-vertex cloth constitutive model.
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0), add=(a,b)=>a.map((x,i)=>x+b[i]), sub=(a,b)=>a.map((x,i)=>x-b[i]), mul=(a,s)=>a.map(x=>x*s);
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const norm=a=>Math.hypot(...a), unit=a=>{const n=norm(a);if(!Number.isFinite(n)||n<1e-10)throw Error("degenerate hinge");return mul(a,1/n);};
  const wrap=x=>Math.atan2(Math.sin(x),Math.cos(x));
  const rotate=(v,u,a)=>add(add(mul(v,Math.cos(a)),mul(cross(u,v),Math.sin(a))),mul(u,dot(u,v)*(1-Math.cos(a))));
  function geometry(points){
    if(!Array.isArray(points)||points.length!==4||!points.every(p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)))throw Error("invalid hinge points");
    const [o,b,c,d]=points, u=unit(sub(b,o)), v=sub(c,o), q=sub(d,o), radial=sub(q,mul(u,dot(q,u))), n0=unit(cross(u,v)), n1=unit(cross(u,q));
    return {u, radius:norm(radial), angle:Math.atan2(dot(u,cross(n0,n1)),dot(n0,n1))};
  }
  function solve(points,method,hz,iterations,compliance,rest,invMass){
    if(!["pbd","xpbd"].includes(method)||!Number.isFinite(hz)||hz<=0||!Number.isInteger(iterations)||iterations<1||iterations>64||!Number.isFinite(compliance)||compliance<=0||!Number.isFinite(rest)||!Number.isFinite(invMass)||invMass<=0)throw Error("invalid hinge configuration");
    const p=points.map(v=>Array.isArray(v)?v.slice():v), g=geometry(p), w=invMass/(g.radius*g.radius), alpha=compliance*hz*hz;
    if(!Number.isFinite(w)||!Number.isFinite(alpha)||w<=0||alpha<=0)throw Error("invalid angular weight");
    const initial=wrap(g.angle-rest);
    if(Math.abs(Math.abs(initial)-Math.PI)<1e-9)throw Error("ambiguous antipodal hinge");
    const k=1-Math.pow(alpha/(w+alpha),1/iterations); let lambda=0;
    for(let i=0;i<iterations;i++){
      const state=geometry(p), C=wrap(state.angle-rest);
      const dl=method==="xpbd"?(-C-alpha*lambda)/(w+alpha):-k*C/w;
      lambda+=dl;
      p[3]=add(p[0],rotate(sub(p[3],p[0]),state.u,w*dl));
    }
    const final=geometry(p);
    return {initial,final:wrap(final.angle-rest),angle:final.angle,points:p,w,alpha};
  }
  // Frozen right-handed bases; held-out oblique translated frame, unequal
  // radius and nonzero axial offset. Oracle uses input angle and analytic
  // point coordinates, rather than the measured normals or rotation helper.
  const frames=[
    {id:"reference",o:[0,0,0],u:[1,0,0],v:[0,1,0],z:[0,0,1],rest:0,offset:0},
    {id:"heldout_oblique_wrap",o:[1,-2,.7],u:[2/3,-1/3,2/3],v:[1/Math.sqrt(5),2/Math.sqrt(5),0],z:[-4/(3*Math.sqrt(5)),2/(3*Math.sqrt(5)),5/(3*Math.sqrt(5))],rest:2.9,offset:.13}
  ];
  const cases=[];
  for(const f of frames)for(const method of ["pbd","xpbd"])for(const hz of [30,120])for(const iterations of [2,8])for(const radius of [.04,.11])for(const error of [-.65,.85]){
    const invMass=1, compliance=.00004, point=a=>f.o.map((x,i)=>x+f.offset*f.u[i]+radius*(Math.cos(a)*f.v[i]+Math.sin(a)*f.z[i]));
    const points=[f.o,add(f.o,mul(f.u,.2)),add(f.o,mul(f.v,.08)),point(f.rest+error)], before=JSON.stringify(points);
    const out=solve(points,method,hz,iterations,compliance,f.rest,invMass);
    const ratio=1/(1+invMass/(radius*radius*compliance*hz*hz)), expected=error*ratio, target=point(f.rest+expected);
    const angleError=Math.abs(out.final-expected), pointError=norm(sub(out.points[3],target)), radiusError=Math.abs(geometry(out.points).radius-radius);
    if(angleError>1e-11||pointError>1e-11||radiusError>1e-11||Math.abs(out.initial-error)>1e-11||JSON.stringify(points)!==before||JSON.stringify(out.points.slice(0,3))!==JSON.stringify(points.slice(0,3)))throw Error("hinge analytic oracle");
    cases.push({frame:f.id,method,hz,iterations,radius,initial_error_rad:error,rest_rad:f.rest,compliance,expected_error_rad:expected,observed_error_rad:out.final,angle_error_rad:angleError,point_error_m:pointError,radius_error_m:radiusError,points_before:points,points_after:out.points});
  }
  const p=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]];
  const controls=[
    {id:"zero_edge",p:[p[0],p[0],p[2],p[3]],rest:0,reason:"degenerate hinge"},
    {id:"collinear_reference",p:[p[0],p[1],p[1],p[3]],rest:0,reason:"degenerate hinge"},
    {id:"collinear_moving_tip",p:[p[0],p[1],p[2],p[1]],rest:0,reason:"degenerate hinge"},
    {id:"nonfinite",p:[p[0],p[1],p[2],[NaN,0,1]],rest:0,reason:"invalid hinge points"},
    {id:"antipodal",p:[p[0],p[1],p[2],[0,-1,0]],rest:0,reason:"ambiguous antipodal hinge"},
    {id:"bad_compliance",p,rest:0,compliance:0,reason:"invalid hinge configuration"}
  ];
  const rejected=controls.map(c=>{try{solve(c.p,"xpbd",60,2,c.compliance??.00004,c.rest,1);}catch(e){if(e.message===c.reason)return c.id;throw e;}throw Error("hinge hostile control accepted: "+c.id);});
  const rest=solve(p,"xpbd",60,8,.00004,Math.PI/2,1);
  if(norm(sub(rest.points[3],p[3]))>1e-12||Math.abs(rest.final)>1e-12||cases.length!==64)throw Error("hinge rest/coverage control");
  return {claim:"signed geometric dihedral on a fixed-edge single-tip angular DOF; no coupled four-free-vertex bending, material calibration or native fit",cases,invalid_rejected:rejected,rest_error_rad:rest.final};
}
function jacobianScreen(){
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0), add=(a,b)=>a.map((x,i)=>x+b[i]), sub=(a,b)=>a.map((x,i)=>x-b[i]), mul=(a,s)=>a.map(x=>x*s), norm=a=>Math.hypot(...a);
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const wrap=x=>Math.atan2(Math.sin(x),Math.cos(x));
  function gradient(p){
    if(!Array.isArray(p)||p.length!==4||!p.every(v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)))throw Error("invalid four-point geometry");
    const [o,b,c,d]=p,e=sub(b,o),L=norm(e);
    if(L<1e-10||!Number.isFinite(L))throw Error("degenerate four-point geometry");
    const u=mul(e,1/L), q=sub(c,o), r=sub(d,o), nq=cross(u,q), nr=cross(u,r), Q=dot(nq,nq),R=dot(nr,nr);
    if(Math.min(Q,R)<1e-20||![Q,R].every(Number.isFinite))throw Error("degenerate four-point geometry");
    const gc=mul(nq,-1/Q),gd=mul(nr,1/R);
    const gb=add(mul(gc,-dot(q,u)/L),mul(gd,-dot(r,u)/L));
    const ga=mul(add(add(gb,gc),gd),-1);
    const g=[ga,gb,gc,gd];
    if(!g.flat().every(Number.isFinite))throw Error("nonfinite Jacobian");
    return g;
  }
  // Independent angle oracle: project tip directions onto the plane
  // perpendicular to the edge, then use an oriented radial basis.
  function angle(p){
    const [a,b,c,d]=p,e=sub(b,a),u=mul(e,1/norm(e));
    const radial=v=>sub(sub(v,a),mul(u,dot(sub(v,a),u)));
    const q=radial(c),r=radial(d),v=mul(q,1/norm(q)),w=cross(u,v);
    return Math.atan2(dot(r,w),dot(r,v));
  }
  const maxdiff=(a,b)=>Math.max(...a.flatMap((v,i)=>v.map((x,k)=>Math.abs(x-b[i][k]))));
  const sum=v=>v.reduce(add,[0,0,0]);
  const rotate=v=>[(2*v[0]-v[1]+2*v[2])/3,(2*v[0]+2*v[1]-v[2])/3,(-v[0]+2*v[1]+2*v[2])/3];
  const cases=[];
  for(const s of [.05,.2,1])for(const offset of [-.35,.4])for(const theta of [-2.9,-.6,.8,2.9])for(const oblique of [false,true]){
    const raw=[[0,0,0],[1,0,0],[.27,.7,0],[offset,.43*Math.cos(theta),.43*Math.sin(theta)]];
    const p=raw.map(v=>oblique?add(rotate(mul(v,s)),[.7,-.4,1.1]):mul(v,s));
    const g=gradient(p),h=s*1e-5,fd=p.map((v,i)=>v.map((_,k)=>{
      const lo=p.map(v=>v.slice()),hi=p.map(v=>v.slice());lo[i][k]-=h;hi[i][k]+=h;
      return wrap(angle(hi)-angle(lo))/(2*h);
    }));
    const expected=gradient(raw).map(v=>mul(oblique?rotate(v):v,1/s));
    const residual=maxdiff(g,fd), covariance=maxdiff(g,expected), force=norm(sum(g)), torque=norm(sum(g.map((v,i)=>cross(sub(p[i],p[0]),v))));
    if(residual*s>2e-8||covariance*s>1e-11||force*s>1e-11||torque>1e-11||Math.abs(wrap(angle(p)-theta))>1e-11)throw Error("four-point Jacobian oracle");
    // All four vertices participate; one small gradient step reduces angular residual.
    const C=.03,weight=g.reduce((a,v)=>a+dot(v,v),0),q=p.map((v,i)=>sub(v,mul(g[i],C/weight)));
    const post=wrap(angle(q)-(theta-C));
    if(Math.abs(post)>=C*.1||maxdiff(g,g.map(v=>mul(v,-1)))*s<.1)throw Error("directional Jacobian control");
    cases.push({scale:s,offset,theta,oblique,points:p,gradient:g,finite_difference:fd,fd_step:h,residual,covariance,force,torque,post_error_rad:post});
  }
  const p=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]];
  const hostile=[[p[0],p[0],p[2],p[3]],[p[0],p[1],p[1],p[3]],[p[0],p[1],p[2],p[1]],[p[0],p[1],p[2],[NaN,0,1]]];
  let rejected=0;for(const x of hostile){try{gradient(x);}catch(e){if(!/^(invalid|degenerate) four-point geometry$/.test(e.message))throw e;rejected++;}}
  if(rejected!==4||cases.length!==48)throw Error("Jacobian coverage");
  // A deliberately wrong sign must fail the finite difference oracle.
  const g=gradient(p),wrong=g.map(v=>mul(v,-1));
  const h=1e-5,fd=p.map((v,i)=>v.map((_,k)=>{
    const lo=p.map(v=>v.slice()),hi=p.map(v=>v.slice());lo[i][k]-=h;hi[i][k]+=h;
    return wrap(angle(hi)-angle(lo))/(2*h);
  }));
  if(maxdiff(g,fd)>2e-8||maxdiff(wrong,fd)<=2e-8)throw Error("sign mutation not detected by FD oracle");
  // Two hinges share a triangle. This is a static constraint-projection
  // experiment, not time-integrated cloth or material calibration.
  const stripRest=[[0,0,0],[.1,0,0],[.02,.08,0],[.04,-.09,0],[.15,-.09,0]];
  const hinges=[[0,1,2,3],[1,3,0,4]];
  const local=(p,ids)=>ids.map(i=>p[i]);
  const restAngles=hinges.map(ids=>angle(local(stripRest,ids)));
  const residuals=p=>hinges.map((ids,i)=>wrap(angle(local(p,ids))-restAngles[i]));
  function fdGradient(p){
    const h=1e-7;
    return p.map((v,i)=>v.map((_,k)=>{
      const lo=p.map(v=>v.slice()),hi=p.map(v=>v.slice());
      lo[i][k]-=h;hi[i][k]+=h;
      return wrap(angle(hi)-angle(lo))/(2*h);
    }));
  }
  function projectStrip(input,mass,method,hz,iterations,order,derivative){
    if(!Array.isArray(mass)||mass.length!==5||!mass.every(x=>Number.isFinite(x)&&x>=0)||!mass.some(x=>x>0))throw Error("invalid strip inverse masses");
    if(!["pbd","xpbd"].includes(method)||![30,120].includes(hz)||![2,8].includes(iterations)||!["forward","reverse"].includes(order))throw Error("invalid strip configuration");
    const p=input.map(v=>v.slice()),alpha=.00004*hz*hz,lambda=[0,0],steps=[];
    const effective=(ids,g)=>g.reduce((a,v,i)=>a+mass[ids[i]]*dot(v,v),0);
    const k=hinges.map(ids=>{const w=effective(ids,derivative(local(p,ids)));return w>0?1-Math.pow(alpha/(w+alpha),1/iterations):0;});
    for(let it=0;it<iterations;it++)for(const j of order==="forward"?[0,1]:[1,0]){
      const ids=hinges[j],points=local(p,ids),g=derivative(points),w=effective(ids,g);
      if(!Number.isFinite(w)||w<=0)throw Error("immovable or invalid hinge");
      const C=wrap(angle(points)-restAngles[j]);
      if(!Number.isFinite(C)||Math.abs(C)>=Math.PI-1e-6)throw Error("ambiguous strip residual");
      const dl=method==="xpbd"?(-C-alpha*lambda[j])/(w+alpha):-k[j]*C/w;
      lambda[j]+=dl;
      ids.forEach((id,i)=>{p[id]=add(p[id],mul(g[i],mass[id]*dl));});
      if(!p.flat().every(Number.isFinite))throw Error("nonfinite strip projection");
      steps.push({iteration:it,hinge:j,residual_before_rad:C,delta_lambda:dl});
    }
    return {points:p,lambda,steps};
  }
  const stripCases=[];
  for(const method of ["pbd","xpbd"])for(const hz of [30,120])for(const iterations of [2,8])for(const mass of [[1,1,1,1,1],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"]){
    const input=stripRest.map((v,i)=>add(v,[0,0,[0,0,.013,-.009,.019][i]]));
    const a=projectStrip(input,mass,method,hz,iterations,order,gradient),b=projectStrip(input,mass,method,hz,iterations,order,fdGradient);
    const replay=maxdiff(a.points,b.points),before=residuals(input),after=residuals(a.points);
    const anchors=mass.every((w,i)=>w!==0||JSON.stringify(input[i])===JSON.stringify(a.points[i]));
    const drift=mass.every(w=>w>0)?norm(sum(a.points.map((v,i)=>mul(sub(v,input[i]),1/mass[i])))):null;
    if(replay>1e-8||!anchors||(drift!==null&&drift>1e-10)||!after.every(Number.isFinite)||a.steps.length!==2*iterations)throw Error("coupled strip oracle");
    stripCases.push({method,hz,iterations,inverse_masses:mass,order,points_before:input,points_after:a.points,residual_before_rad:before,residual_after_rad:after,fd_replay_max_m:replay,free_mass_centroid_numerator_m:drift,steps:a.steps});
  }
  let stripRejected=0;
  for(const mass of [[0,0,0,0,0],[-1,1,1,1,1],[NaN,1,1,1,1],[1,1]]){
    try{projectStrip(stripRest,mass,"xpbd",30,2,"forward",gradient);}
    catch(e){if(e.message!=="invalid strip inverse masses")throw e;stripRejected++;}
  }
  const stripRestReplay=["pbd","xpbd"].map(m=>maxdiff(stripRest,projectStrip(stripRest,[0,1,2,.5,1.5],m,30,8,"forward",gradient).points));
  if(stripCases.length!==32||stripRejected!==4||stripRestReplay.some(x=>x>1e-12))throw Error("strip coverage/rest oracle");
  const strip={claim:"two shared-triangle signed angular constraints; static mass-weighted projection, not time-integrated cloth or material equivalence",hinges,rest_points:stripRest,rest_angles_rad:restAngles,cases:stripCases,invalid_mass_controls:stripRejected,rest_replay_max_m:stripRestReplay};
  // Frozen held-out geometry: nonplanar rest, asymmetric lengths,
  // unequal inertial weights and perturbation in all three axes.
  // Structural edge projections are crossed with angular projection.
  const heldRest=[[0,0,0],[.13,.012,.008],[.027,.073,.018],[.062,-.105,-.014],[.174,-.087,.026]];
  const heldInput=heldRest.map((p,i)=>add(p,[[0,0,0],[.003,-.002,.005],[-.006,.004,.014],[.008,-.007,-.009],[-.004,.011,.021]][i]));
  const structural=[[0,1],[0,2],[1,2],[0,3],[1,3],[1,4],[3,4]];
  function heldSolve(input,mass,method,hz,iterations,order,coupled,numeric,state=null){
    const p=input.map(v=>v.slice()),constraints=[
      ...hinges.map(ids=>({ids,kind:"angle",target:angle(local(heldRest,ids)),compliance:.00004})),
      ...(coupled?structural.map(ids=>({ids,kind:"length",target:norm(sub(heldRest[ids[0]],heldRest[ids[1]])),compliance:.00001})):[])
    ];
    const value=(c,points)=>c.kind==="angle"?angle(points):norm(sub(points[0],points[1]));
    function deriv(c,points){
      if(numeric){
        const h=1e-7;
        return points.map((v,i)=>v.map((_,k)=>{
          const lo=points.map(v=>v.slice()),hi=points.map(v=>v.slice());
          lo[i][k]-=h;hi[i][k]+=h;
          const d=value(c,hi)-value(c,lo);
          return (c.kind==="angle"?wrap(d):d)/(2*h);
        }));
      }
      if(c.kind==="angle")return gradient(points);
      const d=sub(points[0],points[1]),L=norm(d);
      if(L<1e-10)throw Error("degenerate heldout length");
      return [mul(d,1/L),mul(d,-1/L)];
    }
    const get=(c)=>{
      const points=local(p,c.ids),g=deriv(c,points),w=g.reduce((a,v,i)=>a+mass[c.ids[i]]*dot(v,v),0);
      if(!Number.isFinite(w)||w<=0)throw Error("invalid heldout effective mass");
      return {points,g,w};
    };
    const alpha=constraints.map(c=>c.compliance*hz*hz);
    const k=constraints.map((c,j)=>1-Math.pow(alpha[j]/(get(c).w+alpha[j]),1/iterations));
    const lambda=state&&state.initialLambda?state.initialLambda.slice():constraints.map(()=>0);
    if(lambda.length!==constraints.length||!lambda.every(Number.isFinite))throw Error('invalid multiplier state');
    const sequence=constraints.map((_,j)=>j);
    if(order==="reverse")sequence.reverse();
    for(let it=0;it<iterations;it++)for(const j of sequence){
      const c=constraints[j],{points,g,w}=get(c),delta=value(c,points)-c.target;
      const C=c.kind==="angle"?wrap(delta):delta;
      if(!Number.isFinite(C)||(c.kind==="angle"&&Math.abs(C)>=Math.PI-1e-6))throw Error("invalid heldout residual");
      const dl=method==="xpbd"?(-C-alpha[j]*lambda[j])/(w+alpha[j]):-k[j]*C/w;
      lambda[j]+=dl;
      c.ids.forEach((id,i)=>p[id]=add(p[id],mul(g[i],mass[id]*dl)));
    }
    if(!p.flat().every(Number.isFinite))throw Error("nonfinite heldout projection");
    return state?{points:p,lambda}:p;
  }
  const metrics=p=>({
    angle_rad:hinges.map(ids=>wrap(angle(local(p,ids))-angle(local(heldRest,ids)))),
    edge_relative:structural.map(([a,b])=>norm(sub(p[a],p[b]))/norm(sub(heldRest[a],heldRest[b]))-1)
  });
  const heldCases=[];
  for(const method of ["pbd","xpbd"])for(const hz of [30,120])for(const iterations of [2,8])for(const mass of [[1,.7,2,.5,1.3],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"])for(const coupled of [false,true]){
    const a=heldSolve(heldInput,mass,method,hz,iterations,order,coupled,false);
    const b=heldSolve(heldInput,mass,method,hz,iterations,order,coupled,true);
    const replay=maxdiff(a,b),before=metrics(heldInput),after=metrics(a);
    const anchors=mass.every((w,i)=>w!==0||JSON.stringify(heldInput[i])===JSON.stringify(a[i]));
    const drift=mass.every(w=>w>0)?norm(sum(a.map((v,i)=>mul(sub(v,heldInput[i]),1/mass[i])))):null;
    if(replay>1e-8||!anchors||(drift!==null&&drift>1e-10)||!Object.values(after).flat().every(Number.isFinite))throw Error("heldout coupled oracle");
    heldCases.push({method,hz,iterations,inverse_masses:mass,order,coupled,points_after:a,before,after,fd_replay_max_m:replay,free_mass_centroid_numerator_m:drift});
  }
  const heldRestReplay=["pbd","xpbd"].map(m=>maxdiff(heldRest,heldSolve(heldRest,[0,1,2,.5,1.5],m,30,8,"forward",true,false)));
  const paired=heldCases.filter(c=>!c.coupled).map(c=>{
    const d=heldCases.find(x=>x.coupled&&x.method===c.method&&x.hz===c.hz&&x.iterations===c.iterations&&x.order===c.order&&JSON.stringify(x.inverse_masses)===JSON.stringify(c.inverse_masses));
    if(!d)throw Error("missing paired heldout treatment");
    return {method:c.method,hz:c.hz,iterations:c.iterations,order:c.order,inverse_masses:c.inverse_masses,angular_delta_rad:Math.hypot(...d.after.angle_rad)-Math.hypot(...c.after.angle_rad),edge_delta:Math.hypot(...d.after.edge_relative)-Math.hypot(...c.after.edge_relative),point_delta_m:maxdiff(c.points_after,d.points_after)};
  });
  if(heldCases.length!==64||paired.length!==32||heldRestReplay.some(x=>x>1e-12)||!paired.some(x=>x.point_delta_m>1e-5))throw Error("heldout rest/ablation coverage");
  let degenerateRejected=false;
  try{const invalid=heldRest.map(v=>v.slice());invalid[1]=invalid[0].slice();heldSolve(invalid,[0,1,2,.5,1.5],"xpbd",30,2,"forward",true,false);}
  catch(e){if(!/degenerate/.test(e.message))throw e;degenerateRejected=true;}
  if(!degenerateRejected)throw Error("degenerate heldout mutant accepted");
  const heldout={claim:"static angular/structural coupling on frozen nonplanar synthetic geometry; no time integration or material calibration",rest_points:heldRest,points_before:heldInput,hinges,structural_edges:structural,cases:heldCases,paired,rest_replay_max_m:heldRestReplay,degenerate_rejected:degenerateRejected};
  // Fixed-step dynamic experiment on the already frozen nonplanar strip.
  // Position projections followed by measured velocity reconstruction.
  // Reset XPBD multipliers each step; carry is an explicit hostile variant,
  // not a claim that all warm-start formulations are invalid.
  const load=[1.2,-.4,-3.0],duration=.2,zero=[0,0,0];
  const retention=hz=>Math.pow(.99,60/hz);
  function dynamic(input,mass,method,hz,iterations,order,coupled,numeric,acceleration=load,carry=false){
    if(!Array.isArray(acceleration)||acceleration.length!==3||!acceleration.every(Number.isFinite))throw Error("invalid dynamic load");
    const steps=Math.round(duration*hz),dt=1/hz,r=retention(hz);
    let p=input.map(v=>v.slice()),v=p.map(()=>[0,0,0]),lambda=null,peakSpeed=0,peakKinetic=0,peakAngular=0,peakEdge=0,peakAnchor=0;
    for(let n=0;n<steps;n++){
      const before=p.map(x=>x.slice());
      const predicted=p.map((x,i)=>mass[i]===0?x.slice():add(x,mul(add(v[i],mul(acceleration,dt)),dt)));
      const solved=heldSolve(predicted,mass,method,hz,iterations,order,coupled,numeric,{initialLambda:carry?lambda:null});
      lambda=solved.lambda;
      p=solved.points;
      v=p.map((x,i)=>mass[i]===0?[0,0,0]:mul(sub(x,before[i]),r/dt));
      const m=metrics(p);
      const kinetic=.5*v.reduce((a,x,i)=>a+(mass[i]>0?dot(x,x)/mass[i]:0),0);
      peakSpeed=Math.max(peakSpeed,...v.map(norm));peakKinetic=Math.max(peakKinetic,kinetic);
      peakAngular=Math.max(peakAngular,Math.hypot(...m.angle_rad));peakEdge=Math.max(peakEdge,Math.hypot(...m.edge_relative));
      peakAnchor=Math.max(peakAnchor,...p.map((x,i)=>mass[i]===0?norm(sub(x,input[i])):0));
      if(![...p.flat(),...v.flat(),kinetic,peakAngular,peakEdge].every(Number.isFinite))throw Error("nonfinite dynamic trajectory");
    }
    return {points:p,velocities:v,steps,peakSpeed,peakKinetic,peakAngular,peakEdge,peakAnchor,final:metrics(p)};
  }
  const dynamicCases=[];
  for(const method of ["pbd","xpbd"])for(const hz of [30,120])for(const iterations of [2,8])for(const mass of [[1,.7,2,.5,1.3],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"])for(const coupled of [false,true]){
    const a=dynamic(heldInput,mass,method,hz,iterations,order,coupled,false);
    const b=dynamic(heldInput,mass,method,hz,iterations,order,coupled,true);
    const pr=maxdiff(a.points,b.points),vr=maxdiff(a.velocities,b.velocities);
    let centroid=null;
    if(mass.every(w=>w>0)){
      const M=mass.reduce((sum,w)=>sum+1/w,0),r=retention(hz),n=a.steps;
      const shift=mul(load,(n-r*(1-Math.pow(r,n))/(1-r))/(hz*hz*(1-r)));
      const drift=mul(sum(a.points.map((x,i)=>mul(sub(x,heldInput[i]),1/mass[i]))),1/M);
      centroid=norm(sub(drift,shift));
    }
    if(pr>1e-7||vr>1e-5||a.peakAnchor>1e-12||(centroid!==null&&centroid>1e-10))throw Error("dynamic strip oracle");
    dynamicCases.push({method,hz,iterations,inverse_masses:mass,order,coupled,...a,fd_position_error_m:pr,fd_velocity_error_m_s:vr,free_centroid_error_m:centroid});
  }
  const restDynamic=["pbd","xpbd"].map(m=>dynamic(heldRest,[0,1,2,.5,1.5],m,30,8,"forward",true,false,zero));
  if(restDynamic.some(x=>maxdiff(x.points,heldRest)>1e-12||x.peakSpeed>1e-10))throw Error("dynamic rest");
  const reset=dynamic(heldInput,[0,1,2,.5,1.5],"xpbd",30,2,"forward",true,false);
  const carried=dynamic(heldInput,[0,1,2,.5,1.5],"xpbd",30,2,"forward",true,false,load,true);
  const carryDelta=maxdiff(reset.points,carried.points);
  if(carryDelta<1e-6||dynamicCases.length!==64)throw Error("dynamic reset/coverage control");
  const dynamicPairs=dynamicCases.filter(c=>!c.coupled).map(c=>{
    const d=dynamicCases.find(x=>x.coupled&&x.method===c.method&&x.hz===c.hz&&x.iterations===c.iterations&&x.order===c.order&&JSON.stringify(x.inverse_masses)===JSON.stringify(c.inverse_masses));
    if(!d)throw Error("missing dynamic paired case");
    return {method:c.method,hz:c.hz,iterations:c.iterations,order:c.order,inverse_masses:c.inverse_masses,peak_angular_delta_rad:d.peakAngular-c.peakAngular,peak_edge_delta:d.peakEdge-c.peakEdge,peak_speed_delta_m_s:d.peakSpeed-c.peakSpeed,peak_kinetic_delta:d.peakKinetic-c.peakKinetic};
  });
  const dynamics={claim:"synthetic fixed-step position projection; no physical material, calibrated energy conservation, self-contact or native fit",duration_s:duration,acceleration_m_s2:load,rest_points:heldRest,points_before:heldInput,hinges,structural_edges:structural,cases:dynamicCases,paired:dynamicPairs,rest_max_speed_m_s:restDynamic.map(x=>x.peakSpeed),multiplier_carry_mutant_final_delta_m:carryDelta};
  // Match constraint-projection count, not wall time: 48 sweeps over .2 s.
  // Three clock/iteration allocations; frozen reference and held-out load.
  const schedules=[[30,8],[60,4],[120,2]];
  const equalLoads=[{id:"reference",a:load},{id:"heldout_oblique",a:[-2.1,1.7,-1.3]}];
  const equalCases=[];
  for(const method of ["pbd","xpbd"])for(const mass of [[1,.7,2,.5,1.3],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"])for(const L of equalLoads)for(const [hz,iterations] of schedules){
    const a=dynamic(heldInput,mass,method,hz,iterations,order,true,false,L.a);
    const b=dynamic(heldInput,mass,method,hz,iterations,order,true,true,L.a);
    const pr=maxdiff(a.points,b.points),vr=maxdiff(a.velocities,b.velocities);
    const sweeps=a.steps*iterations,projections=sweeps*(hinges.length+structural.length);
    let centroid=null;
    if(mass.every(w=>w>0)){
      // Independent discrete centroid recurrence; separate integration error
      // from projection, which cannot change the free mass centroid.
      let displacement=[0,0,0],velocity=[0,0,0];
      for(let n=0;n<a.steps;n++){
        const predicted=add(velocity,mul(L.a,1/hz));
        displacement=add(displacement,mul(predicted,1/hz));
        velocity=mul(predicted,retention(hz));
      }
      const M=mass.reduce((sum,w)=>sum+1/w,0);
      const measured=mul(sum(a.points.map((x,i)=>mul(sub(x,heldInput[i]),1/mass[i]))),1/M);
      centroid=norm(sub(measured,displacement));
    }
    if(sweeps!==48||projections!==432||pr>1e-7||vr>1e-5||a.peakAnchor>1e-12||(centroid!==null&&centroid>1e-10))throw Error("equal projection budget oracle");
    if(L.id==="reference"&&hz!==60){
      const old=dynamicCases.find(x=>x.method===method&&x.hz===hz&&x.iterations===iterations&&x.order===order&&x.coupled&&JSON.stringify(x.inverse_masses)===JSON.stringify(mass));
      if(!old||maxdiff(a.points,old.points)!==0||maxdiff(a.velocities,old.velocities)!==0||a.peakEdge!==old.peakEdge||a.peakAngular!==old.peakAngular)throw Error("equal work historical replay");
    }
    equalCases.push({method,inverse_masses:mass,order,load:L.id,hz,iterations,sweeps,projections,...a,fd_position_error_m:pr,fd_velocity_error_m_s:vr,free_centroid_error_m:centroid});
  }
  const allocationContrasts=[];
  for(const a of equalCases.filter(x=>x.hz===30))for(const hz of [60,120]){
    const b=equalCases.find(x=>x.hz===hz&&x.method===a.method&&x.order===a.order&&x.load===a.load&&JSON.stringify(x.inverse_masses)===JSON.stringify(a.inverse_masses));
    if(!b)throw Error("missing equal-work pair");
    allocationContrasts.push({method:a.method,inverse_masses:a.inverse_masses,order:a.order,load:a.load,hz,peak_edge_delta:b.peakEdge-a.peakEdge,peak_angular_delta_rad:b.peakAngular-a.peakAngular,peak_speed_delta_m_s:b.peakSpeed-a.peakSpeed,peak_kinetic_delta:b.peakKinetic-a.peakKinetic,final_position_delta_m:maxdiff(a.points,b.points)});
  }
  const badBudget=dynamic(heldInput,[0,1,2,.5,1.5],"xpbd",60,2,"forward",true,false);
  if(badBudget.steps*2===48||equalCases.length!==48||allocationContrasts.length!==32)throw Error("equal work coverage/control");
  const equalWork={claim:"equal constraint projection count only, not equal runtime or physical material calibration; frozen reference and held-out constant load",duration_s:duration,schedules,loads:equalLoads,sweeps:48,projections:432,cases:equalCases,contrasts:allocationContrasts,unequal_budget_control_sweeps:badBudget.steps*2};
  // Exact damped free flight followed by an end-of-step constraint impulse.
  // This is a split-integrator experiment, not an exact constrained solution.
  const gammaClock=-60*Math.log(.99);
  function flightCoefficients(t){
    if(!Number.isFinite(t)||t<=0)throw Error("invalid flight duration");
    const r=Math.exp(-gammaClock*t),tau=-Math.expm1(-gammaClock*t)/gammaClock;
    return {r,tau,phi:(t-tau)/gammaClock};
  }
  function clockTrajectory(input,mass,method,hz,iterations,order,acceleration,mode,numeric=false){
    if(!Number.isInteger(hz)||hz<30||hz%30!==0||!["legacy","exact_flight"].includes(mode))throw Error("invalid common clock or mode");
    const dt=1/hz,steps=Math.round(duration*hz),c=flightCoefficients(dt),r=retention(hz);
    let p=input.map(x=>x.slice()),v=p.map(()=>[0,0,0]),samples=[];
    for(let n=0;n<steps;n++){
      const before=p.map(x=>x.slice());
      const predicted=p.map((x,i)=>mass[i]===0?x.slice():mode==="legacy"?
        add(x,mul(add(v[i],mul(acceleration,dt)),dt)):
        add(x,add(mul(v[i],c.tau),mul(acceleration,c.phi))));
      const vf=v.map((x,i)=>mass[i]===0?[0,0,0]:add(mul(x,c.r),mul(acceleration,c.tau)));
      p=heldSolve(predicted,mass,method,hz,iterations,order,true,numeric,{initialLambda:null}).points;
      v=p.map((x,i)=>mass[i]===0?[0,0,0]:mode==="legacy"?
        mul(sub(x,before[i]),r/dt):add(vf[i],mul(sub(x,predicted[i]),1/dt)));
      if(![...p.flat(),...v.flat()].every(Number.isFinite))throw Error("nonfinite common-clock trajectory");
      if(mass.some((w,i)=>w===0&&(norm(sub(p[i],input[i]))!==0||norm(v[i])!==0)))throw Error("pinned clock drift");
      if((n+1)%(hz/30)===0)samples.push({t:(n+1)/hz,points:p.map(x=>x.slice()),velocities:v.map(x=>x.slice())});
    }
    if(samples.length!==6)throw Error("wrong common-clock count");
    return {samples,points:p,velocities:v,projections:steps*iterations*(hinges.length+structural.length)};
  }
  function massCenter(p,mass){
    const M=mass.reduce((a,w)=>a+1/w,0);
    return mul(sum(p.map((x,i)=>mul(x,1/mass[i]))),1/M);
  }
  function shape(p,mass){
    if(mass.some(w=>w===0))return p;
    const c=massCenter(p,mass);return p.map(x=>sub(x,c));
  }
  function traceError(a,b,mass){
    if(a.samples.length!==b.samples.length)throw Error("common-clock count mismatch");
    const errors=a.samples.map((s,i)=>{
      const t=b.samples[i];if(Math.abs(s.t-t.t)>1e-14)throw Error("clock sample mismatch");
      const A=shape(s.points,mass),B=shape(t.points,mass);
      return Math.sqrt(A.reduce((n,x,j)=>n+dot(sub(x,B[j]),sub(x,B[j])),0)/A.length);
    });
    return {max_rms_m:Math.max(...errors),mean_rms_m:errors.reduce((a,b)=>a+b,0)/errors.length,final_rms_m:errors.at(-1)};
  }
  function centerOracle(a,mass,acceleration){
    if(mass.some(w=>w===0))return null;
    const initial=massCenter(heldInput,mass);
    const errors=a.samples.map(s=>{
      const t=s.t;
      // Closed-form reference in a different algebraic form from flightCoefficients.
      const disp=t/gammaClock+Math.expm1(-gammaClock*t)/(gammaClock*gammaClock);
      const vel=(1-Math.exp(-gammaClock*t))/gammaClock;
      return [norm(sub(sub(massCenter(s.points,mass),initial),mul(acceleration,disp))),
              norm(sub(massCenter(s.velocities,mass),mul(acceleration,vel)))];
    });
    return {position_max_m:Math.max(...errors.map(e=>e[0])),velocity_max_m_s:Math.max(...errors.map(e=>e[1]))};
  }
  const clockRows=[];
  let legacyReplays=0,fdPosition=0,fdVelocity=0,exactCenterMax=0,exactCenterVelMax=0;
  for(const method of ["pbd","xpbd"])for(const mass of [[1,.7,2,.5,1.3],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"])for(const L of equalLoads){
    // Frozen refinement references: same split model, 480/960 Hz, 8 sweeps.
    // Their disagreement is reported, not silently equated with ground truth.
    const ref480=clockTrajectory(heldInput,mass,method,480,8,order,L.a,"exact_flight");
    const ref960=clockTrajectory(heldInput,mass,method,960,8,order,L.a,"exact_flight");
    const refinement=traceError(ref480,ref960,mass);
    for(const [hz,iterations] of schedules){
      const a=clockTrajectory(heldInput,mass,method,hz,iterations,order,L.a,"legacy");
      const b=clockTrajectory(heldInput,mass,method,hz,iterations,order,L.a,"exact_flight");
      const old=equalCases.find(x=>x.method===method&&x.hz===hz&&x.iterations===iterations&&x.order===order&&x.load===L.id&&JSON.stringify(x.inverse_masses)===JSON.stringify(mass));
      if(!old||maxdiff(a.points,old.points)!==0||maxdiff(a.velocities,old.velocities)!==0||a.projections!==old.projections||b.projections!==old.projections)throw Error("legacy clock replay failed");
      legacyReplays++;
      const ca=centerOracle(a,mass,L.a),cb=centerOracle(b,mass,L.a);
      if(cb){
        exactCenterMax=Math.max(exactCenterMax,cb.position_max_m);
        exactCenterVelMax=Math.max(exactCenterVelMax,cb.velocity_max_m_s);
        if(cb.position_max_m>1e-10||cb.velocity_max_m_s>1e-9)throw Error("exact free centroid oracle");
      }
      if(hz===60){
        const fd=clockTrajectory(heldInput,mass,method,hz,iterations,order,L.a,"exact_flight",true);
        for(let i=0;i<fd.samples.length;i++){
          fdPosition=Math.max(fdPosition,maxdiff(fd.samples[i].points,b.samples[i].points));
          fdVelocity=Math.max(fdVelocity,maxdiff(fd.samples[i].velocities,b.samples[i].velocities));
        }
      }
      const ea=traceError(a,ref960,mass),eb=traceError(b,ref960,mass);
      clockRows.push({method,inverse_masses:mass,order,load:L.id,hz,iterations,projections:a.projections,
        reference_projections:[ref480.projections,ref960.projections],refinement,
        legacy:ea,exact_flight:eb,legacy_centroid:ca,exact_centroid:cb,
        improvement_m:ea.max_rms_m-eb.max_rms_m,
        improvement_exceeds_refinement:ea.max_rms_m-eb.max_rms_m>refinement.max_rms_m});
    }
  }
  const zeroClock=clockTrajectory(heldRest,[0,1,2,.5,1.5],"xpbd",60,4,"forward",zero,"exact_flight");
  let badClock=0;
  for(const [hz,mode] of [[45,"exact_flight"],[60,"unknown"]])try{
    clockTrajectory(heldInput,[0,1,2,.5,1.5],"xpbd",hz,4,"forward",load,mode);
  }catch(e){if(!/invalid common clock or mode/.test(e.message))throw e;badClock++;}
  if(clockRows.length!==48||legacyReplays!==48||badClock!==2||maxdiff(zeroClock.points,heldRest)>1e-12||zeroClock.velocities.some(x=>norm(x)>1e-10)||fdPosition>1e-7||fdVelocity>1e-5)throw Error("common clock controls");
  const commonClock={claim:"same-clock split integrator convergence proxy; no calibrated material/contact or ground truth",
    sample_hz:30,fine_references:[[480,8],[960,8]],legacy_replays:legacyReplays,invalid_controls:badClock,
    fd_position_max_m:fdPosition,fd_velocity_max_m_s:fdVelocity,exact_centroid_max_m:exactCenterMax,
    exact_centroid_velocity_max_m_s:exactCenterVelMax,
    improved_shape_cases:clockRows.filter(x=>x.improvement_m>0).length,
    improved_beyond_refinement_cases:clockRows.filter(x=>x.improvement_exceeds_refinement).length,rows:clockRows};
  // Diagnose the unresolved fine-reference disagreement independently of the
  // coarse integrator comparison. Fixed XPBD compliance, two sweep budgets,
  // three clocks; no reference designated as physical truth.
  const refineRows=[];
  for(const mass of [[1,.7,2,.5,1.3],[0,1,2,.5,1.5]])for(const order of ["forward","reverse"])for(const L of equalLoads){
    const traces=new Map();
    for(const hz of [480,960,1920])for(const sweeps of [8,32]){
      const x=clockTrajectory(heldInput,mass,"xpbd",hz,sweeps,order,L.a,"exact_flight");
      const centroid=centerOracle(x,mass,L.a);
      if(centroid&&(centroid.position_max_m>1e-10||centroid.velocity_max_m_s>1e-9))throw Error("refinement centroid");
      traces.set(hz+"/"+sweeps,x);
    }
    const contrasts=[];
    for(const hz of [480,960,1920]){
      const a=traces.get(hz+"/8"),b=traces.get(hz+"/32");
      if(b.projections!==4*a.projections)throw Error("refinement work count");
      contrasts.push({factor:"sweeps",hz,from:8,to:32,...traceError(a,b,mass)});
    }
    for(const sweeps of [8,32])for(const hz of [480,960]){
      const a=traces.get(hz+"/"+sweeps),b=traces.get((2*hz)+"/"+sweeps);
      if(b.projections!==2*a.projections)throw Error("refinement clock work count");
      contrasts.push({factor:"clock",sweeps,from:hz,to:2*hz,...traceError(a,b,mass)});
    }
    const historical=clockRows.find(x=>x.method==="xpbd"&&x.hz===30&&x.order===order&&x.load===L.id&&JSON.stringify(x.inverse_masses)===JSON.stringify(mass));
    const replay=contrasts.find(x=>x.factor==="clock"&&x.sweeps===8&&x.from===480);
    if(!historical||replay.max_rms_m!==historical.refinement.max_rms_m)throw Error("refinement historical replay");
    const c1=contrasts.find(x=>x.factor==="clock"&&x.sweeps===32&&x.from===480);
    const c2=contrasts.find(x=>x.factor==="clock"&&x.sweeps===32&&x.from===960);
    refineRows.push({inverse_masses:mass,order,load:L.id,contrasts,ratio_32_sweep_clock:c1.max_rms_m===0?null:c2.max_rms_m/c1.max_rms_m,
      traces:Array.from(traces,([key,x])=>({key,projections:x.projections,samples:x.samples}))});
  }
  const exactSelf=traceError({samples:[{t:.1,points:heldRest}]},{samples:[{t:.1,points:heldRest}]},[0,1,2,.5,1.5]);
  let clockMismatch=false;
  try{traceError({samples:[{t:.1,points:heldRest}]},{samples:[{t:.2,points:heldRest}]},[0,1,2,.5,1.5]);}catch(e){if(!/clock sample mismatch/.test(e.message))throw e;clockMismatch=true;}
  if(refineRows.length!==8||refineRows.some(x=>x.contrasts.length!==7)||exactSelf.max_rms_m!==0||!clockMismatch)throw Error("fine refinement control");
  const refinementScreen={claim:"same split XPBD model, fixed compliance, separate time-step and sweep refinement; no physical reference or automatic selection",rows:refineRows,negative_clock_control:clockMismatch};
  return {fine_reference_refinement:refinementScreen,common_clock_integrator:commonClock,equal_work_clock:equalWork,time_integrated_strip:dynamics,heldout_coupling:heldout,coupled_strip:strip,claim:"analytic four-free-point signed dihedral gradient; isolated differential and small-step tests only, not a coupled cloth solver or physical fit",cases,invalid_rejected:rejected,sign_mutation_detected:true};
}
function cloth(){
  const cases=[];
  for(const method of ["pbd","xpbd"])for(const hz of [30,60,120])for(const iterations of [2,8])for(const floor of [.03,.08])cases.push(clothCase(method,hz,iterations,true,floor));
  const negative=clothCase("xpbd",60,2,false,.08);
  if(cases.length!==24||cases.some(x=>x.penetration_m>1e-12||x.anchor_error_m>1e-12||!Number.isFinite(x.max_edge_strain)))throw Error("positive oracle failed");
  if(negative.penetration_m<=.001)throw Error("negative collision control failed");
  // Match elapsed-time velocity retention to the legacy 60 Hz condition;
  // keep every legacy treatment and compare one factor at a time.
  const normalized=cases.map(c=>clothCase(c.method,c.hz,c.iterations,true,c.floor,c.n,true));
  const normalizedNegative=clothCase("xpbd",60,2,false,.08,6,true);
  const fields=["penetration_m","max_edge_strain","anchor_error_m","center_z_m"];
  const same=(a,b)=>fields.every(k=>a[k]===b[k]);
  if(normalized.length!==24||normalized.some(x=>fields.some(k=>!Number.isFinite(x[k]))||x.penetration_m>1e-12||x.anchor_error_m>1e-12))throw Error("normalized contact control failed");
  if(!cases.every((c,i)=>c.hz!==60||same(c,normalized[i]))||!same(negative,normalizedNegative))throw Error("60 Hz exact replay failed");
  const dampingRetention=[30,60,120].map(hz=>({hz,legacy:Math.pow(.99,.6*hz),normalized:Math.pow(Math.pow(.99,60/hz),.6*hz)}));
  if(dampingRetention.some(c=>Math.abs(c.normalized-Math.pow(.99,36))>1e-12)||Math.abs(dampingRetention[0].legacy-dampingRetention[2].legacy)<.1)throw Error("elapsed-time damping oracle failed");
  if(!normalized.some((x,i)=>Math.abs(x.max_edge_strain-cases[i].max_edge_strain)>1e-6))throw Error("damping factor insensitive");
  // Independently step a scalar two-body extension, including signed compression.
  const calibration=[];
  for(const w of [1,2])for(const hz of [30,60,120])for(const iterations of [2,8]) {
    const a=.00001*hz*hz,k=matchedPbdStiffness(hz,iterations,w),expected=a/(w+a);
    for(const initial of [-.02,.02]) {
      let p=initial,x=initial,lambda=0,legacy=initial;
      for(let j=0;j<iterations;j++){
        p-=k*p;legacy-=.35*legacy;
        const dl=(-x-a*lambda)/(w+a);lambda+=dl;x+=w*dl;
      }
      if(Math.abs(p/initial-expected)>1e-12||Math.abs(x/initial-expected)>1e-12)throw Error("isolated constraint residual mismatch");
      calibration.push({w,hz,iterations,initial_m:initial,pbd_stiffness:k,expected_residual:expected,pbd_residual:p/initial,xpbd_residual:x/initial,legacy_residual:legacy/initial});
    }
  }
  let invalid=0;for(const args of [[0,2,1],[60,0,1],[60,2,0],[NaN,2,1]])try{matchedPbdStiffness(...args);}catch(e){invalid++;}
  if(calibration.length!==24||invalid!==4||!calibration.some(c=>Math.abs(c.legacy_residual-c.expected_residual)>.1))throw Error("calibration negative control failed");
  const legacyPbd=normalized.filter(c=>c.method==="pbd");
  const matched=legacyPbd.map(c=>clothCase(c.method,c.hz,c.iterations,true,c.floor,c.n,true,true));
  if(matched.length!==12||matched.some(c=>fields.some(k=>!Number.isFinite(c[k]))||c.penetration_m>1e-12||c.anchor_error_m>1e-12))throw Error("matched cloth contact control failed");
  const deltas=matched.map((c,i)=>c.max_edge_strain-legacyPbd[i].max_edge_strain);
  if(!deltas.some(x=>Math.abs(x)>1e-6))throw Error("stiffness factor insensitive");
  // Held-out load directions and magnitudes at a fixed clock; no retuning.
  const loads=[{id:"reduced_gravity",a:[0,0,-4.905]},{id:"oblique_x",a:[3,0,-9.81]},{id:"oblique_y",a:[0,3,-9.81]}];
  const heldout=[];
  for(const method of ["pbd","xpbd"])for(const iterations of [2,8])for(const load of loads){
    const row=clothCase(method,60,iterations,true,.03,6,true,method==="pbd",load.a);
    const ref=method==="pbd"?matched.find(c=>c.hz===60&&c.iterations===iterations&&c.floor===.03):normalized.find(c=>c.method==="xpbd"&&c.hz===60&&c.iterations===iterations&&c.floor===.03);
    if(!ref||fields.some(k=>!Number.isFinite(row[k]))||row.penetration_m>1e-12||row.anchor_error_m>1e-12)throw Error("heldout load oracle failed");
    heldout.push({...row,load:load.id,acceleration_m_s2:load.a,reference_max_edge_strain:ref.max_edge_strain,strain_delta:row.max_edge_strain-ref.max_edge_strain});
  }
  const restControls=["pbd","xpbd"].map(method=>clothCase(method,60,8,true,.03,6,true,method==="pbd",[0,0,0]));
  const loadNegative=clothCase("xpbd",60,2,false,.03,6,true,false,[3,0,-9.81]);
  let badLoad=0;for(const a of [[0,0],[0,0,Infinity],null])try{clothCase("pbd",60,2,true,.03,6,true,true,a);}catch(e){if(e.message!=="invalid acceleration")throw e;badLoad++;}
  if(heldout.length!==12||restControls.some(c=>c.max_edge_strain>1e-12||c.anchor_error_m>1e-12||c.penetration_m>1e-12||Math.abs(c.center_z_m-.18)>1e-12)||loadNegative.penetration_m<=.001||badLoad!==3||!heldout.some(c=>Math.abs(c.strain_delta)>1e-6))throw Error("heldout load negative/rest control failed");
  // Full crossed family sensitivity at a frozen clock, with a held-out load.
  // PBD/XPBD isolated scalar matching per family; not physical equivalence.
  const familyCases=[],familyCalibration=[];
  for(const family of ["structural","shear","bend"])for(const compliance of [.00001,.00004])for(const w of [1,2])for(const initial of [-.02,.02]){
    const a=compliance*60*60,k=matchedPbdStiffness(60,8,w,compliance);
    let p=initial,x=initial,lambda=0;
    for(let i=0;i<8;i++){p-=k*p;const dl=(-x-a*lambda)/(w+a);lambda+=dl;x+=w*dl;}
    const oracle=1/(1+w/a);
    if(Math.abs(p/initial-oracle)>1e-12||Math.abs(x/initial-oracle)>1e-12)throw Error("family calibration");
    familyCalibration.push({family,compliance,w,initial,oracle,pbd:p/initial,xpbd:x/initial});
  }
  const uniform={structural:.00001,shear:.00001,bend:null};
  for(const method of ["pbd","xpbd"]){
    const baseline=clothCase(method,60,8,true,.03,6,true,method==="pbd");
    const replay=clothCase(method,60,8,true,.03,6,true,method==="pbd",[0,0,-9.81],uniform);
    if(!same(baseline,replay)||replay.edgeCounts.bend!==0||replay.edgeCounts.structural!==60||replay.edgeCounts.shear!==50)throw Error("family legacy replay");
  }
  for(const method of ["pbd","xpbd"])for(const structural of [.00001,.00004])for(const shear of [.00001,.00004])for(const bend of [null,.00004])for(const load of [{id:"reference",a:[0,0,-9.81]},{id:"heldout_oblique",a:[3,0,-9.81]}]){
    const profile={structural,shear,bend};
    const row=clothCase(method,60,8,true,.03,6,true,method==="pbd",load.a,profile);
    if(row.edgeCounts.bend!==(bend===null?0:48)||row.anchor_error_m>1e-12||row.penetration_m>1e-12||!Object.values(row.familyStrain).every(Number.isFinite))throw Error("family grid oracle");
    familyCases.push({...row,profile,load:load.id});
  }
  const familyEffects={};
  for(const factor of ["structural","shear","bend"]){
    const pairs=familyCases.filter(c=>c.profile[factor]===(factor==="bend"?null:.00001)).map(c=>{
      const other=familyCases.find(d=>d.method===c.method&&d.load===c.load&&d.profile[factor]===.00004&&Object.keys(c.profile).every(k=>k===factor||d.profile[k]===c.profile[k]));
      if(!other)throw Error("missing paired family treatment");
      return Math.max(...["structural","shear"].map(k=>Math.abs(other.familyStrain[k]-c.familyStrain[k])));
    });
    if(pairs.length!==16||Math.max(...pairs)<=1e-6)throw Error("insensitive family factor "+factor);
    familyEffects[factor]={paired_cases:pairs.length,max_strain_delta:Math.max(...pairs)};
  }
  let badFamily=0;for(const profile of [{...uniform,shear:0},{...uniform,structural:NaN},{...uniform,bend:-1},{}])try{clothCase("xpbd",60,8,true,.03,6,true,false,[0,0,-9.81],profile);}catch(e){if(e.message!=="invalid family compliance")throw e;badFamily++;}
  const familyRest=clothCase("xpbd",60,8,true,.03,6,true,false,[0,0,0],{...uniform,bend:.00004});
  if(familyCases.length!==32||familyCalibration.length!==24||badFamily!==4||familyRest.max_edge_strain>1e-12)throw Error("family negative/rest control");
  return {jacobian_screen:jacobianScreen(),hinge_screen:hingeScreen(),family_screen:{claim:"synthetic distance constraint families, two-hop bending proxy only; no physical material or native fit",cases:familyCases,calibration:familyCalibration,effects:familyEffects,invalid_rejected:badFamily,rest:familyRest},heldout_load_screen:{claim:"fixed calibrated scalar residual, held-out static synthetic acceleration; no bending, physical equivalence or native fit",cases:heldout,restControls,loadNegative,invalid_rejected:badLoad},isolated_stiffness_screen:{claim:"isolated scalar residual match only; coupled grid and physical material equivalence remain unknown",calibration,invalid_rejected:invalid,matched,matched_max_strain_delta:deltas},lane:"cloth_screen",claim:"narrow synthetic flat-plane contact only; unequal stiffness semantics; not native cloth, NeDO or garment fit",design:"2 methods x 3 time steps x 2 iterations x 2 floor heights; fixed original grid; no performance ranking",cases,negative,damping_screen:{reference_hz:60,normalized,normalizedNegative,dampingRetention,matched_max_strain_delta:normalized.map((x,i)=>x.max_edge_strain-cases[i].max_edge_strain),claim:"one factor isolated; constraint stiffness and iteration effects remain confounded"}};
}
function geometry(){
  const tri=[[-1,-1,0],[1,-1,0],[0,1,0]], sq=(a,b)=>a.reduce((s,x,k)=>s+(x-b[k])**2,0);
  function segment(q,a,b){const d=b.map((x,k)=>x-a[k]),t=Math.min(1,Math.max(0,d.reduce((s,x,k)=>s+x*(q[k]-a[k]),0)/d.reduce((s,x)=>s+x*x,0)));return sq(q,a.map((x,k)=>x+t*d[k]));}
  function nearest(q){if(q.length!==3||!q.every(Number.isFinite))throw Error("invalid point");const [x,y,z]=q;const u=(y+1)/2, v=(x+1-u)/2, w=1-u-v;if(Math.min(u,v,w)>=0)return Math.abs(z);return Math.sqrt(Math.min(...tri.map((a,i)=>segment(q,a,tri[(i+1)%3]))));}
  const cases=[];
  for(const y of [-1.25,-1,-.5,0,.5,1,1.25])for(const z of [-.04,0,.04]){
    const q=[0,y,z],expected=Math.hypot(z,Math.max(0,-1-y,y-1)),surface=nearest(q),vertex=Math.sqrt(Math.min(...tri.map(a=>sq(q,a))));
    if(Math.abs(surface-expected)>1e-12)throw Error("analytic oracle mismatch");
    cases.push({q,surface_m:surface,nearest_vertex_m:vertex,expected_m:expected,vertex_abs_error_m:Math.abs(vertex-expected)});
  }
  let invalid=false;try{nearest([0,NaN,0]);}catch(e){invalid=true;}
  if(!invalid||!cases.some(x=>x.vertex_abs_error_m>.5))throw Error("negative control failed");
  return {lane:"geometry_screen",claim:"fixed triangle unsigned-distance analytic oracle only; not a signed body mesh, native collision or garment fit",design:"7 axial positions x 3 elevations",cases,invalid_rejected:invalid,vertex_false_precision_control:true};
}
const lane=process.argv[2];
if(!["cloth","geometry"].includes(lane))throw Error("select cloth or geometry");
console.log(JSON.stringify({node:process.version,...(lane==="cloth"?cloth():geometry())},null,2));
