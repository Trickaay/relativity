const $=id=>document.getElementById(id)
const space=$('space'),ink=$('lines').getContext('2d'),gl=space.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:true})
const TAU=2*Math.PI,N=D.names.length,sub=(a,b)=>a.map((v,i)=>v-b[i]),mag=a=>Math.hypot(...a)
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),unit=a=>a.map(v=>v/(mag(a)||1))
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b))
const vert=D.vertex
function program(fragment,key,vertex=vert){
 const p=gl.createProgram()
 for(const [stage,text] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
  const shader=gl.createShader(stage)
  gl.shaderSource(shader,text);gl.compileShader(shader)
  if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
  gl.attachShader(p,shader)
 }
 gl.linkProgram(p)
 if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p))
 linked(key,p)
 return p
}
const loc=(p,k)=>gl.getUniformLocation(p,k)
function texture(data){
 const tex=gl.createTexture()
 gl.bindTexture(gl.TEXTURE_2D,tex)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST)
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,N,1,0,gl.RGBA,gl.FLOAT,data)
 return tex
}
class Gravity{
 constructor(){
  if(!gl||!gl.getExtension('EXT_color_buffer_float'))throw Error('Enable WebGL 2 and floating-point colour buffers in a hardware-accelerated browser.')
  this.fbo=gl.createFramebuffer()
  this.programs={}
  for(const k of ['accel','kick','drift'])this.programs[k]=program(D.kernels[k],k)
  this.reset()
 }
 reset(){
  if(this.banks)Object.values(this.banks).forEach(a=>a.forEach(tex=>gl.deleteTexture(tex)))
  this.banks={}
  for(const key of ['bodies','vel','acc'])this.banks[key]=[texture(D[key]?new Float32Array(D[key].flat()):null),texture(null)]
  this.mass=1;this.steps=0
  this.pass('accel');this.read()
 }
 kickPlanet(id,v){
  if(!v)return
  const p=new Float32Array(this.velRaw),dir=unit(sub(this.vel[id],this.vel[0]))
  for(let i=0;i<3;i++)p[4*id+i]+=dir[i]*v*86400/D.au
  gl.bindTexture(gl.TEXTURE_2D,this.banks.vel[0])
  gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,N,1,gl.RGBA,gl.FLOAT,p)
  this.read()
 }
 setMass(m){
  const p=new Float32Array(this.bodiesRaw)
  p[3]=m
  gl.bindTexture(gl.TEXTURE_2D,this.banks.bodies[0])
  gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,N,1,gl.RGBA,gl.FLOAT,p)
  this.mass=m;this.pass('accel');this.read()
 }
 target(tex){
  gl.bindFramebuffer(gl.FRAMEBUFFER,this.fbo)
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0)
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Floating point target unavailable')
 }
 pass(key){
  const p=this.programs[key],dest=this.banks[{accel:'acc',kick:'vel',drift:'bodies'}[key]]
  gl.useProgram(p);gl.viewport(0,0,N,1);gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST)
  this.target(dest[1])
  Object.keys(this.banks).forEach((k,i)=>{
   gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,this.banks[k][0]);gl.uniform1i(loc(p,k),i)
  })
  gl.uniform1i(loc(p,'n'),N);gl.uniform1f(loc(p,'dt'),D.dt*(key==='kick'?.5:1))
  gl.uniform1f(loc(p,'g'),D.g);gl.uniform1f(loc(p,'eps2'),D.eps2)
  triangle(key);dest.reverse()
 }
 advance(n){
  for(let i=0;i<n;i++){
   for(const k of ['kick','drift','accel','kick'])this.pass(k)
   this.steps++
  }
  this.read()
 }
 read(){
  for(const name of ['bodies','vel','acc']){
   this.target(this.banks[name][0])
   const a=new Float32Array(4*N)
   diag.readbacks++;gl.readPixels(0,0,N,1,gl.RGBA,gl.FLOAT,a)
   this[name]=Array.from({length:N},(_,i)=>Array.from(a.slice(i*4,i*4+3)))
   this[name+'Raw']=Array.from(a)
   if(!a.every(Number.isFinite))throw Error('Nonfinite state')
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER,null)
  if(gl.getError())throw Error('GPU state readback failed')
 }
}
function geography(){
 const raw=Uint8Array.from(atob(D.land),x=>x.charCodeAt(0)),cuts=new Uint32Array(raw.buffer)
 const arr=new Uint8Array(3072*1536)
 for(let i=0;i<cuts.length;i+=2)arr.fill(255,cuts[i],cuts[i+1])
 const tex=gl.createTexture()
 gl.bindTexture(gl.TEXTURE_2D,tex)
 gl.texImage2D(gl.TEXTURE_2D,0,gl.R8,3072,1536,0,gl.RED,gl.UNSIGNED_BYTE,arr)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
 gl.generateMipmap(gl.TEXTURE_2D)
 return tex
}
let sim,sky,body,land,focus=6,map=false,yaw=0,pitch=.14,zoom=1,playing=true,last=0,clock=0
let W,H,dpr,markers=[],dirty=true
const colors=['#ffc262','#b8a797','#f1bc78','#5cb5f6','#dd7650','linear-gradient(#875949,#efc99e 32%,#a86745 43%,#ebd1b2 52%,#b57762 66%,#e7c4a7)','#e9c692','#95e2e2','#497bef','#b6b7c1']
const sizes=[32,15,22,23,18,32,26,24,23,14]
const types=['G-type star','Rocky planet','Cloud-covered planet','Ocean planet','Rocky planet','Gas giant','Gas giant','Ice giant','Ice giant','Earth’s natural satellite']
const tilt=[0,.08,.14,.4,.28,.10,-.30,.77,.25,.08]
const show=(el,txt)=>{if($(el).textContent!==txt)$(el).textContent=txt}
const convert=p=>[p[0],p[2],-p[1]]
const scale=(p,k)=>p.map(v=>v*k),add=(a,b)=>a.map((v,i)=>v+b[i])
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const mix=(x,y,t)=>x+(y-x)*t
function smooth(t){t=clamp(t,0,1);return t*t*(3-2*t)}
const canLand=id=>[1,3,4,9].includes(id)
const heights=[0,0,15.9,8.5,11,27,60,27,19,0]
const identity=[1,0,0,0,1,0,0,0,1]
const keys=new Set()
let atlas=0,journey=null,flight=null,saved=null,experiment=null,shadow=null
let camera=null,heading=0,aim=0,goal=1,mapZoom=1,airOn=true
function resize(){
 dpr=Math.min(1.75,devicePixelRatio,Math.sqrt(1800000/(innerWidth*innerHeight)))
 W=space.width=$('lines').width=Math.round(innerWidth*dpr)
 H=space.height=$('lines').height=Math.round(innerHeight*dpr)
 if(!flight){
  const m=metrics(focus),limit=m.home/m.floor
  zoom=Math.min(zoom,limit);goal=Math.min(goal,limit)
 }
 dirty=true
}
function metrics(id){
 const mobile=innerWidth<=660
 const f=H*.98
 const base=Math.min(W*(mobile?.462:.37),H*(mobile?.276:.321))
 const radius=Math.min(base*(id===6?.64:.99),W*(id===6?(mobile?.163:.129):.39))
 const home=Math.hypot(1,f/radius)-1
 const floor=canLand(id)?.00023:id===0?.35:.0017
 return {home,floor,f}
}
function faceSun(id,offset=-.72){
 const r=sub(sim.bodies[id],sim.bodies[0])
 yaw=id?Math.atan2(-r[0],r[1])+offset:.55
 pitch=.15
}
function orient(y,b){
 const C=Math.cos(y),S=Math.sin(y),c=Math.cos(b),s=Math.sin(b)
 return [[C,0,-S],[-s*S,c,-s*C],[c*S,s,c*C]]
}
function direction(axis){
 const z=unit(axis),r=unit(cross(Math.abs(z[1])>.995?[0,0,1]:[0,1,0],z))
 return [r,cross(z,r),z]
}
function matrix(axes,v){return axes.map(axis=>dot(axis,v))}
const logMix=(a,b,t)=>Math.exp(mix(Math.log(a),Math.log(b),t))
function choose(id,overview=false,instant=false){
 const old=focus
 shadow=null
 journey=null
 if(!camera||instant){
  focus=id;atlas=overview?1:0;zoom=goal=mapZoom=1;faceSun(id)
  if(overview){yaw=-.41;pitch=.96}
 }else if(id!==old&&!map&&!overview){
  journey={via:true,next:id,start:performance.now(),from:atlas,dest:1,y:yaw,p:pitch,ty:-.41,tp:.96}
 }else if(overview||map||atlas>0){
  focus=id
  const y=yaw,p=pitch
  faceSun(id)
  const ty=overview?-.41:yaw,tp=overview?.96:pitch
  yaw=y;pitch=p
  if(id!==old){zoom=goal=1}
  journey={start:performance.now(),from:atlas,dest:overview?1:0,y,p,ty,tp}
 }else{faceSun(id);goal=1}
 if(instant||atlas===1||!camera)heading=aim=0
 map=overview
 for(const [i,el] of [...$('worlds').children].entries())el.setAttribute('aria-pressed',String(i===id&&!map))
 $('worlds').children[id].scrollIntoView({block:'nearest',inline:'center'})
 dirty=true
}
function motion(now,dt){
 if(journey){
  const j=journey,t=smooth((now-j.start)/800)
  atlas=mix(j.from,j.dest,t)
  yaw=j.y+Math.atan2(Math.sin(j.ty-j.y),Math.cos(j.ty-j.y))*t
  pitch=mix(j.p,j.tp,t)
  if(t===1){
   journey=null
   if(j.via){map=true;choose(j.next)}
  }
  dirty=true
 }
 if(Math.abs(Math.log(zoom/goal))>1e-6){
  zoom=logMix(zoom,goal,1-Math.exp(-dt*5))
  if(Math.abs(Math.log(zoom/goal))<.0003)zoom=goal
  dirty=true
 }
 if(keys.size&&!flight&&!map&&!journey){
  const m=metrics(focus),dh=Math.min(.65,Math.max(.00055,m.home/zoom))*dt
  const a=Number(keys.has('KeyW'))-Number(keys.has('KeyS'))
  const b=Number(keys.has('KeyD'))-Number(keys.has('KeyA'))
  yaw+=dh*(b*Math.cos(heading)+a*Math.sin(heading))/Math.max(.14,Math.cos(pitch))
  pitch=clamp(pitch+dh*(a*Math.cos(heading)-b*Math.sin(heading)),-1.55,1.55)
  dirty=true
 }
}
function change(factor){
 if(journey||flight?.ride)return
 if(map)mapZoom=clamp(mapZoom*factor,.28,11)
 else if(flight)flight.zoom=clamp(flight.zoom*factor,.36,6)
 else{
  const {home,floor}=metrics(focus)
  goal=clamp(goal*factor,.15,home/floor)
 }
 dirty=true
}
function descend(){
 if(journey)return
 const {home,floor}=metrics(focus)
 goal=goal>5?1:home/floor
 dirty=true
}
// State interpolation uses TDB seconds and stored position and velocity.
function interpolate(rows,index,dt){
 const i=Math.min(Math.floor(index),rows.length-2),a=rows[i],b=rows[i+1],t=index-i
 if(t===0||t===1)return rows[i+t].slice()
 const r=[],v=[]
 for(let k=0;k<3;k++){
  const p=a[k],q=b[k],u=a[k+3]*dt,w=b[k+3]*dt
  const B=3*(q-p)-2*u-w,C=2*(p-q)+u+w
  r.push(p+t*(u+t*(B+t*C)))
  v.push((u+t*(2*B+3*t*C))/dt)
 }
 return r.concat(v)
}
function readTrack(m,i){
 const gap=m.id===9&&i>18&&i<19
 const j=gap?18:i
 const state=interpolate(m.orbit,j,120),r=convert(state.slice(0,3)),v=convert(state.slice(3))
 const star=convert(interpolate(m.sun,j/15,1800).slice(0,3))
 const d=sub(star,r),angle=Math.acos(clamp(dot(unit(d),unit(scale(r,-1))),-1,1))
 const a=Math.asin(D.radii[0]/mag(d)),b=Math.asin(D.radii[m.id]/mag(r))
 const eclipse=angle>=a+b?'Clear sunlight':angle<=b-a?'Total eclipse':'Partial eclipse'
 return {r,v,star,gap,eclipse,margin:b-angle,angularSun:a,angularBody:b,separation:angle}
}
function startMission(m){
 if(!flight)saved={playing,focus,map,atlas,yaw,pitch,heading,aim,shadow,zoom,goal,mapZoom,clock,journey,
  progress:journey?performance.now()-journey.start:0}
 pause(true);keys.clear();map=false;atlas=0;journey=null;shadow=null
 focus=m.id;heading=aim=0
 flight={m,i:m.nearest,ride:false,solar:false,zoom:1,running:false}
 flight.dark=m.orbit.findIndex((v,j)=>readTrack(m,j).eclipse==='Total eclipse')
 $('take').hidden=m.id!==9
 $('shadow').hidden=flight.dark<0
 if(flight.dark>0){
  let lo=0,hi=flight.dark
  for(let k=0;k<32;k++){
   const mid=(lo+hi)*.5
   if(readTrack(m,mid).margin>0)hi=mid
   else lo=mid
  }
  flight.halfLight=hi
 }
 $('scrub').max=m.orbit.length-1
 trackAngle()
 $('library').close();dirty=true
}
function trackAngle(){
 const {m,i}=flight,{r,star}=readTrack(m,i)
 const side=unit(cross(unit(r),unit(convert(m.orbit[Math.min(m.orbit.length-1,Math.floor(i)+5)].slice(0,3)))))
 const normal=scale(side,dot(side,star)>0?1:-1)
 const view=unit(add(add(scale(normal,1.45),unit(star)),scale(unit(r),.35)))
 yaw=Math.atan2(view[0],view[2]);pitch=Math.asin(view[1])
}
function endMission(){
 const s=saved;flight=saved=null
 ;({playing,focus,map,atlas,yaw,pitch,heading,aim,shadow,zoom,goal,mapZoom,clock,journey}=s)
 if(journey)journey.start=performance.now()-s.progress
 dirty=true
}
function replay(i,solar=false){
 flight.i=i;flight.running=false;flight.solar=solar
 if(solar)flight.ride=true
 dirty=true
}
function eclipseDemo(){
 pause(true)
 const id=focus===9?9:3
 if(shadow){shadow=null;dirty=true;return}
 choose(id,false,true)
 const source=convert(sub(sim.bodies[0],sim.bodies[id]))
 yaw=Math.atan2(source[0],source[2]);pitch=Math.asin(source[1]/mag(source))
 shadow={phase:0,running:true};dirty=true
}
function instant(){return trial?trialInstant():flight?readTrack(flight.m,flight.i):null}
function lighting(id,axes,state){
 const R=D.radii[id]
 const sun=state?state.star:scale(convert(sub(sim.bodies[0],sim.bodies[id])),D.au)
 const other=id===3?9:id===9?3:0
 let occ=other&&!flight?scale(convert(sub(sim.bodies[other],sim.bodies[id])),D.au):[0,0,0]
 if(other&&shadow){
  const [across,,axis]=direction(sun)
  occ=add(scale(axis,359000),scale(across,Math.sin(shadow.phase)*10500))
 }
 return {star:scale(matrix(axes,sun),1/R),blocker:scale(matrix(axes,occ),1/R),blockRadius:other&&!flight?D.radii[other]/R:0}
}
function paintBody({id,x,y,dist,f,axes,lights,ang,ray,opacityScale=1}){
  const R=D.radii[id]
  const uniforms={focal:f,opacityScale,angle:(ang*.18+(id===3?.28:id*.7))%TAU,
    auScale:R/D.au,solarRadius:D.radii[0]/R,air:airOn?heights[id]/R:0,
    relief:canLand(id)&&!flight?.ride ? .00019*smooth((.047-(dist-1))/.041):0,
    blockRadius:lights.blockRadius}
  for(const [name,val] of Object.entries(uniforms))gl.uniform1f(loc(body,name),val)
  for(const [name,v] of Object.entries({star:lights.star,blocker:lights.blocker,
   observer:[0,0,dist],pole:unit([tilt[id],1,id===6?.33:.08])}))gl.uniform3fv(loc(body,name),v)
  gl.uniformMatrix3fv(loc(body,'toWorld'),false,axes.flat())
  gl.uniformMatrix3fv(loc(body,'rayFrame'),false,ray)
  gl.uniform2f(loc(body,'center'),x,y);gl.uniform1i(loc(body,'id'),id)
  triangle('body')
}
function draw(now){
 if(demo)return renderGallery()
 if(pilot)return renderFlight()
 const state=instant(),mobile=innerWidth<=660
 let axes=orient(yaw,pitch)
 if(flight?.ride){
  const z=unit(state.r),x=unit(cross(state.star,z))
  axes=[x,cross(z,x),z]
 }
 const [right,up,eye]=axes,view=r=>matrix(axes,convert(r))
 const m=metrics(focus)
 const comparison=trial?trialView():null
 const cx=comparison?.x??W*(mobile?.5:mix(.605,.56,atlas)),cy=comparison?.y??H*(mobile?.49:.545)
 const base=Math.min(W*(mobile?.462:.37),H*(mobile?.276:.321))
 function projection(r){
  const length=mag(r),v=view(r)
  const k=base*mapZoom*Math.pow(length/30,.44)/(length||1)
  return [cx+v[0]*k,cy+v[1]*k,v[2]*k]
 }
 const chart=flight&&!flight.ride
 const f=trial?comparison.f:chart?H*4:flight?.solar?H*1.75:m.f
 const markerSize=id=>(id===0?14:Math.max(4,sizes[id]*.26))*dpr*Math.sqrt(mapZoom)
 const mapAltitude=id=>Math.hypot(1,f/markerSize(id))-1
 const h=trial?comparison.h:flight?.ride?mag(state.r)/D.radii[focus]-1:chart?
  Math.hypot(1,f/(base*(focus===9?.195:.65)*flight.zoom))-1:logMix(m.home/zoom,mapAltitude(focus),atlas)
 const low=flight||focus===0?0:smooth(Math.log(.95/h)/4)
 const look=flight?.ride?Math.max(0,Math.asin(1/(1+h))-.19):low*(Math.asin(1/(1+h))-.126+aim)
 const A=Math.sin(look),B=Math.cos(look),C=Math.cos(heading*low),S=Math.sin(heading*low)
 let ray=[C,-S,0,S*B,C*B,A,-S*A,-C*A,B]
 if(flight?.solar)ray=direction(scale(matrix(axes,sub(state.star,state.r)),-1)).flat()
 const ox=mix(cx,W*.5,low),oy=mix(cy,H*.52,low)
 camera={h,low,axes,ray,x:ox,y:oy,f}
 dirty=false
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H)
 gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST);gl.useProgram(sky)
 gl.uniform1i(loc(sky,'travel'),0);gl.uniform2f(loc(sky,'size'),W,H);gl.uniform2f(loc(sky,'look'),yaw*.19+heading*low*.27,pitch*.26+look*.29)
 triangle('sky')
 ink.clearRect(0,0,W,H);markers=[]
 if(atlas>0){
  ink.save();ink.globalAlpha=atlas
  function path(points,col,width){
   ink.beginPath()
   for(const p of points){const [x,y]=projection(p);ink.lineTo(x,H-y)}
   ink.lineWidth=width*dpr;ink.strokeStyle=col;ink.stroke()
  }
  for(let i=1;i<=8;i++)path(D.paths[i],i===focus?'#f3cc8ba8':'#b5c8df51',i===focus?1.45:.85)
  if(experiment)path(experiment.trail,'#ffc578',2.1)
  ink.restore()
 }
 gl.useProgram(body);gl.uniform1i(loc(body,'travel'),0);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,land);gl.uniform1i(loc(body,'land'),0)
 gl.enable(gl.SCISSOR_TEST)
 for(let id=0;id<N;id++){
  if(id!==focus&&(atlas===0||id===9))continue
  const r=sub(sim.bodies[id],sim.bodies[0])
  const [x,y,z]=projection(r)
  const dist=1+(id===focus?h:mapAltitude(id))
  const radius=f/Math.sqrt(dist*dist-1)
  markers.push({id,x:id===focus?mix(ox,x,atlas):x,y:id===focus?mix(oy,y,atlas):y,z,radius,dist})
 }
 markers.sort((a,b)=>a.z-b.z)
 for(const {id,x,y,radius,dist} of markers){
  const R=D.radii[id],near=id===focus&&low>0
  const lights=lighting(id,axes,state)
  const full=near||!!flight||dist<3
  if(full)gl.scissor(0,0,W,H)
  else{
   const e=Math.ceil(radius*(id===6?3.6:id===0?5:1.35))+2
   gl.scissor(Math.floor(x-e),Math.floor(y-e),2*e+2,2*e+2)
  }
  const ang=trial?trial.time/86400:flight?flight.i*120/86400:sim.steps*D.dt
  paintBody({id,x,y,dist,f,axes,lights,ang,ray:id===focus?ray:identity,opacityScale:id===focus?1:atlas})
 }
 gl.disable(gl.SCISSOR_TEST);gl.disable(gl.BLEND)
 if(atlas>.4){
  const used=[]
  ink.save();ink.globalAlpha=smooth((atlas-.4)/.6)
  ink.font=(12*dpr)+'px Segoe UI, sans-serif';ink.lineWidth=3*dpr;ink.strokeStyle='#030917'
  for(const {x,y,id,radius} of markers){
   let a=x+radius+6*dpr,b=H-y+4*dpr
   const name=D.names[id],width=ink.measureText(name).width
   if(a+width>W-4)a=x-radius-width-5*dpr
   while(used.some(v=>Math.abs(v[1]-b)<16*dpr&&a<v[0]+v[2]+6&&a+width+6>v[0]))b-=16*dpr
   used.push([a,b,width])
   ink.strokeText(name,a,b);ink.fillStyle=id===focus?'#ffda9e':'#e2ebf3';ink.fillText(name,a,b)
  }
  ink.restore()
 }
 if(trial){chartTrial();return}
 if(chart)drawPath(state)
 if(flight?.solar)drawSolarDetail(state)
 updateInfo(state)
}
// A magnified angular diagram remains legible when the Sun is subpixel.
function drawSolarDetail(s){
 const mobile=innerWidth<=660
 const r=(mobile?22:34)*dpr
 const x=W-(mobile?58:115)*dpr,y=(mobile?213:148)*dpr
 const circle=(a,b,r)=>{ink.beginPath();ink.arc(a,b,r,0,TAU)}
 ink.save();ink.translate(x,y)
 ink.fillStyle='#040d1bf2';ink.strokeStyle='#8091ac8a';ink.lineWidth=dpr
 circle(0,0,r*1.48);ink.fill();ink.stroke()
 ink.fillStyle='#ffdf9e'
 circle(0,0,r);ink.fill()
 ink.save();ink.clip()
 if(s.separation<s.angularSun+s.angularBody){
  ink.fillStyle='#07111e'
  circle(0,r*s.separation/s.angularSun,r*s.angularBody/s.angularSun);ink.fill()
 }
 ink.restore()
 ink.strokeStyle='#f9d69c92';circle(0,0,r);ink.stroke()
 ink.font=(mobile?10:11)*dpr+'px Consolas, monospace';ink.fillStyle='#ffe8c2'
 ink.textAlign='center';ink.fillText('SOLAR DISC',0,r*1.48+16*dpr)
 ink.restore()
 flight.inset={x,y,r}
}
function drawPath(state){
 const {x,y,axes,f,h}=camera,{m,i}=flight
 const R=D.radii[m.id]
 function project(p){
  const r=scale(matrix(axes,p),1/R),v=sub(r,[0,0,h+1])
  const step=clamp(-(h+1)*v[2]/dot(v,v),0,1)
  if(v[2]>=0||mag(add([0,0,h+1],scale(v,step)))<1)return null
  return [x-r[0]*f/v[2],H-y+r[1]*f/v[2]]
 }
 ink.save();ink.lineWidth=1.6*dpr;ink.setLineDash([])
 let last
 for(const [j,row] of m.orbit.entries()){
  const p=project(convert(row))
  if(p&&last&&!(m.id===9&&j===19)){
   ink.beginPath();ink.moveTo(...last);ink.lineTo(...p)
   ink.strokeStyle=j<=i?'#ffd18d':'#91d6f7a6';ink.stroke()
  }
  last=p
 }
 const p=project(state.r)
 flight.marker=p
 if(p){
  ink.translate(...p);ink.scale(dpr,dpr)
  ink.fillStyle='#ffdeac';ink.strokeStyle='#ffd294';ink.lineWidth=1.4
  ink.shadowColor='#ffb364';ink.shadowBlur=9
  ink.beginPath();ink.arc(0,0,4,0,TAU);ink.fill()
  ink.beginPath();ink.arc(0,0,9,0,TAU);ink.stroke()
  ink.font='600 13px Segoe UI, sans-serif';ink.shadowBlur=3;ink.shadowColor='black'
  ink.fillText(m.title,14,-10)
 }
 ink.restore()
}
function updateInfo(state){
 const id=focus,ref=id===9?3:0,low=camera.low>.6&&!map
 $('scene').dataset.low=String(low);$('scene').dataset.flight=String(!!flight)
 for(const name of ['map','experiment','worlds'])$(name).hidden=!!flight
 $('tray').querySelector('footer').hidden=!!flight
 for(const name of ['transport','return','trackStatus'])$(name).hidden=!flight
 $('demos').disabled=!!journey
 $('board').disabled=!!journey||map||!!shadow
 $('board').title=map?'Select a world first':shadow?'Exit eclipse first':'Enter six-axis camera'
 $('actions').hidden=!!flight||map||focus===0
 $('eclipse').hidden=id!==3&&id!==9
 $('approach').hidden=!!shadow
 $('approach').disabled=!!journey
 $('eclipse').disabled=!!journey
 $('details').querySelector('dl').hidden=map
 $('name').style.fontSize=map?'clamp(24px,3.1vw,48px)':''
 show('name',flight?flight.m.title:map?'Solar System':D.names[id])
 show('type',flight?'JPL Horizons  /  Replay':map?'Orbital view':shadow?'Eclipse  /  Model':id===0?'Central star':id===9?'Satellite  /  01':'Planet  /  0'+id)
 show('class',flight?D.names[id]+' encounter':map?'1 star · 8 planets · 1 moon':shadow?'Controlled alignment':types[id])
 show('radiusLabel',flight?'Body radius':'Radius')
 show('distanceLabel',flight?'Centre distance':id===9?'Distance to Earth':id===0?'Reference frame':'Distance to Sun')
 show('velocityLabel',flight?'Relative speed':id===0?'Barycentric speed':'Orbital speed')
 const dist=flight?mag(state.r):mag(sub(sim.bodies[id],sim.bodies[ref]))
 const speed=flight?mag(state.v):mag(id?sub(sim.vel[id],sim.vel[ref]):sim.vel[0])*D.au/86400
 show('range',id===0?'Barycentric':flight||id===9?Math.round(flight?dist:dist*D.au).toLocaleString('en-US')+' km':dist.toFixed(3)+' AU')
 show('velocity',speed.toFixed(2)+' km/s')
 show('radius',D.radii[id].toLocaleString('en-US')+' km')
 show('approach',goal>5?'Orbit':canLand(id)?'Descend':'Cloud tops')
 show('eclipse',shadow?'Exit eclipse':'Eclipse')
 show('experiment',sim.mass===1?'Gravity lab':'Sun '+sim.mass.toFixed(2)+'×')
 show('clock','Elapsed   '+(sim.steps*D.dt).toLocaleString('en-US',{minimumFractionDigits:2})+' days')
 const height=(camera.h*D.radii[id]).toLocaleString('en-US',{maximumFractionDigits:2})
 show('spaceLow',low?height+' km\n'+(canLand(id)?'above datum':'above clouds'):'')
 show('scale',map?'Compressed distances · initial orbits':'Altitude  '+height+' km')
 show('map',map?'Return to '+D.names[focus]:'System map')
 show('play',shadow?shadow.running?'Pause':'Play':playing?'Pause':'Play')
 show('step',shadow?'Step':'+6 h')
 $('speed').disabled=!!shadow
 show('hint',flight?'':shadow?'Moving alignment  ·  Gravity clock paused':map?'Select a planet to approach':low?'WASD to travel   ·   Drag to look around   ·   Scroll to climb':'Drag to orbit   ·   Scroll to zoom   ·   Select a world to travel')
 if(flight){
  const {m,i,ride,solar,running}=flight
  $('scrub').value=i
  const stamp=new Date(Date.parse(m.start.replace(' ','T')+':00Z')+i*120000).toISOString()
  show('trackStamp',stamp.slice(0,10)+' '+stamp.slice(11,19)+' TDB')
  show('trackStatus',state.gap?'Trajectory join · position held':state.eclipse+(!ride&&!flight.marker?' · Behind limb':solar?' · Sun view':''))
  show('shadow',solar&&i===flight.dark?'Half light':'Eclipse')
  show('ride',ride?'Show path':'Ride along')
  show('replay',running?'Pause':'Play')
 }
}
function pause(on){playing=!on;clock=0;dirty=true}
const pointers=new Map()
let drag,dist=0
function controls(){
 trialControls();debugControls();pilotControls();galleryControls()
 D.names.forEach((name,i)=>{
  const b=document.createElement('button')
  b.innerHTML='<span class="face '+name.toLowerCase()+'"><i style="--r:'+sizes[i]+'px;--c:'+colors[i]+'"></i></span>'+name
  b.onclick=()=>choose(i);$('worlds').append(b)
  if(i>0&&i<9)$('target').add(new Option(name,i))
 })
 D.encounters.forEach(m=>{
  const b=document.createElement('button')
  b.innerHTML='<span><b>'+m.title+'</b><em>'+D.names[m.id]+' · '+((m.orbit.length-1)/30)+' hours</em></span><span>'+m.start.slice(0,10)+'  ›</span>'
  b.onclick=()=>startMission(m);$('missionList').append(b)
 })
 $('missions').onclick=()=>$('library').showModal()
 $('dismiss').onclick=()=>$('library').close()
 $('return').onclick=()=>trial?returnToTrack():endMission()
 $('ride').onclick=()=>{flight.ride=!flight.ride;flight.solar=false;dirty=true}
 $('scrub').oninput=e=>{flight.i=+e.target.value;flight.running=false;dirty=true}
 $('closest').onclick=()=>replay(flight.m.nearest)
 $('shadow').onclick=()=>replay(flight.solar&&flight.i===flight.dark?flight.halfLight:flight.dark,true)
 $('replay').onclick=()=>{
  if(flight.i===flight.m.orbit.length-1)flight.i=0
  flight.running=!flight.running;dirty=true
 }
 $('eclipse').onclick=eclipseDemo
 $('approach').onclick=()=>{pause(true);descend()}
 $('mass').oninput=()=>show('readout',Number($('mass').value).toFixed(2)+' ×')
 $('impulse').oninput=()=>show('kickValue',Number($('impulse').value).toFixed(1)+' km/s')
 $('experiment').onclick=()=>{
  $('mass').value=sim.mass;$('mass').oninput()
  $('impulse').value=0;$('impulse').oninput()
  $('target').value=focus&&focus<9?focus:3;$('lab').showModal()
 }
 $('cancel').onclick=()=>$('lab').close()
 $('apply').onclick=()=>{
  const id=+$('target').value
  sim.setMass(Number($('mass').value));sim.kickPlanet(id,+$('impulse').value)
  experiment={id,trail:[sub(sim.bodies[id],sim.bodies[0])]}
  $('lab').close();choose(id,true)
  $('speed').value=8;pause(false)
 }
 $('map').onclick=()=>choose(focus,!map)
 $('play').onclick=()=>{if(shadow){shadow.running=!shadow.running;dirty=true}else pause(playing)}
 $('step').onclick=()=>{
  if(shadow){shadow.running=false;shadow.phase+=.05;dirty=true}
  else{pause(true);advance(1)}
 }
 $('reset').onclick=()=>{sim.reset();experiment=null;$('speed').value=1;pause(true);choose(focus,map,true)}
 $('plus').onclick=()=>change(1.65);$('minus').onclick=()=>change(1/1.65)
 $('home').onclick=()=>{
  if(flight){flight.ride=flight.solar=false;flight.zoom=1;trackAngle();dirty=true}
  else choose(focus,map,true)
 }
 $('about').onclick=()=>$('guide').showModal();$('close').onclick=()=>$('guide').close()
 space.onwheel=e=>{e.preventDefault();if(demo)return galleryZoom(e.deltaY);if(pilot)return setPower(-Math.sign(e.deltaY)*.25);change(Math.exp(clamp(-e.deltaY*.0023,-1,1)))}
 space.onpointerdown=e=>{
  if(document.activeElement!==document.body)document.activeElement.blur()
  space.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY])
  drag=[e.clientX,e.clientY,yaw,pitch,heading,aim];dist=0
 }
 space.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return
  const [x,y]=pointers.get(e.pointerId)
  pointers.set(e.pointerId,[e.clientX,e.clientY])
  if(demo)return galleryDrag(e.clientX-x,e.clientY-y)
  if(pilot)return steer((e.clientX-x)*.004,(y-e.clientY)*.004,0)
  if(pointers.size===2){
   const [a,b]=pointers.values(),m=mag(sub(a,b))
   if(dist>0)change(m/dist)
   dist=m;drag=null
  }else if(drag&&!journey&&!flight?.ride){
   const dx=(e.clientX-drag[0])*.006,dy=(e.clientY-drag[1])*.006
   if(camera.low>.6&&!map){heading=drag[4]-dx;aim=clamp(drag[5]+dy,-1.18,.65)}
   else{yaw=drag[2]-dx;pitch=clamp(drag[3]+dy,-1.55,1.55)}
   dirty=true
  }
 }
 space.onpointerup=e=>{
  pointers.delete(e.pointerId)
  if(!demo&&!pilot&&map&&!journey&&drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<6){
   const a=markers.map(p=>[Math.hypot(e.clientX*dpr-p.x,H-e.clientY*dpr-p.y),p.id]).sort((a,b)=>a[0]-b[0])[0]
   if(a&&a[0]<21*dpr)choose(a[1])
  }
  drag=null
 }
 space.onpointercancel=e=>{pointers.delete(e.pointerId);drag=null}
 addEventListener('resize',resize)
 addEventListener('blur',releaseInput)
 document.addEventListener('visibilitychange',()=>{last=0;releaseInput()})
 addEventListener('keyup',e=>keys.delete(e.code))
 addEventListener('keydown',e=>{
  if(modal())return
  if(e.code==='F2'||(e.code==='Escape'&&!$('diag').hidden)){e.preventDefault();if(!e.repeat)toggleDiag();return}
  if(e.code==='Escape'&&demo)return closeGallery()
  if(e.code==='Escape'&&pilot)return disembark()
  if(e.target.matches('select,input')||e.ctrlKey||e.metaKey||e.altKey)return
  if(demo)return galleryKey(e)
  if(pilot)return flyKey(e)
  if(trial){if(e.code==='Escape')returnToTrack();if(e.code==='Space'){e.preventDefault();toggleTrial()}return}
  if(e.code==='Space'){e.preventDefault();$(flight?'replay':'play').click()}
  if(flight){if(e.code==='Escape')endMission();return}
  if(e.code==='KeyM')choose(focus,!map)
  if(['KeyW','KeyA','KeyS','KeyD'].includes(e.code))keys.add(e.code)
  if(e.code==='ArrowRight'||e.code==='ArrowLeft')choose((N+focus+(e.code==='ArrowRight'?1:-1))%N)
 })
}
function advance(n){
 sim.advance(n)
 if(experiment){
  experiment.trail.push(sub(sim.bodies[experiment.id],sim.bodies[0]))
  if(experiment.trail.length>1024)experiment.trail.shift()
 }
}
function modal(){return $('showroom').open||$('guide').open||$('lab').open||$('library').open}
function fail(e){pause(true);$('fail').hidden=false;textError(e)}
function textError(e){show('fail','Relativity could not start. '+e.message);console.error(e)}
function frame(now){
 try{
  const elapsed=last?Math.min(.16,(now-last)/1000):0;last=now
  if(!document.hidden&&!modal()){
   if(demo)galleryTime(elapsed)
   else if(pilot)fly(elapsed)
   else{
   motion(now,elapsed)
   if(trial?.running){
    trial.time=Math.min(trial.end,trial.time+elapsed*(trial.end-trial.start)/22)
    if(trial.time===trial.end)trial.running=false
    dirty=true
   }else if(flight?.running){
    const lastIndex=flight.m.orbit.length-1
    flight.i=Math.min(lastIndex,flight.i+elapsed*lastIndex/65)
    if(flight.i===lastIndex)flight.running=false
    dirty=true
   }else if(shadow?.running){
    shadow.phase+=elapsed*.24;dirty=true
   }else if(playing&&!flight&&!shadow){
    clock+=elapsed*Number($('speed').value)/D.dt
    const n=Math.floor(clock+1e-8)
    if(n>0){advance(n);clock-=n;dirty=true}
   }
   }
  }
  if(dirty)draw(now)
  if(!$('diag').hidden&&now-diag.lastUpdate>250){refreshPanel();diag.lastUpdate=now}
  requestAnimationFrame(frame)
 }catch(e){fail(e)}
}
try{
 space.addEventListener('webglcontextlost',()=>{releaseInput();$('fail').hidden=false;show('fail','The browser lost its graphics context. Reload to restart Relativity.')})
 sim=new Gravity()
 sky=program(D.sky,'sky');body=program(D.body.replace('__MATERIAL__',D.kernels.sample),'body')
 land=geography()
 show('code',D.source)
 show('renderer','VisiLang compiles gravity and material functions to GLSL. A WebGL 2 adapter runs the three physics kernels as floating-point texture passes. JavaScript handles camera, timing and display. Compiler '+D.build.revision.slice(0,10)+'.')
 controls();resize();choose(6);draw(performance.now())
 document.body.dataset.ready='yes';requestAnimationFrame(frame)
}catch(e){fail(e)}
