const $=id=>document.getElementById(id)
const space=$('space'),ink=$('lines').getContext('2d'),gl=space.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:true})
const TAU=2*Math.PI,N=D.names.length,sub=(a,b)=>a.map((v,i)=>v-b[i]),mag=a=>Math.hypot(...a)
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),unit=a=>a.map(v=>v/(mag(a)||1))
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b))
const vert=`#version 300 es
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(2.*p-1.,0,1);}`
function program(fragment){
 const p=gl.createProgram()
 for(const [stage,text] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,fragment]]){
  const shader=gl.createShader(stage)
  gl.shaderSource(shader,text);gl.compileShader(shader)
  if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
  gl.attachShader(p,shader)
 }
 gl.linkProgram(p)
 if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p))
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
  for(const k of ['accel','kick','drift'])this.programs[k]=program(D.kernels[k])
  this.reset()
 }
 reset(){
  if(this.banks)Object.values(this.banks).forEach(a=>a.forEach(tex=>gl.deleteTexture(tex)))
  this.banks={}
  for(const key of ['bodies','vel','acc'])this.banks[key]=[texture(D[key]?new Float32Array(D[key].flat()):null),texture(null)]
  this.mass=1;this.steps=0
  this.pass('accel');this.read()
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
  gl.drawArrays(gl.TRIANGLES,0,3);dest.reverse()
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
   gl.readPixels(0,0,N,1,gl.RGBA,gl.FLOAT,a)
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
let W,H,dpr,markers=[],dirty=true,transition=0
const colors=['#ffc262','#b8a797','#f1bc78','#5cb5f6','#dd7650','linear-gradient(#875949,#efc99e 32%,#a86745 43%,#ebd1b2 52%,#b57762 66%,#e7c4a7)','#e9c692','#95e2e2','#497bef','#b6b7c1']
const sizes=[32,15,22,23,18,32,26,24,23,14]
const types=['G-type star','Rocky planet','Cloud-covered planet','Ocean planet','Rocky planet','Gas giant','Gas giant','Ice giant','Ice giant','Earth’s natural satellite']
const tilt=[0,.08,.14,.4,.28,.10,-.30,.77,.25,.08]
const show=(el,txt)=>{if($(el).textContent!==txt)$(el).textContent=txt}
function updateInfo(){
 const id=focus,ref=id===9?3:0
 show('name',map?'Solar System':D.names[id])
 show('type',map?'Orbital view':id===0?'Central star':id===9?'Satellite  /  01':'Planet  /  0'+id)
 show('class',map?'1 star · 8 planets · 1 moon':types[id])
 $('details').querySelector('dl').hidden=map
 $('name').style.fontSize=map?'clamp(24px,3.1vw,48px)':''
 show('distanceLabel',id===9?'Distance to Earth':id===0?'Reference frame':'Distance to Sun')
 show('velocityLabel',id===0?'Barycentric speed':'Orbital speed')
 const dist=mag(sub(sim.bodies[id],sim.bodies[ref]))
 const speed=mag(id?sub(sim.vel[id],sim.vel[ref]):sim.vel[0])*D.au/86400
 $('range').innerHTML=id===0?'Barycentric':id===9?Math.round(dist*D.au).toLocaleString('en-US')+' <span>km</span>':dist.toFixed(3)+' <span>AU</span>'
 $('velocity').innerHTML=speed.toFixed(2)+' <span>km/s</span>'
 $('radius').innerHTML=D.radii[id].toLocaleString('en-US')+' <span>km</span>'
 show('experiment',sim.mass===1?'Solar mass':'Sun '+sim.mass.toFixed(2)+'×')
 show('clock','Elapsed   '+(sim.steps*D.dt).toLocaleString('en-US',{minimumFractionDigits:2})+' days')
 show('scale',map?'Compressed distances · initial orbits':'Local view · '+zoom.toFixed(2)+'×')
 show('map',map?'Return to '+D.names[focus]:'System map')
 show('play',playing?'Pause':'Play')
}
function choose(id,overview=false){
 focus=id;map=overview;zoom=1;pitch=map?.96:.15
 const r=sub(sim.bodies[id],sim.bodies[0])
 yaw=map?-.41:id?Math.atan2(-r[0],r[1])-.72:.55
 transition=performance.now()
 for(const [i,el] of [...$('worlds').children].entries())el.setAttribute('aria-pressed',String(i===focus&&!map))
 $('worlds').children[id].scrollIntoView({block:'nearest',inline:'center'})
 dirty=true
}
function resize(){
 dpr=Math.min(1.75,devicePixelRatio,Math.sqrt(2700000/(innerWidth*innerHeight)))
 W=space.width=$('lines').width=Math.round(innerWidth*dpr)
 H=space.height=$('lines').height=Math.round(innerHeight*dpr)
 dirty=true
}
const convert=p=>[p[0],p[2],-p[1]]
function draw(now){
 updateInfo()
 const mobile=innerWidth<=660
 const fade=1-Math.pow(1-clamp((now-transition)/530,0,1),3)
 dirty=fade<1
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H)
 gl.disable(gl.BLEND);gl.disable(gl.SCISSOR_TEST);gl.useProgram(sky)
 gl.uniform2f(loc(sky,'size'),W,H);gl.uniform2f(loc(sky,'look'),yaw*.19,pitch*.26)
 gl.drawArrays(gl.TRIANGLES,0,3)
 const C=Math.cos(yaw),S=Math.sin(yaw),c=Math.cos(pitch),s=Math.sin(pitch)
 const right=[C,0,-S],up=[-s*S,c,-s*C],eye=[c*S,s,c*C]
 const view=r=>[dot(r,right),dot(r,up),dot(r,eye)]
 const cx=W*(mobile?.5:map?.56:.605),cy=H*(mobile?.49:.545)
 const base=Math.min(W*(mobile?.462:.37),H*(mobile?.276:.321))
 function projection(r){
  const length=mag(r),v=view(convert(r))
  const k=base*zoom*(.76+.24*fade)*Math.pow(length/30,.44)/(length||1)
  return [cx+v[0]*k,cy+v[1]*k,v[2]*k]
 }
 ink.clearRect(0,0,W,H)
 markers=[]
 if(map){
  for(let i=1;i<=8;i++){
   ink.beginPath()
   for(const p of D.paths[i]){const [x,y]=projection(p);ink.lineTo(x,H-y)}
   ink.lineWidth=dpr*(i===focus?1.45:.85)
   ink.strokeStyle=i===focus?'#f3cc8ba8':'#b5c8df51';ink.stroke()
  }
 }
 gl.useProgram(body);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,land);gl.uniform1i(loc(body,'land'),0)
 gl.enable(gl.SCISSOR_TEST)
 for(let id=0;id<N;id++){
  if(map?id===9:id!==focus)continue
  const r=sub(sim.bodies[id],sim.bodies[0])
  const [x,y,z]=map?projection(r):[cx,cy,0]
  const radius=map?(id===0?14:Math.max(4,sizes[id]*.26))*dpr*Math.sqrt(zoom):
   Math.min(base*(id===6?.77:.99),W*(id===6?(mobile?.19:.146):.39))*zoom*(.48+.52*fade)
  markers.push({id,x,y,z,radius,r})
 }
 markers.sort((a,b)=>a.z-b.z)
 for(const {id,x,y,radius,r} of markers){
  const extent=Math.ceil(radius*(id===6?2.33:id===0?4:1.35))+2
  gl.scissor(Math.floor(x-extent),Math.floor(y-extent),extent*2+2,extent*2+2)
  const sun=view(convert(unit(r).map(x=>-x)))
  gl.uniform3fv(loc(body,'pole'),unit([tilt[id],1,id===6?.33:.08]))
  gl.uniformMatrix3fv(loc(body,'toWorld'),false,[...right,...up,...eye])
  gl.uniform2f(loc(body,'center'),x,y);gl.uniform1i(loc(body,'id'),id)
  gl.uniform1f(loc(body,'angle'),(sim.steps*D.dt*.18+(id===3?.28:id*.7))%TAU)
  gl.uniform1f(loc(body,'radius'),radius);gl.uniform3fv(loc(body,'light'),sun)
  gl.drawArrays(gl.TRIANGLES,0,3)
 }
 gl.disable(gl.SCISSOR_TEST);gl.disable(gl.BLEND)
 if(map){
  const used=[]
  ink.font=(12*dpr)+'px Segoe UI, sans-serif';ink.lineWidth=3*dpr;ink.strokeStyle='#030917'
  for(const {x,y,id,radius} of markers){
   let a=x+radius+6*dpr,b=H-y+4*dpr
   const name=D.names[id],width=ink.measureText(name).width
   if(a+width>W-4)a=x-radius-width-5*dpr
   while(used.some(v=>Math.abs(v[1]-b)<16*dpr&&a<v[0]+v[2]+6&&a+width+6>v[0]))b-=16*dpr
   used.push([a,b,width])
   ink.strokeText(name,a,b);ink.fillStyle=id===focus?'#ffda9e':'#e2ebf3';ink.fillText(name,a,b)
  }
 }
}
function pause(on){playing=!on;clock=0;dirty=true}
function change(factor){zoom=clamp(zoom*factor,.28,map?11:4);dirty=true}
const pointers=new Map()
let drag,dist=0
function controls(){
 D.names.forEach((name,i)=>{
  const b=document.createElement('button')
  b.innerHTML='<span class="face '+name.toLowerCase()+'"><i style="--r:'+sizes[i]+'px;--c:'+colors[i]+'"></i></span>'+name
  b.onclick=()=>choose(i);$('worlds').append(b)
 })
 $('mass').oninput=()=>show('readout',Number($('mass').value).toFixed(2)+' ×')
 $('experiment').onclick=()=>{$('mass').value=sim.mass;$('mass').oninput();$('lab').showModal()}
 $('cancel').onclick=()=>$('lab').close()
 $('apply').onclick=()=>{
  sim.setMass(Number($('mass').value));$('lab').close();choose(focus,true)
  $('speed').value=8;pause(false)
 }
 $('map').onclick=()=>choose(focus,!map)
 $('play').onclick=()=>pause(playing)
 $('step').onclick=()=>{pause(true);sim.advance(1)}
 $('reset').onclick=()=>{sim.reset();$('speed').value=1;pause(true);choose(focus,map)}
 $('plus').onclick=()=>change(1.3);$('minus').onclick=()=>change(1/1.3)
 $('home').onclick=()=>choose(focus,map)
 $('about').onclick=()=>$('guide').showModal();$('close').onclick=()=>$('guide').close()
 space.onwheel=e=>{e.preventDefault();change(Math.exp(-e.deltaY*.0013))}
 space.onpointerdown=e=>{
  space.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY])
  drag=[e.clientX,e.clientY,yaw,pitch];dist=0
 }
 space.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return
  pointers.set(e.pointerId,[e.clientX,e.clientY])
  if(pointers.size===2){
   const [a,b]=pointers.values(),m=mag(sub(a,b))
   if(dist>0)change(m/dist)
   dist=m;drag=null
  }else if(drag){yaw=drag[2]-(e.clientX-drag[0])*.006;pitch=clamp(drag[3]+(e.clientY-drag[1])*.006,-1.42,1.42);dirty=true}
 }
 space.onpointerup=e=>{
  pointers.delete(e.pointerId)
  if(map&&drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<6){
   const a=markers.map(p=>[Math.hypot(e.clientX*dpr-p.x,H-e.clientY*dpr-p.y),p.id]).sort((a,b)=>a[0]-b[0])[0]
   if(a&&a[0]<21*dpr)choose(a[1])
  }
  drag=null
 }
 space.onpointercancel=e=>{pointers.delete(e.pointerId);drag=null}
 addEventListener('resize',resize)
 addEventListener('keydown',e=>{
  if($('lab').open||$('guide').open||e.target.tagName==='SELECT')return
  if(e.code==='Space'){e.preventDefault();pause(playing)}
  if(e.code==='KeyM')choose(focus,!map)
  if(e.code==='ArrowRight'||e.code==='ArrowLeft')choose((N+focus+(e.code==='ArrowRight'?1:-1))%N)
 })
}
function fail(e){pause(true);$('fail').hidden=false;textError(e)}
function textError(e){show('fail','Relativity could not start. '+e.message);console.error(e)}
function frame(now){
 try{
  const elapsed=last?Math.min(.16,(now-last)/1000):0;last=now
  if(playing&&!document.hidden&&!$('guide').open&&!$('lab').open){
   clock+=elapsed*Number($('speed').value)/D.dt
   const n=Math.floor(clock+1e-8)
   if(n>0){sim.advance(n);clock-=n;dirty=true}
  }
  if(dirty)draw(now)
  requestAnimationFrame(frame)
 }catch(e){fail(e)}
}
try{
 sim=new Gravity()
 sky=program(D.sky);body=program(D.body.replace('__MATERIAL__',D.kernels.sample))
 land=geography()
 show('code',D.source)
 show('renderer','VisiLang compiles gravity and material functions to GLSL. A WebGL 2 adapter runs the three physics kernels as floating-point texture passes. JavaScript handles camera, timing and display. Compiler '+D.build.revision.slice(0,10)+'.')
 controls();resize();choose(6);draw(performance.now())
 document.body.dataset.ready='yes';requestAnimationFrame(frame)
}catch(e){fail(e)}
