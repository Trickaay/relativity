// Counters describe CPU submissions. Driver execution time is never inferred.
const stages={
 accel:['Gravity · acceleration','gravity','accel'],kick:['Gravity · velocity','gravity','kick'],
 drift:['Gravity · position','gravity','drift'],body:['Planet · surface & air','material','sample'],
 sky:['Star field'],flight_force:['Orion · force sample','orion','flight_force'],
 disk:['Accretion disk'],particle3d:['Seeded rules'],lenia:['Particle Lenia'],
 dynamics:['Atlas · dynamics'],sprites:['Atlas · sprites'],develop:['Atlas · trails & colour']
}
const diag={links:{},draws:{},readbacks:0,last:[],lastUpdate:0,checked:null}
function linked(key,p){
 if(!key)return
 diag.links[key]={p,source:{},hashes:null}
 diag.draws[key]=0
 if(!$('diag').hidden)inspectSource(key)
}
function recordDraw(key){
 diag.draws[key]++
 if(['kick','accel','drift'].includes(key)){
  diag.last.push(key)
  if(diag.last.length>4)diag.last.shift()
 }
}
function triangle(key){
 gl.drawArrays(gl.TRIANGLES,0,3);recordDraw(key)
}
async function digestText(s){
 if(!globalThis.crypto?.subtle)return null
 const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))
 return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('')
}
function inspectSource(key){
 const row=diag.links[key]
 if(!row)return
 if(row.pending)return row.pending
 row.pending=(async()=>{
  const list=gl.getAttachedShaders(row.p)
  for(const shader of list){
   const type=gl.getShaderParameter(shader,gl.SHADER_TYPE)
   row.source[type===gl.FRAGMENT_SHADER?'frag':'vert']=gl.getShaderSource(shader)
  }
  row.uniforms=Array.from({length:gl.getProgramParameter(row.p,gl.ACTIVE_UNIFORMS)},(_,i)=>gl.getActiveUniform(row.p,i).name)
  row.ok=gl.getProgramParameter(row.p,gl.LINK_STATUS)
  row.hashes=await Promise.all([row.source.vert,row.source.frag].map(digestText))
 })().catch(()=>{row.ok=false;row.hashes=[]})
 return row.pending
}
function identityStatus(k){
 const row=diag.links[k]
 if(!row)return 'On demand · not linked'
 if(!row.hashes)return 'Checking source…'
 if(!row.ok)return 'Link or source unavailable'
 if(row.hashes.some(v=>!v))return 'SHA-256 unavailable in this browser'
 return row.hashes.length===2&&row.hashes.every((h,i)=>h===D.expected[k][i])?'Linked · both sources match build':'Source mismatch'
}
// Independent double-precision reference, using the input values submitted as F32.
function accelerationCheck(gravity){
 const {bodiesRaw:b,accRaw:a}=gravity,g=Math.fround(D.g),eps=Math.fround(D.eps2)
 const ref=new Array(N*4).fill(0)
 for(let i=0;i<N;i++)for(let j=0;j<N;j++){
  const d=[0,1,2].map(k=>b[4*j+k]-b[4*i+k])
  const inv=1/Math.sqrt(dot(d,d)+eps),m=g*b[j*4+3]
  for(let k=0;k<3;k++)ref[4*i+k]+=d[k]*m*inv**3
  if(i!==j)ref[4*i+3]-=m*inv
 }
 const errors=ref.map((v,i)=>Math.abs(v-a[i])),peak=Math.max(...errors),limit=2e-6
 return {passed:a.length===4*N&&Number.isFinite(peak)&&peak<=limit,limit,peak,worst:errors.indexOf(peak),
  step:gravity.steps,g,eps2:eps,bodies:b.slice(),gpu:a.slice(),cpu:ref}
}
function checkGravity(){
 const r=diag.checked=accelerationCheck(sim)
 show('compareGPU','Sandbox '+(r.passed?'Pass':'Fail')+' · step '+r.step+' · '+r.cpu.length+' lanes · max |Δ| '+r.peak.toExponential(2)+(r.passed?' ≤ ':' > ')+r.limit.toExponential(0))
 $('compareGPU').dataset.warn=String(!r.passed)
}
function stageMenu(){
 const key=$('stage').value,[,family,k]=stages[key]
 const options=[['frag','Linked fragment'],['vert','Linked vertex']]
 if(family)options.push([family+'.rfrk','VisiLang source'],[family+'.ir','Typed IR'],[k+'.glsl','SDK GLSL'])
 const list=$('language');list.replaceChildren()
 for(const [id,title] of options)list.add(new Option(title,id))
 const info=family?key==='body'?'VisiLang material functions + handwritten ray, terrain & atmosphere GLSL.':
  key==='flight_force'?'VisiLang → GLSL ES · one GPU sample. JavaScript integrates the trajectory.':
  'VisiLang → typed IR → GLSL → WebGL 2 texture pass.':
  ['particle3d','lenia'].includes(key)?'Earlier generated GLSL adapted to WebGL 2.'+(key==='lenia'?' Handwritten rotor drift.':''):
  key==='disk'?'RFR disk palette & glow + illustrative lensing in handwritten GLSL.':'Handwritten GLSL ES · '+stages[key][0]+'.'
 show('binding',info+(family?' SDK '+D.build.revision.slice(0,9):''))
 refreshPanel(true)
}
function refreshPanel(force=false){
 if($('diag').hidden)return
 const key=$('stage').value,row=diag.links[key],kind=$('language').value
 const state=identityStatus(key)
 show('integrity',state);$('integrity').dataset.warn=String(!state.startsWith('Linked'))
 show('screen','WebGL 2 · '+W+' × '+H+' · '+(demo?'Gallery':pilot?'Flight':flight?'Mission':'Solar System'))
 show('submitted',(diag.draws[key]||0).toLocaleString('en-US')+' draws submitted'+(row?.uniforms?' · '+row.uniforms.length+' uniforms':''))
 show('banks','Sandbox gravity · '+N+' × 1 RGBA32F · '+diag.readbacks+' total readbacks · recent gravity passes (incl. flight) '+diag.last.join(' → '))
 if(force||!$('listing').hidden){
  show('shaderText',D.trace[kind]??row?.source[kind]??'Open the relevant scene to link this program.')
  const hash=D.build.files[kind]||row?.hashes?.[kind==='vert'?0:1]
  show('hash',hash?'SHA-256 '+hash:'')
 }
}
function selectStage(key){
 $('stage').value=key;stageMenu()
}
function toggleDiag(){
 const box=$('diag');box.hidden=!box.hidden;$('inspect').setAttribute('aria-expanded',String(!box.hidden))
 if(box.hidden){$('inspect').focus({preventScroll:true});return}
 for(const key in diag.links)inspectSource(key)
 selectStage(demo?demo.key:trial?'flight_force':'accel')
}
async function evidence(){
 const programs={}
 for(const key of Object.keys(diag.links))await inspectSource(key)
 for(const [k,row] of Object.entries(diag.links)){
  programs[k]={status:identityStatus(k),hashes:row.hashes,expected:D.expected[k],uniforms:row.uniforms,draws:diag.draws[k]}
 }
 return {renderer:$('hardware').textContent,screen:$('screen').textContent,compiler:D.build,
  programs,gravitySampleScope:"Latest sandbox readback, excluding flight preview",readbacks:diag.readbacks,gravityPasses:diag.last.slice(),gravitySample:diag.checked,
  preview:pilot?{seconds:pilot.seconds,target:D.names[pilot.id],positionKm:pilot.pos,
   mode:pilot.route?'guided':pilot.lock?.omega?'orbit':pilot.lock?'matched':pilot.braking?'braking':'inertial',
   velocityKmS:pilot.route?null:pilot.vel}:null,
  gallery:demo?{mode:demo.mode,tick:demo.tick,seed:demo.seed}:null}
}
function debugControls(){
 const ext=gl.getExtension('WEBGL_debug_renderer_info')
 show('hardware',gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER))
 for(const [k,[title]] of Object.entries(stages))$('stage').add(new Option(title,k))
 $('inspect').onclick=$('hideDiag').onclick=toggleDiag
 $('stage').onchange=stageMenu
 $('language').onchange=()=>refreshPanel(true)
 $('expandTrace').onclick=()=>{
  $('listing').hidden=!$('listing').hidden
  $('expandTrace').setAttribute('aria-expanded',String(!$('listing').hidden))
  refreshPanel(true)
 }
 $('checkGPU').onclick=checkGravity
 $('exportGPU').onclick=async()=>{
  checkGravity()
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([JSON.stringify(await evidence(),null,2)],{type:'application/json'}))
  link.download='relativity-pipeline.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000)
 }
}
