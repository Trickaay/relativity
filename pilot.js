// A travelling camera in km and seconds. The main sandbox remains bookmarked.
let pilot=null
const held=new Map()
function releaseInput(){
 keys.clear();held.clear();pointers.clear();drag=null
}
function unpack(axes,v){return axes.reduce((sum,axis,i)=>add(sum,scale(axis,v[i])),[0,0,0])}
function blend(a,b,t){return add(scale(a,1-t),scale(b,t))}
function arc(a,b,t){
 const d=clamp(dot(a,b),-1,1)
 if(d>.99999)return unit(blend(a,b,t))
 const v=d<-.999999999?direction(a)[0]:unit(sub(b,scale(a,d)))
 const u=t*Math.acos(d)
 return add(scale(a,Math.cos(u)),scale(v,Math.sin(u)))
}
function sampleWorld(g){
 return g.bodies.map((r,i)=>scale(convert(r),D.au).concat(scale(convert(g.vel[i]),D.au/86400)))
}
function previewBank(){
 const g=Object.create(Gravity.prototype)
 Object.assign(g,{fbo:gl.createFramebuffer(),programs:sim.programs,steps:sim.steps,banks:{}})
 for(const k of ['bodies','vel','acc'])g.banks[k]=[texture(new Float32Array(sim[k+'Raw'])),texture(null)]
 g.advance(1)
 return g
}
function worldTime(dt){
 const p=pilot,seconds=D.dt*86400
 p.seconds+=dt;p.fraction+=dt
 while(p.fraction>=seconds){
  p.from=p.to;p.gravity.advance(1);p.to=sampleWorld(p.gravity);p.fraction-=seconds
 }
 p.world=p.from.map((r,i)=>{
  const row=interpolate([r,p.to[i]],p.fraction/seconds,seconds)
  return {r:row.slice(0,3),v:row.slice(3)}
 })
}
function embark(){
 if(pilot||flight||map||journey||shadow||demo)return
 releaseInput()
 const from=sampleWorld(sim),gravity=previewBank()
 const offset=scale(camera.axes[2],(1+camera.h)*D.radii[focus])
 const axes=[0,3,6].map(i=>unpack(camera.axes,camera.ray.slice(i,i+3)))
 pilot={id:focus,gravity,from,to:sampleWorld(gravity),axes,seconds:0,fraction:0,
  pos:add(from[focus].slice(0,3),offset),vel:from[focus].slice(3),lock:{offset},
  origin:[camera.x/W,camera.y/H],route:null,braking:false}
 worldTime(0)
 $('scene').dataset.pilot='true';$('helm').hidden=$('leave').hidden=false
 $('destination').value=focus;last=0;dirty=true
}
function disembark(){
 releaseInput()
 for(const bank of Object.values(pilot.gravity.banks))bank.forEach(tex=>gl.deleteTexture(tex))
 gl.deleteFramebuffer(pilot.gravity.fbo)
 pilot=null;$('scene').dataset.pilot='false';$('helm').hidden=$('leave').hidden=true
 $('board').focus({preventScroll:true});last=0;dirty=true
}
function setPower(delta=0){
 if(delta)$('power').value=+$('power').value+delta
 show('thrust',formatKm(10**+$('power').value)+' km/s²')
}
const formatKm=x=>x.toLocaleString('en-US',{maximumFractionDigits:Math.abs(x)<1?4:2})
function faceTarget(start=null,t=1){
 const p=pilot,axis=unit(sub(p.pos,p.world[p.id].r))
 const z=start&&t<1?arc(start,axis,t):axis
 const raw=cross(p.axes[1],z),x=mag(raw)<1e-8?direction(z)[0]:unit(raw)
 p.axes=[x,cross(z,x),z]
}
function steer(yaw,pitch,roll){
 const a=pilot.axes
 // Local plane rotations preserve handedness and avoid Euler pole clamps.
 function turn(i,j,t){
  const x=a[i],y=a[j],s=Math.sin(t),c=Math.cos(t)
  a[i]=add(scale(x,c),scale(y,s));a[j]=sub(scale(y,c),scale(x,s))
 }
 turn(0,2,yaw);turn(1,2,pitch);turn(0,1,roll)
 a[2]=unit(a[2]);a[0]=unit(cross(a[1],a[2]));a[1]=cross(a[2],a[0])
 if(pilot.route)pilot.route.look=false
}
function releaseLock(){
 // Guided travel has no physical thrust. Stop the guide without inheriting its warp speed.
 if(pilot.route)pilot.vel=pilot.world[pilot.id].v.slice()
 pilot.lock=null;pilot.braking=false;pilot.route=null;pilot.notice=''
}
function matchTarget(orbit=false){
 releaseInput();releaseLock()
 const p=pilot,b=p.world[p.id],offset=sub(p.pos,b.r),distance=mag(offset)
 p.lock={offset};p.vel=b.v.slice()
 if(orbit&&distance<=D.radii[p.id]*60){
  const mu=D.g*sim.bodiesRaw[p.id*4+3]*D.au**3/86400**2
  p.lock.omega=Math.sqrt(mu/distance**3)
  p.lock.tangent=scale(direction(offset)[0],distance)
  p.lock.time=0
  p.vel=add(b.v,scale(p.lock.tangent,p.lock.omega));faceTarget()
 }
}
function arrest(){releaseInput();releaseLock();pilot.braking=true}
function nearby(p){
 return p.world.map((b,i)=>({i,d:mag(sub(p.pos,b.r))-D.radii[i]})).sort((a,b)=>a.d-b.d)[0].i
}
function beginRoute(){
 const p=pilot
 if(p.route){matchTarget();return}
 releaseInput();releaseLock()
 const source=nearby(p),arm=sub(p.pos,p.world[source].r)
 const end=unit(p.id?sub(p.world[0].r,p.world[p.id].r):[.6,.2,1])
 const finish=unit(add(end,scale(direction(end)[0],.8)))
 p.route={source,arm,finish,start:p.axes[2].slice(),time:0,duration:source===p.id?3:12,look:true}
}
function routePoint(p,t){
 const {source,arm,finish}=p.route,A=p.world[source].r,B=p.world[p.id].r
 const R=D.radii[p.id],stand=R*(p.id===6?6:3.65),dist=mag(arm)
 const swing=(center,a,b,ra,rb,x)=>add(center,scale(arc(a,b,smooth(x)),logMix(ra,rb,smooth(x))))
 if(source===p.id)return swing(B,unit(arm),finish,dist,stand,t)
 const len=mag(sub(B,A)),out=unit(sub(B,A)),back=scale(out,-1)
 const r0=Math.min(.35*len,Math.max(dist,2*D.radii[source])),r1=Math.min(.35*len,stand*2)
 if(t<.2)return swing(A,unit(arm),out,dist,r0,t/.2)
 if(t>.8)return swing(B,back,finish,r1,stand,(t-.8)/.2)
 const f=(t-.2)/.6,u=f**4/(f**4+(1-f)**4)
 return blend(add(A,scale(out,r0)),add(B,scale(back,r1)),u)
}
// Swept segment against moving reference spheres. Keep even a fast camera above relief.
function sweep(a,b,old,current){
 let hit
 for(let i=0;i<N;i++){
  const r=sub(a,old[i].r),v=sub(sub(b,current[i].r),r),R=D.radii[i]*1.000215
  const vv=dot(v,v),toward=-dot(v,r)
  if(vv===0||toward<=0)continue
  const t=toward/vv,closest=add(r,scale(v,t)),h2=R*R-dot(closest,closest)
  if(h2<0)continue
  const first=Math.max(0,t-Math.sqrt(h2/vv))
  if(first<=1&&(!hit||first<hit.t))hit={i,t:first,offset:scale(unit(add(r,scale(v,first))),R*1.000001)}
 }
 return hit
}
// A quadratic arc can enter and leave a body between two exterior endpoints.
// Bound its deviation from each chord by |a| dt²/8, bisect near possible contact.
function sweepThrust(start,end,before,after,bend){
 const gap=mag(bend)
 if(gap<.00001)return sweep(start,end,before,after)
 const near=before.some(({r},i)=>{
  const u=sub(start,r),v=sub(sub(end,after[i].r),u)
  const t=clamp(-dot(u,v)/(dot(v,v)||1),0,1)
  return mag(add(u,scale(v,t)))<=D.radii[i]*1.000215+gap
 })
 if(!near)return null
 const mid=sub(blend(start,end,.5),bend),world=before.map(({r},i)=>({r:blend(r,after[i].r,.5)}))
 const next=scale(bend,.25)
 return sweepThrust(start,mid,before,world,next)||sweepThrust(mid,end,world,after,next)
}
function fly(dt){
 let bend,brakeEnd
 const p=pilot,old=p.world,prev=p.pos
 worldTime(dt)
 const target=p.world[p.id]
 const down=k=>Number(keys.has(k)||[...held.values()].includes(k))
 const local=[down('KeyD')-down('KeyA'),down('KeyR')-down('KeyF'),down('KeyS')-down('KeyW')]
 const angles=[down('ArrowRight')-down('ArrowLeft'),down('ArrowUp')-down('ArrowDown'),down('KeyQ')-down('KeyE')]
 if(angles.some(Boolean))steer(...scale(angles,1.25*dt))
 const thrust=10**+$('power').value
 if(local.some(Boolean))releaseLock()
 if(p.route){
  const r=p.route,t=clamp((r.time+=dt)/r.duration,0,1)
  p.pos=routePoint(p,t)
  if(r.look)faceTarget(r.start,smooth(t/.18))
  if(t>=1)matchTarget()
 }else if(p.lock){
  const l=p.lock
  if(l.omega){
   const a=(l.time+=dt)*l.omega,c=Math.cos(a),s=Math.sin(a)
   p.pos=add(target.r,add(scale(l.offset,c),scale(l.tangent,s)))
   p.vel=add(target.v,scale(sub(scale(l.tangent,c),scale(l.offset,s)),l.omega))
  }else{
   p.pos=add(target.r,l.offset);p.vel=target.v.slice()
  }
 }else if(p.braking){
  const speed=mag(p.vel),d=Math.min(dt,speed/thrust)
  bend=scale(unit(p.vel),-thrust*d*d/8)
  if(d<dt)brakeEnd=old.map(({r},i)=>({r:blend(r,p.world[i].r,d/dt)}))
  p.pos=add(p.pos,scale(unit(p.vel),(speed-.5*thrust*d)*d))
  p.vel=scale(unit(p.vel),Math.max(0,speed-thrust*d))
  if(speed<=thrust*dt){p.braking=false;p.vel=[0,0,0]}
 }else{
  const acc=scale(unpack(p.axes,unit(local)),thrust)
  bend=scale(acc,dt*dt/8)
  p.pos=add(p.pos,add(scale(p.vel,dt),scale(acc,.5*dt*dt)))
  p.vel=add(p.vel,scale(acc,dt))
 }
 const hit=bend?(sweepThrust(prev,p.pos,old,brakeEnd||p.world,bend)||
  (brakeEnd&&sweep(p.pos,p.pos,brakeEnd,p.world))):sweep(prev,p.pos,old,p.world)
 if(hit){
  p.pos=add(p.world[hit.i].r,hit.offset);p.id=hit.i;$('destination').value=hit.i
  matchTarget();p.notice='Surface limit'
 }
 dirty=true
}
function skyView(axes=null,x=W/2,y=H/2,f=H){
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H)
 gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST);gl.useProgram(sky)
 gl.uniform1i(loc(sky,'travel'),+!!axes)
 gl.uniform2f(loc(sky,'size'),W,H);gl.uniform2f(loc(sky,'look'),0,0)
 gl.uniform2f(loc(sky,'center'),x,y);gl.uniform1f(loc(sky,'focal'),f)
 gl.uniformMatrix3fv(loc(sky,'axes'),false,axes?axes.flat():identity)
 triangle('sky')
 ink.clearRect(0,0,W,H)
}
function renderFlight(){
 dirty=false
 const p=pilot,f=H*.98,t=smooth(p.seconds/.65),x=W*mix(p.origin[0],.5,t),y=H*mix(p.origin[1],.5,t)
 skyView(p.axes,x,y,f)
 gl.useProgram(body);gl.uniform1i(loc(body,'travel'),1)
 gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,land);gl.uniform1i(loc(body,'land'),0)
 const views=p.world.map(({r},id)=>{
  const delta=sub(p.pos,r),distance=mag(delta),dist=distance/D.radii[id]
  const [a,b,c]=matrix(p.axes,delta)
  return {id,delta,distance,dist,a,b,c,radius:f/Math.sqrt(dist*dist-1)}
 }).sort((a,b)=>b.distance-a.distance)
 let mark
 const edgeAngle=Math.atan(Math.hypot(Math.max(W-x,x),Math.max(H-y,y))/f)
 gl.enable(gl.SCISSOR_TEST)
 for(const v of views){
  const {id,delta,distance,dist,a,b,c,radius}=v
  if(id===p.id)mark=v
  const extent=id===6?2.6:id===0?6:1.08
  const theta=Math.acos(clamp(c/distance,-1,1)),alpha=Math.asin(Math.min(1,extent/dist))
  if(theta>edgeAngle+alpha&&dist>extent)continue
  if(radius<.55&&id!==0)continue
  if(theta+alpha<1.35&&dist>extent){
   // The maximum slope of tangent rays is bounded by sec²(theta + alpha).
   const size=Math.ceil(f*alpha/Math.cos(theta+alpha)**2)+2
   gl.scissor(Math.floor(x-f*a/c)-size,Math.floor(y-f*b/c)-size,2*size+1,2*size+1)
  }else gl.scissor(0,0,W,H)
  const R=D.radii[id],axes=direction(delta),other=id===3?9:id===9?3:0
  const relative=k=>scale(matrix(axes,sub(p.world[k].r,p.world[id].r)),1/R)
  const lights={star:relative(0),blocker:other?relative(other):[0,0,0],blockRadius:other?D.radii[other]/R:0}
  paintBody({id,x,y,f,axes,lights,ang:sim.steps*D.dt+p.seconds/86400,dist,
   ray:p.axes.flatMap(axis=>matrix(axes,axis))})
 }
 gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST)
 // Bearing marker stays readable at true interplanetary scales.
 const {a,b,c,distance,radius}=mark
 let mx=x-f*a/c,my=H-y+f*b/c
 const off=c<=0||mx<22*dpr||my<85*dpr||mx>W-22*dpr||my>H-120*dpr
 if(off){
  const s=Math.min(W*.43/(Math.abs(a)||1e-20),H*.29/(Math.abs(b)||1e-20))
  mx=W*.5-a*s;my=H*.5+b*s
 }
 ink.save();ink.strokeStyle='#ffda9d';ink.lineWidth=dpr*1.25;ink.fillStyle='#ffda9d'
 ink.font='500 '+(12*dpr)+'px Segoe UI';ink.textAlign=mx>W*.7?'right':'left'
 if(off||radius<35*dpr){
  ink.translate(mx,my);ink.beginPath()
  if(off){
   ink.save();ink.rotate(Math.atan2(b,-a));ink.moveTo(-6*dpr,-5*dpr);ink.lineTo(3*dpr,0);ink.lineTo(-6*dpr,5*dpr);ink.restore()
  }else ink.arc(0,0,Math.max(8*dpr,radius+4*dpr),0,TAU)
  ink.stroke()
  ink.fillText(D.names[p.id],(mx>W*.7?-1:1)*14*dpr,-12*dpr)
 }
 ink.restore()
 const rel=mag(sub(p.vel,p.world[p.id].v))
 const mode=p.route?'Guided travel · '+Math.floor(100*p.route.time/p.route.duration)+'%':p.notice||
  (p.braking?'Braking':p.lock?.omega?'Circular orbit':p.lock?'Velocity matched':'Inertial flight')
 show('navMode',mode)
 show('navDistance',formatKm(distance-D.radii[p.id])+' km above '+D.names[p.id])
 show('navSpeed',p.route?'Accelerated camera path':formatKm(rel)+' km/s relative · '+formatKm(mag(p.vel))+' km/s inertial')
 show('cruise',p.route?'Stop':'Travel')
 $('orbit').disabled=mark.dist>60||!!p.route
 $('orbit').title=mark.dist>60?'Approach within 60 radii':'Follow a circular camera orbit'
}
function flyKey(e){
 const code=e.code
 if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','KeyW','KeyS','KeyD','KeyA','KeyR','KeyF','KeyQ','KeyE'].includes(code)){
  e.preventDefault();if(!e.repeat)keys.add(code);return
 }
 if(e.repeat)return
 if(code==='Space'){e.preventDefault();arrest()}
 if(code==='KeyM')matchTarget()
 if(code==='KeyT')faceTarget()
 if(code==='BracketLeft'||code==='BracketRight')setPower(code==='BracketLeft'?-.25:.25)
}
function pilotControls(){
 D.names.forEach((s,i)=>$('destination').add(new Option(s,i)))
 $('board').onclick=embark;$('leave').onclick=disembark
 $('destination').onchange=e=>{releaseLock();pilot.id=+e.target.value;e.target.blur()}
 $('brake').onclick=arrest;$('sync').onclick=()=>matchTarget();$('orbit').onclick=()=>matchTarget(true)
 $('power').oninput=()=>setPower();$('power').onchange=e=>e.target.blur();setPower()
 $('point').onclick=()=>faceTarget();$('cruise').onclick=beginRoute
 $('pads').onclick=()=>{
  $('manual').hidden=!$('manual').hidden;$('pads').setAttribute('aria-expanded',String(!$('manual').hidden))
 }
 const pad={W:'Ahead',S:'Back',A:'Left',D:'Right',R:'Rise',F:'Fall',Q:'Roll ↶',E:'Roll ↷'}
 for(const [k,title] of Object.entries(pad)){
  const b=document.createElement('button');b.textContent=title+' · '+k
  b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);held.set(e.pointerId,'Key'+k)}
  b.onpointercancel=b.onpointerup=b.onlostpointercapture=e=>held.delete(e.pointerId)
  $('pad').append(b)
 }
}
