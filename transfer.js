// All solver vectors are Earth-centred, J2000 ecliptic, in km and seconds.
const OR=D.artemis, horizon=(OR.orion.length-1)*120,epoch=Date.parse(OR.start.replace(' ','T')+':00Z')
const MU=[398600.435507,4902.800118,132712440041.279419]
const flagged=new Set(OR.flags)
const trackStart=3329*120
let trial=null,forceGPU=null
function ephem(rows,t){
 const index=t/720
 if(index<0||index>rows.length-1)throw Error('Body ephemeris exhausted')
 return interpolate(rows,index,720).slice(0,3)
}
const moonAt=t=>ephem(OR.moon,t),sunAt=t=>ephem(OR.sun,t)
function recorded(t){
 if(t<0||t>horizon||t%120&&flagged.has(Math.floor(t/120)))return null
 return interpolate(OR.orion,t/120,120)
}
function originTime(s){
 const t=clamp(s,0,horizon)
 return recorded(t)?t:Math.round(t/120)*120
}
function directionEdit(start,impulse){
 const v=start.slice(3),t=unit(v),n=unit(cross(start.slice(0,3),v)),o=cross(t,n)
 const dv=add(scale(t,impulse[0]),add(scale(o,impulse[1]),scale(n,impulse[2])))
 return start.slice(0,3).concat(add(v,scale(dv,.001)))
}
function drive(t,state,dt){
 const s0=moonAt(t),s1=moonAt(t+dt/2),s2=moonAt(t+dt)
 const a0=sunAt(t),a1=sunAt(t+dt/2),a2=sunAt(t+dt)
 const accel=(s,m,a)=>s.slice(3).concat(orion_force(s.slice(0,3),m,a,MU))
 const k1=accel(state,s0,a0),k2=accel(add(state,scale(k1,dt/2)),s1,a1)
 const k3=accel(add(state,scale(k2,dt/2)),s1,a1),k4=accel(add(state,scale(k3,dt)),s2,a2)
 return state.map((x,i)=>x+dt*(k1[i]+2*k2[i]+2*k3[i]+k4[i])/6)
}
function contact(state,t){
 const r=state.slice(0,3)
 if(mag(r)<=6378.137)return 'Earth'
 if(mag(sub(r,moonAt(t)))<=1737.4)return 'Moon'
 return null
}
// A grazing trajectory may enter and leave the reference sphere in one step.
// Locate the radial minimum only on steps that reverse radial motion nearby.
function firstContact(t,s,next,dt){
 const endBody=contact(next,t+dt)
 if(endBody)return [endBody,dt]
 const moonState=at=>interpolate(OR.moon,at/720,720)
 for(const name of ['Earth','Moon']){
  const radius=name==='Earth'?6378.137:1737.4
  const relative=(x,at)=>name==='Earth'?x:sub(x,moonState(at))
  const radial=x=>dot(x.slice(0,3),x.slice(3))
  const a=relative(s,t)
  if(mag(a.slice(0,3))>radius+600||radial(a)>=0||radial(relative(next,t+dt))<=0)continue
  let lo=0,hi=dt
  for(let i=0;i<24;i++){
   const m=(lo+hi)/2
   if(radial(relative(drive(t,s,m),t+m))<0)lo=m
   else hi=m
  }
  const near=mag(relative(drive(t,s,hi),t+hi).slice(0,3))
  if(near<=radius)return [name,hi]
 }
 return null
}
// Integration depends only on the starting state and the two perturbing ephemerides.
function coast(start,initial,end){
 if(!(start>=0&&end>start&&end<=(OR.moon.length-1)*720))throw Error('Invalid interval')
 const points=[{t:start,state:initial}]
 let t=start,s=initial,entry=mag(initial.slice(0,3))<=6500.137
 while(t<end){
  const dt=Math.min(30,end-t,120-t%120)
  const next=drive(t,s,dt)
  if(!next.every(Number.isFinite))throw Error('Nonfinite trajectory')
  if(mag(next.slice(0,3))<=6500.137)entry=true
  const hit=firstContact(t,s,next,dt)
  if(hit){
   const body=hit[0]
   let lo=0,hi=hit[1]
   for(let k=0;k<26;k++){
    const mid=(lo+hi)/2
    if(contact(drive(t,s,mid),t+mid))hi=mid
    else lo=mid
   }
   points.push({t:t+hi,state:drive(t,s,hi)})
   return {points,body,end:t+hi,entry}
  }
  t+=dt;s=next
  if(t%120===0||t===end)points.push({t,state:s})
 }
 return {points,body:null,end,entry}
}
function atTime(path,t){
 if(t>path.end||t<path.points[0].t)return null
 const a=path.points
 let l=0,h=a.length-1
 while(h-l>1){
  const k=(l+h)>>1
  if(a[k].t>t)h=k
  else l=k
 }
 const dt=a[h].t-a[l].t
 return interpolate([a[l].state,a[h].state],(t-a[l].t)/dt,dt)
}
function scenario(t,impulse,hours){
 const start=originTime(t),initial=recorded(start)
 const end=hours===240&&start<horizon?horizon:Math.min(start+(hours===240?6:hours)*3600,horizon+21600)
 const control=coast(start,initial,end)
 const burn=coast(start,directionEdit(initial,impulse),end)
 return {start,initial,impulse,control,burn,end:burn.end,requested:t}
}
function sampleForce(state,t){
 if(!forceGPU){
  const target=texture(null)
  forceGPU={p:program(D.kernels.flight_force,'flight_force'),target,fbo:gl.createFramebuffer()}
 }
 const {p,target,fbo}=forceGPU
 const saved=gl.getParameter(gl.FRAMEBUFFER_BINDING),viewport=gl.getParameter(gl.VIEWPORT)
 gl.bindFramebuffer(gl.FRAMEBUFFER,fbo)
 gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,target,0)
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Acceleration target unavailable')
 gl.viewport(0,0,1,1);gl.useProgram(p);gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST)
 for(const [k,v] of Object.entries({r:state.slice(0,3),moon:moonAt(t),sun:sunAt(t),mu:MU}))gl.uniform3fv(loc(p,k),v)
 triangle('flight_force')
 const pixels=new Float32Array(4)
 diag.readbacks++;gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,pixels)
 gl.bindFramebuffer(gl.FRAMEBUFFER,saved);gl.viewport(...viewport)
 if(gl.getError()||pixels[3]!==1||!pixels.every(Number.isFinite))throw Error('Acceleration readback')
 return Array.from(pixels.slice(0,3))
}

