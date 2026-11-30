// R08-B: actual offline Chrome canvas/pixel, semantic state and 320px qualification.
// PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL; not source physics, iOS/VoiceOver or GPU HIL.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const chrome=process.env.CHROME_BIN||'google-chrome';
const shotPath=process.env.VOCAL_BROWSER_SCREENSHOT||'';
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const checks=[];
function check(name,ok){assert.ok(ok,name);checks.push(name);}
const allowed=new Map([['/','index.html'],['/core.mjs','core.mjs']]);
const server=http.createServer(async(req,res)=>{
  const name=allowed.get(new URL(req.url,'http://127.0.0.1').pathname);
  if(req.method!=='GET'||!name){res.writeHead(404).end('not found');return;}
  try{const data=await fs.readFile(path.join(root,name));res.writeHead(200,{'content-type':name.endsWith('.html')?'text/html; charset=utf-8':'text/javascript; charset=utf-8','cache-control':'no-store','x-content-type-options':'nosniff'});res.end(data);}catch{res.writeHead(500).end('no source');}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const port=server.address().port;
const tmp=await fs.mkdtemp(path.join(os.tmpdir(),'vocal-r08-browser-'));
const profile=path.join(tmp,'chrome-profile');
const child=spawn(chrome,['--headless=new','--no-sandbox','--no-first-run','--disable-default-apps','--disable-background-networking','--disable-extensions','--disable-sync','--disable-dev-shm-usage','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--remote-allow-origins=*','--user-data-dir='+profile,'--use-angle=swiftshader-webgl','about:blank'],{stdio:['ignore','ignore','pipe']});
let chromeStderr='';child.stderr.on('data',b=>{chromeStderr=(chromeStderr+b.toString()).slice(-5000);});
let socket=null;const pending=new Map();let seq=0;
async function close(){
  for(const p of pending.values()){clearTimeout(p.timeout);p.reject(new Error('browser closed'));}pending.clear();
  if(socket){try{socket.close();}catch{}}
  if(child.exitCode===null){child.kill('SIGTERM');setTimeout(()=>{if(child.exitCode===null)child.kill('SIGKILL');},700).unref();}
  await new Promise(resolve=>server.close(resolve));
  await fs.rm(tmp,{recursive:true,force:true,maxRetries:3,retryDelay:100});
}
function call(method,params={}){
  const id=++seq;
  return new Promise((resolve,reject)=>{
    const timeout=setTimeout(()=>{pending.delete(id);reject(new Error('CDP timeout '+method));},12000);
    pending.set(id,{resolve,reject,timeout});
    socket.send(JSON.stringify({id,method,params}));
  });
}
async function evaluate(expression){
 const out=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
 if(out.exceptionDetails)throw new Error('browser evaluate '+JSON.stringify(out.exceptionDetails));
 return out.result?.value;
}
async function until(expression){
 for(let i=0;i<90;i++){
  const x=await evaluate(expression);if(x)return x;await sleep(90);
 }
 console.error('BROWSER_DEBUG',JSON.stringify(await evaluate(`({url:location.href,title:document.title,hasRoot:!!document.getElementById('readout'),readout:document.getElementById('readout')?.textContent,mode:document.getElementById('mode')?.value,body:document.body?.textContent.slice(-900)})`)));
 throw new Error('browser did not reach '+expression);
}
async function capture(){
  // Captured from actual canvas framebuffers; does not hash surrounding UI text.
  const v=await evaluate(`(()=>{const ids=['sagittal','sections','mesh'];return {\
    hashes:ids.map(id=>({id,data:document.getElementById(id).toDataURL('image/png')})),\
    readout:document.getElementById('readout').textContent,\
    status:document.getElementById('fallback').textContent,\
    sample:document.getElementById('seek').value,\
    time:document.getElementById('time').textContent\
  };})()`);
  return {...v,hashes:Object.fromEntries(v.hashes.map(x=>[x.id,digest(Buffer.from(x.data.split(',')[1],'base64'))]))};
}
async function setInput(id,val,event='input'){
 await evaluate(`(()=>{const e=document.getElementById(${JSON.stringify(id)});e.value=${JSON.stringify(val)};e.dispatchEvent(new Event(${JSON.stringify(event)},{bubbles:true}));return true;})()`);
 await sleep(180);
}
try{
 let portChrome=0;
 for(let i=0;i<100;i++){
  try{const raw=await fs.readFile(path.join(profile,'DevToolsActivePort'),'utf8');portChrome=Number(raw.trim().split('\n')[0]);if(portChrome>0)break;}catch{}
  if(child.exitCode!==null)throw Error('Chrome exited '+child.exitCode+': '+chromeStderr);
  await sleep(100);
 }
 if(!portChrome)throw Error('Chrome CDP port unavailable: '+chromeStderr);
 let target;
 for(let i=0;i<60;i++){
  try{const r=await fetch(`http://127.0.0.1:${portChrome}/json/list`,{signal:AbortSignal.timeout(600)});const z=await r.json();target=z.find(x=>x.type==='page'&&x.webSocketDebuggerUrl);if(target)break;}catch{}
  await sleep(100);
 }
 if(!target)throw Error('Chrome target discovery failed');
 socket=new WebSocket(target.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error('WebSocket connect timeout')),7000);
  socket.addEventListener('open',()=>{clearTimeout(timer);resolve();},{once:true});
  socket.addEventListener('error',()=>{clearTimeout(timer);reject(Error('WebSocket connect error'));},{once:true});
 });
 socket.addEventListener('message',msg=>{
  let x;try{x=JSON.parse(msg.data);}catch{return;}
  if(!x.id)return;const p=pending.get(x.id);if(!p)return;pending.delete(x.id);clearTimeout(p.timeout);
  if(x.error)p.reject(Error(JSON.stringify(x.error)));else p.resolve(x.result);
 });
 await call('Page.enable');await call('Runtime.enable');
 if(process.env.VOCAL_BROWSER_INLINE==='1'){
   // Managed local test policy blocks even 127.0.0.1 navigation. Retain actual
   // page logic but inline the original ESM source declarations for pixel QA.
   // Hosted CI ALWAYS exercises the original HTTP and native ESM path.
   const originalHTML=await fs.readFile(path.join(root,'index.html'),'utf8');
   const originalCore=await fs.readFile(path.join(root,'core.mjs'),'utf8');
   const snippet=originalCore.replace(/\bexport /g,'');
   const html=originalHTML.replace("import {RATE,DURATION_S,MODES,frameAt,traceFor,waveFor} from './core.mjs';",snippet);
   assert.notEqual(html,originalHTML,'inline substitution failed');
   const tree=await call('Page.getFrameTree');
   await call('Page.setDocumentContent',{frameId:tree.frameTree.frame.id,html});
 }else{
   await call('Page.navigate',{url:`http://127.0.0.1:${port}/`});
 }
 await until(`document.getElementById('readout')?.textContent.includes('sample 0/144000')`);
 await sleep(250);
 const initial=await capture();
 const title=await evaluate('document.title');
 check('real HTML and media loaded in Chrome',title.includes('Vocal System Multiview')&&initial.readout.includes('glottal_proxy'));
 check('three rasterized nonempty distinct canvas surfaces',new Set(Object.values(initial.hashes)).size===3&&Object.values(initial.hashes).every(x=>/^[a-f0-9]{64}$/.test(x)));
 check('initial source sample 0',initial.sample==='0'&&initial.time.startsWith('0.000'));
 await setInput('seek','48000');
 const t1=await capture();
 check('seek selects exact 48000 audio sample',t1.readout.includes('sample 48000/144000')&&t1.time.startsWith('1.000'));
 for(const id of ['sagittal','sections','mesh'])check(id+' actual rendered pixels change with state',t1.hashes[id]!==initial.hashes[id]);
 await setInput('seek','0');
 const back=await capture();
 for(const id of ['sagittal','sections','mesh'])check(id+' same sample re-renders identical pixels',back.hashes[id]===initial.hashes[id]);
 await setInput('seek','48000');
 await setInput('yaw','120');
 const yaw=await capture();
 check('3D yaw changes only 3D framebuffer',yaw.hashes.mesh!==t1.hashes.mesh&&yaw.hashes.sagittal===t1.hashes.sagittal&&yaw.hashes.sections===t1.hashes.sections);
 await setInput('mode','avian','change');
 const bird=await capture();
 check('actual bird source changes all three canvas rasters',bird.readout.includes('paired_syrinx_proxy')&&bird.hashes.sagittal!==yaw.hashes.sagittal&&bird.hashes.sections!==yaw.hashes.sections&&bird.hashes.mesh!==yaw.hashes.mesh);
 await setInput('mode','alien','change');
 const alien=await capture();
 check('fictional alien source changes all three canvas rasters',alien.readout.includes('fictional_dual_proxy')&&alien.hashes.sagittal!==bird.hashes.sagittal&&alien.hashes.sections!==bird.hashes.sections&&alien.hashes.mesh!==bird.hashes.mesh);
 check('mode reset clock and no automatic playback',alien.sample==='0'&&await evaluate(`document.getElementById('play').getAttribute('aria-pressed')==='false'`));
 await setInput('lang','th','change');
 check('Thai semantics and labels actually change',await evaluate(`document.documentElement.lang==='th' && /[\u0E00-\u0E7F]/.test(document.getElementById('play').textContent)`));
 await setInput('lang','de','change');
 check('German semantics and labels actually change',await evaluate(`document.documentElement.lang==='de' && document.getElementById('play').textContent.includes('Audio')`));
 await call('Accessibility.enable');
 const ax=(await call('Accessibility.getFullAXTree')).nodes||[];
 check('actual Chrome accessibility names include controls and canvases',ax.filter(x=>x.role?.value==='image'&&x.name?.value).length>=3&&ax.filter(x=>x.role?.value==='combobox'&&x.name?.value).length>=2);
 for(const width of [320,375]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:812,deviceScaleFactor:1,mobile:true});
  await sleep(100);
  const dims=await evaluate(`({width:innerWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth})`);
  if(!(dims.width===width&&dims.scroll<=width+1&&dims.body<=width+1))console.error('VIEWPORT_FAILURE',JSON.stringify({width,dims,overflow:await evaluate(`Array.from(document.querySelectorAll('*')).filter(x=>x.getBoundingClientRect().right>320+1).slice(0,12).map(x=>({tag:x.tagName,id:x.id,className:x.className,right:x.getBoundingClientRect().right}))`)}));
  check(width+'px browser viewport no horizontal overflow',dims.width===width&&dims.scroll<=width+1&&dims.body<=width+1);
 }
 const png=Buffer.from((await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64');
 check('real Chrome screenshot PNG evidence',png.length>2000&&png.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])));
 if(shotPath)await fs.writeFile(shotPath,png);
 // Optional R08-C source-only audiovisual production. This reuses the exact
 // qualified native CDP driver; it never synthesizes or re-times the audio.
 const synchronizedCaptures=[];
 if(process.env.VOCAL_CAPTURE_DIR){
  const dest=path.resolve(process.env.VOCAL_CAPTURE_DIR);
  const modes=String(process.env.VOCAL_CAPTURE_MODES||'human').split(',');
  assert.ok(modes.length>0&&modes.length<=3&&modes.every(x=>['human','avian','alien'].includes(x))&&new Set(modes).size===modes.length,'invalid capture modes');
  await fs.mkdir(dest,{recursive:true});
  await call('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await setInput('lang','en','change');
  await setInput('yaw','30');
  for(const mode of modes){
   await setInput('mode',mode,'change');
   const modeDir=path.join(dest,mode);await fs.mkdir(modeDir,{recursive:true});
   const hashes=new Set();let first='',last='';
   for(let n=0;n<60;n++){
    const exactSample=n*2400; // 48,000 PCM samples / 20 visual FPS.
    await evaluate(`(()=>{const s=document.getElementById('seek');s.value=${JSON.stringify(String(exactSample))};s.dispatchEvent(new Event('input',{bubbles:true}));return true;})()`);
    const valid=await evaluate(`document.getElementById('seek').value===${JSON.stringify(String(exactSample))}&&document.getElementById('readout').textContent.includes(${JSON.stringify('sample '+exactSample+'/144000')})`);
    assert.ok(valid,mode+' frame '+n+' sample→visible-state mismatch');
    await sleep(30); // compositor posts real canvas pixels after synchronous event draw
    const b=Buffer.from((await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64');
    assert.ok(b.length>3000&&b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])),'invalid browser PNG');
    const h=digest(b);hashes.add(h);if(n===0)first=h;if(n===59)last=h;
    await fs.writeFile(path.join(modeDir,`frame-${String(n).padStart(4,'0')}.png`),b,{flag:'wx'});
   }
   assert.equal(hashes.size,60,mode+' repeated pixels or non-advancing capture');
   synchronizedCaptures.push({mode,output_frames:60,frames_per_second:20,source_rate_hz:48000,samples_per_frame:2400,last_frame_sample_index:141600,first_frame_sha256:first,last_frame_sha256:last,
      raster:'ACTUAL_CHROME_CAPTURE_NOT_ANATOMY',synchronization:'SAMPLE_INDEX_AS_SOURCE_TIMELINE_UNMUXED'});
  }
 }
 const receipt={schema:'vocal_multiview_browser_pixels.v0',status:'PASS_ACTUAL_CHROME_RASTER_ONLY',classification:'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL',source_model:'vocal_multiview_proxy.v0',
   actual_browser:true,source_route:process.env.VOCAL_BROWSER_INLINE==='1'?'INLINED_FOR_MANAGED_BROWSER_POLICY_NOT_SERVED_MODULE':'HTTP_E2E_ORIGINAL_MODULE',webgl_or_fallback:initial.status.includes('WebGL unavailable')?'CPU_3D_FALLBACK':'WEBGL_INITIALIZED_NOT_GPU_HIL',
   scientific_claims:'NOT_QUALIFIED',real_iphone_voiceover:'NOT_TESTED',perceptual_voice_quality:'NOT_TESTED',
   checks,check_count:checks.length,canvas_digest_initial:initial.hashes,canvas_digest_1s:t1.hashes,screenshot_sha256:digest(png),screenshot_bytes:png.length,viewports_tested:[320,375],synchronized_captures:synchronizedCaptures};
 console.log(JSON.stringify(receipt));
}finally{await close();}
