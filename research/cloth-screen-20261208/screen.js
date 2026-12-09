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
  return {family_screen:{claim:"synthetic distance constraint families, two-hop bending proxy only; no physical material or native fit",cases:familyCases,calibration:familyCalibration,effects:familyEffects,invalid_rejected:badFamily,rest:familyRest},heldout_load_screen:{claim:"fixed calibrated scalar residual, held-out static synthetic acceleration; no bending, physical equivalence or native fit",cases:heldout,restControls,loadNegative,invalid_rejected:badLoad},isolated_stiffness_screen:{claim:"isolated scalar residual match only; coupled grid and physical material equivalence remain unknown",calibration,invalid_rejected:invalid,matched,matched_max_strain_delta:deltas},lane:"cloth_screen",claim:"narrow synthetic flat-plane contact only; unequal stiffness semantics; not native cloth, NeDO or garment fit",design:"2 methods x 3 time steps x 2 iterations x 2 floor heights; fixed original grid; no performance ranking",cases,negative,damping_screen:{reference_hz:60,normalized,normalizedNegative,dampingRetention,matched_max_strain_delta:normalized.map((x,i)=>x.max_edge_strain-cases[i].max_edge_strain),claim:"one factor isolated; constraint stiffness and iteration effects remain confounded"}};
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