// The chart is a view of one forecast. Neither the live banks nor the JPL rows are writable here.
const compact=()=>matchMedia('(max-width:960px),(max-height:600px)').matches
function dateLabel(t){
 const s=new Date(epoch+Math.round(t)*1000).toISOString()
 return s.slice(8,10)+' Apr '+s.slice(11,19)
}
function distanceLabel(a,b){
 if(!a||!b)return '—'
 const km=mag(sub(a.slice(0,3),b.slice(0,3)))
 return km<1?(km*1000).toFixed(1)+' m':km.toLocaleString('en-US',{maximumFractionDigits:2})+' km'
}
function fromBody(s,t){
 const r=s.slice(0,3)
 return convert(focus===3?r:sub(r,moonAt(t)))
}
function trialInstant(){
 const t=trial.time
 return {star:fromBody(sunAt(t),t)}
}
function replayEpoch(i){
 return trackStart+(i>18&&i<19?18:i)*120
}
function beginTrial(){
 const bookmark={flight:{...flight},yaw,pitch,focus}
 flight.running=false;flight.ride=false;flight.solar=false
 trial={bookmark,time:0}
 $('departure').max=horizon
 const second=replayEpoch(flight.i)
 $('milestone').value=''
 $('departure').value=second
 $('hours').value='6';$('tangent').value=25;$('normal').value=$('outward').value=0
 $('scene').dataset.trial='true';$('flightPanel').hidden=false
 $('scene').dataset.edit='false'
 show('return','Back to replay')
 runTrial(second)
}
function returnToTrack(){
 const savedView=trial.bookmark
 trial=null;flight=savedView.flight;yaw=savedView.yaw;pitch=savedView.pitch;focus=savedView.focus
 $('scene').dataset.trial='false';$('flightPanel').hidden=true
 show('return','Exit replay');dirty=true
}
function updateEpoch(){
 const raw=+$('departure').value,t=originTime(raw)
 show('epoch',dateLabel(t)+' · 2026')
 const near=flagged.has(Math.floor(t/120))||flagged.has(Math.ceil(t/120)-1)
 const note=raw!==t?'Nearest sample used. ':near?'Check source spacing. ':''
 show('experimentNote',note+'Run to apply changes.')
 trial.running=false;dirty=true
}
function runTrial(time){
 const delta=['tangent','outward','normal'].map(k=>$(k).valueAsNumber)
 if(delta.some(x=>!Number.isFinite(x)||Math.abs(x)>500)){
  show('experimentNote','Use −500 to 500 m/s in each field.');return
 }
 const h=+$('hours').value,t=originTime(time)
 const model=scenario(time,delta,h)
 trial={...model,time:model.end,running:false,bookmark:trial.bookmark}
 show('epoch',dateLabel(trial.start)+' · 2026')
 const r=model.initial.slice(0,3)
 focus=mag(sub(r,moonAt(t)))<95000?9:3
 $('origin').value=focus
 $('seek').max=trial.end-trial.start
 const flag=t!==time?'Snapped to a sampled state. ':flagged.has(Math.floor(t/120))||flagged.has(Math.ceil(t/120)-1)?'Flagged source interval. ':''
 const stop=trial.burn.body?'Stopped at '+trial.burn.body+' radius.':trial.end>horizon?'Record ends 10 Apr 23:50 TDB.':'Coast ends '+dateLabel(trial.end)+'.'
 const entry=trial.burn.entry||trial.control.entry?' Below 122 km on Earth. Vacuum model only.':''
 show('experimentNote',flag+stop+entry)
 $('scene').dataset.edit='false'
 fitTrial()
}
function fitTrial(){
 flight.zoom=1
 const t=trial.start
 const a=fromBody(trial.initial,t),b=fromBody(trial.burn.points[1].state,trial.burn.points[1].t)
 let n=cross(a,b)
 if(mag(n)<1e-6)n=cross(a,convert(trial.initial.slice(3)))
 n=unit(n)
 if(n[1]<0)n=scale(n,-1)
 pitch=Math.asin(n[1]);yaw=Math.atan2(n[0],n[2])
 // Fit both models and the corresponding recorded arc in one scale.
 const reference=[]
 const lead=Math.min(trial.end-t,6*3600)
 for(let u=Math.max(0,Math.ceil((t-lead)/120)*120);u<t;u+=120)reference.push({t:u,state:recorded(u)})
 for(let u=t;u<trial.end&&u<=horizon;u+=120-u%120){
  const s=recorded(u)
  if(s)reference.push({t:u,state:s})
 }
 const final=recorded(trial.end)
 if(final)reference.push({t:trial.end,state:final})
 const coastArc=trial.control.points.filter(p=>p.t<=trial.end)
 if(trial.end<trial.control.end)coastArc.push({t:trial.end,state:atTime(trial.control,trial.end)})
 trial.paths=[reference,coastArc,trial.burn.points].map((rows,k)=>
  rows.map(({t,state},i)=>({r:fromBody(state,t),t,gap:k===0&&i>0&&flagged.has(Math.floor(rows[i-1].t/120))})))
 let range=2.4*D.radii[focus]
 for(const path of trial.paths)for(const p of path)range=Math.max(range,mag(p.r))
 trial.range=range
 dirty=true
}
function trialView(){
 const r=trial.range/D.radii[focus]
 const w=compact()?W*.4:Math.max(W*.19,(W-580*dpr)*.45)
 const projected=Math.min(w,H*.335)*flight.zoom
 const f=H*6
 return {x:compact()?W*.47:W*.55,y:H*(compact()?.46:.51),f,h:Math.hypot(1,f*r/projected)-1}
}
function chartTrial(){
 const {x,y,f,axes,h}=camera
 const R=D.radii[focus],t=trial.time
 const burn=atTime(trial.burn,t),control=atTime(trial.control,t),truth=recorded(t)
 const colors=['#f2c17d','#e0e6fa','#62edf3']
 function project(r){
  const a=matrix(axes,r),z=(h+1)*R-a[2]
  if(z<=0)return null
  const x1=a[0]*f/z,y1=a[1]*f/z
  if(a[2]<R/(1+h)&&Math.hypot(x1,y1)<f/Math.sqrt(h*(h+2)))return null
  return [x+x1,H-y-y1]
 }
 ink.save()
 ink.lineCap='round'
 for(let i=0;i<3;i++){
  ink.beginPath();ink.strokeStyle=colors[i];ink.lineWidth=(i===2?2.1:1.6)*dpr
  ink.setLineDash(i===1?[4*dpr,5*dpr]:[])
  let active=false
  for(const p of trial.paths[i]){
   const xy=project(p.r)
   if(xy){
    if(active&&!p.gap)ink.lineTo(...xy)
    else ink.moveTo(...xy)
   }
   active=!!xy
  }
  ink.stroke()
 }
 ink.setLineDash([])
 const point=project(fromBody(trial.initial,trial.start))
 if(point){
  ink.strokeStyle='#fff';ink.lineWidth=dpr
  ink.strokeRect(point[0]-4*dpr,point[1]-4*dpr,8*dpr,8*dpr)
  ink.fillStyle='#fff';ink.font=(12*dpr)+'px Segoe UI'
  ink.fillText('Takeover',point[0]+9*dpr,point[1]-8*dpr)
 }
 for(const [i,v] of [truth,control,burn].entries()){
  if(!v)continue
  const pos=project(fromBody(v,t))
  if(!pos)continue
  ink.fillStyle=colors[i];ink.strokeStyle='#060a11';ink.lineWidth=1.3*dpr
  ink.beginPath();ink.arc(...pos,(7-i*1.4)*dpr,0,TAU);ink.fill();ink.stroke()
 }
 ink.restore()
 const force=sampleForce(burn,t)
 show('frameLabel',D.names[focus]+' frame · '+dateLabel(trial.start))
 const end=trial.burn.body&&t===trial.end
 show('status',end?trial.burn.body+' contact':t>horizon?'Forecast only':!truth?'Record gap':'Δv '+mag(trial.impulse).toFixed(1)+' m/s')
 show('force',(mag(force)*1000).toPrecision(4)+' m/s²')
 show('difference',distanceLabel(burn,truth));show('drift',distanceLabel(control,truth))
 show('effect',control?distanceLabel(burn,control):trial.control.body+' contact')
 show('cursor',dateLabel(t)+' TDB')
 show('elapsed','+'+((t-trial.start)/3600).toFixed(2)+' h')
 $('seek').value=t-trial.start
 show('run',trial.running?'Pause':'Play')
}
function toggleTrial(){
 if(trial.time>=trial.end)trial.time=trial.start
 trial.running=!trial.running;dirty=true
}
function trialControls(){
 $('take').onclick=beginTrial
 $('toggleEdit').onclick=()=>{$('scene').dataset.edit=String($('scene').dataset.edit!=='true')}
 $('departure').oninput=()=>{$('departure').value=Math.round(+$('departure').value);$('milestone').value='';updateEpoch()}
 $('milestone').onchange=()=>{
  if($('milestone').value!==''){$('departure').value=$('milestone').value;updateEpoch()}
 }
 $('now').onclick=()=>{$('departure').value=replayEpoch(trial.bookmark.flight.i);$('milestone').value='';updateEpoch()}
 $('zero').onclick=()=>{$('tangent').value=$('normal').value=$('outward').value='0';updateEpoch()}
 for(const k of ['hours','tangent','normal','outward'])$(k).oninput=updateEpoch
 $('fly').onclick=()=>runTrial(+$('departure').value)
 $('seek').oninput=e=>{
  trial.time=clamp(trial.start+Number(e.target.value),trial.start,trial.end)
  trial.running=false;dirty=true
 }
 $('origin').onchange=()=>{focus=+$('origin').value;fitTrial()}
 $('run').onclick=toggleTrial
 $('fit').onclick=fitTrial
}
