const atlasModes=[["Seeded rules", "Five species pull and push with a seeded interaction matrix.", 2688, 125, 7.3, 0.56, 0.44],
 ["Particle Lenia rotor", "A density gradient sculpts the cloud. Angular drift turns it.", 852, 220, 10.0, 0.83, 0.35],
 ["Primordial cells", "Each agent turns according to the neighbours on its left and right.", 3200, 330, 6.8, 0.78, 0.46],
 ["Swarmalators", "Phase steers attraction. Proximity changes phase. Colour tracks phase.", 1600, 110, 9.0, 0.68, 0.31],
 ["Gas to crystal", "Thermal motion increases from left to right across a molecular lattice.", 3025, 160, 7.0, 1.0, 0.43],
 ["River", "Six islands redirect a current. Long trails reveal the shear.", 2130, 50, 5.6, 0.74, 0.078],
 ["Territories", "Three colonies mark a shared field and turn away from rival scents.", 4096, 145, 5.8, 0.51, 0.13],
 ["Spiral waves", "Three populations compete cyclically on a periodic reaction grid.", 16384, 840, 7.3, 0.74, 0.0],
 ["Evolving rules", "The 25 directed interactions mutate every 48 ticks.", 2688, 155, 7.6, 0.74, 0.26],
 ["3D membranes", "Local attraction shapes two rippling shells. Drag to orbit.", 4800, 88, 8.1, 0.81, 0.57]]
let demo=null
function galleryProgram(name){
 if(!diag.links[name])program(D.gallery[name],name,name==='sprites'?D.spriteVertex:vert)
 const p=diag.links[name].p;gl.useProgram(p);return p
}
// Repeatable browser initial conditions. Preserve the native model sizes and distributions.
function seedAtlas(mode,seed){
 const n=atlasModes[mode][2],size=128*Math.ceil(n/128)*4
 const p=new Float32Array(size),v=new Float32Array(size),a=new Float32Array(size)
 function random(){
  seed=(Math.imul(seed,1664525)+1013904223)>>>0
  return (seed+.5)/4294967296
 }
 const normal=()=>Math.sqrt(-2*Math.log(random()))*Math.cos(TAU*random())
 const centers=Array.from({length:18},()=>[random(),random()])
 const wrap=t=>t-Math.floor(t)
 for(let i=0;i<n;i++){
  const j=i*4
  p.set([random(),random(),0,0],j)
  if(mode===0||mode===8){
   if(i<25)a.set([i%6===0?.35:1.65*random()-.78,1.48,8.45,0],j)
   p[j+3]=i%5
   if(!mode){p[j]*=100;p[j+1]*=100;p[j+2]=50}
  }
  if(mode===1){
   const r=5+10*random(),b=(i%6)*Math.PI/3+r*.078
   p[j]=r*Math.cos(b)+normal()*1.15;p[j+1]=r*Math.sin(b)+normal()*1.15
  }
  if(mode===2)v[j+3]=random()*TAU
  if(mode===3){
   const b=random()*TAU,r=.24+1.12*random()
   p[j]=r*Math.cos(b);p[j+1]=r*Math.sin(b);v[j+3]=b+normal()*.43
  }
  if(mode===4){
   const y=Math.floor(i/55),x=(i%55+.5*(y%2))/55
   p[j]=wrap(x+normal()*.036*x**3);p[j+1]=wrap(y/55+normal()*.04*x**3)
  }
  if(mode===5)p[j+1]=p[j+1]*.92+.04
  if(mode===6){
   p.set(centers[i%18].map(q=>wrap(q+normal()*.084)),j)
   p[j+3]=i%3;v[j+3]=random()*TAU
  }
  if(mode===7){
   const x=(i%128+.5)/128,y=(Math.floor(i/128)+.5)/128
   p[j]=x+.003*(random()-.5);p[j+1]=y+.003*(random()-.5)
   const b=[[.28,.36],[.72,.33],[.42,.78],[.83,.81]].reduce((s,[u,w],k)=>s+(-1)**k*Math.atan2(y-w,x-u),random()*.18)
   const z=[0,1,2].map(k=>.24+.185*Math.cos(b+k*TAU/3))
   v.set(z,j);p[j+3]=z.indexOf(Math.max(...z))
  }
  if(mode===9){
   const shell=Number(i%3===0)
   p.set(scale(unit([normal(),normal(),normal()]),.93-.32*shell),j);p[j+3]=shell
  }
 }
 return [p,v,a]
}
function createImage(w,h,data,fp=true){
 const tex=gl.createTexture()
 gl.bindTexture(gl.TEXTURE_2D,tex)
 for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,k,gl.NEAREST)
 for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE)
 gl.texImage2D(gl.TEXTURE_2D,0,fp?gl.RGBA32F:gl.RGBA8,w,h,0,gl.RGBA,fp?gl.FLOAT:gl.UNSIGNED_BYTE,data)
 return tex
}
function galleryBuffer(textures){
 const f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f)
 gl.drawBuffers(textures.map((tex,i)=>{
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+i,gl.TEXTURE_2D,tex,0)
  return gl.COLOR_ATTACHMENT0+i
 }))
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Particle framebuffer incomplete')
 gl.bindFramebuffer(gl.FRAMEBUFFER,null)
 return f
}
function freeGallery(){
 if(!demo)return
 gl.bindFramebuffer(gl.FRAMEBUFFER,null)
 for(const b of demo.banks){
  gl.deleteFramebuffer(b.fbo);b.images.forEach(tex=>gl.deleteTexture(tex))
 }
 if(demo.image){gl.deleteFramebuffer(demo.fbo);gl.deleteTexture(demo.image)}
 demo=null
}
function openGallery(mode,seed=44){
 releaseInput();freeGallery()
 const disk=mode===-1,key=disk?'disk':mode===0?'particle3d':mode===1?'lenia':'dynamics'
 demo={mode,key,banks:[],seed,tick:0,playing:true,time:0,x:0,y:.19,reset:true,paint:true}
 try{
  galleryProgram(key)
  if(!disk){
   galleryProgram('sprites');galleryProgram('develop')
   demo.n=atlasModes[mode][2];demo.height=Math.ceil(demo.n/128)
   const rows=seedAtlas(mode,seed)
   for(let i=0;i<2;i++){
    const images=rows.map(a=>createImage(128,demo.height,i?null:a))
    demo.banks.push({images,fbo:galleryBuffer(images)})
   }
  }
 }catch(e){
  closeGallery();$('showroom').close();$('fail').hidden=false
  show('fail','Demo unavailable. '+e.message);return
 }
 $('showroom').close();$('scene').dataset.demo='true'
 $('resumeView').hidden=$('exhibit').hidden=false
 $('variant').value=mode;$('magnify').value=1
 $('spectrum').hidden=!disk;$('reseed').hidden=disk;$('trail').hidden=disk||mode===7
 $('trail').setAttribute('aria-pressed','true')
 show('anim','Pause')
 show('series',disk?'Relativity   /   Light study':'Particle Atlas   /   '+String(mode+1).padStart(2,'0'))
 show('description',disk?'An illustrated accretion disk. Drag to tilt. The bright arc approximates bending light.':atlasModes[mode][1])
 if(!$('diag').hidden)selectStage(key)
 last=0;dirty=true
}
function closeGallery(){
 freeGallery();releaseInput();$('scene').dataset.demo='false'
 $('exhibit').hidden=$('resumeView').hidden=true
 $('demos').focus({preventScroll:true})
 if(!$('diag').hidden)selectStage('body')
 last=0;dirty=true
}
function bindImages(p,bank){
 for(const [i,tex] of bank.images.entries()){
  gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex)
  gl.uniform1i(loc(p,['points','speed','fieldBank'][i]),i)
 }
}
function galleryStep(){
 const d=demo
 if(d.mode!==-1){
  const p=galleryProgram(d.key)
  gl.disable(gl.SCISSOR_TEST);gl.disable(gl.BLEND)
  gl.bindFramebuffer(gl.FRAMEBUFFER,d.banks[1].fbo)
  gl.viewport(0,0,128,d.height)
  bindImages(p,d.banks[0])
  for(const name of ['n','tick','mode'])gl.uniform1i(loc(p,name),d[name])
  gl.uniform1ui(loc(p,'seed'),d.seed)
  triangle(d.key)
  d.banks.reverse()
  gl.bindFramebuffer(gl.FRAMEBUFFER,null)
 }
 d.tick++;dirty=true;d.paint=true
}
function galleryTime(elapsed){
 if(!demo.playing)return
 demo.time+=elapsed
 const interval=1/(demo.mode===-1?60:30)
 if(demo.time>=interval){demo.time%=interval;galleryStep()}
}
function renderGallery(){
 const d=demo,zoom=+$('magnify').value
 dirty=false
 ink.clearRect(0,0,W,H)
 gl.disable(gl.SCISSOR_TEST);gl.disable(gl.BLEND)
 if(d.mode===-1){
  skyView()
  const p=galleryProgram('disk')
  gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
  gl.uniform2f(loc(p,'size'),W,H)
  for(const [name,x] of Object.entries({temperature:+$('heat').value,tilt:$('incline').value/100,time:d.tick/60,zoom}))gl.uniform1f(loc(p,name),x)
  triangle('disk');gl.disable(gl.BLEND)
  show('kelvin',$('heat').value+' K')
  show('inclination',Math.round(Math.acos($('incline').value/100)*180/Math.PI)+'°')
  show('timecode','RFR · illustrative light model')
 }else{
  if(d.width!==W||d.screenH!==H){
   if(d.image){gl.deleteTexture(d.image);gl.deleteFramebuffer(d.fbo)}
   d.width=W;d.screenH=H;d.image=createImage(W,H,null,false)
   d.fbo=galleryBuffer([d.image]);d.reset=d.paint=true
  }
  gl.viewport(0,0,W,H)
  if(d.paint){
   const [,,,,r,gain,fade]=atlasModes[d.mode]
   gl.bindFramebuffer(gl.FRAMEBUFFER,d.fbo)
   if(d.reset||!fade||$('trail').getAttribute('aria-pressed')==='false'){
    gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT);d.reset=false
   }else{
    const p=galleryProgram('develop')
    gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,land)
    gl.uniform1f(loc(p,'fade'),fade)
    gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
    triangle('develop')
   }
   const p=galleryProgram('sprites')
   bindImages(p,d.banks[0])
   gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE)
   gl.uniform4f(loc(p,'viewport'),W,H,0,0)
   gl.uniform4f(loc(p,'style'),d.mode,gain,0,r*Math.min(1,Math.sqrt(W/H)))
   gl.uniform4f(loc(p,'camera'),d.y,0,0,zoom*([1,3,9].includes(d.mode)?Math.min(1,W/H):1))
   gl.uniform4f(loc(p,'extra'),d.x,d.tick,0,0)
   gl.drawArraysInstanced(gl.TRIANGLES,0,6,d.n);recordDraw('sprites')
   gl.disable(gl.BLEND);d.paint=false
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER,null)
  const p=galleryProgram('develop')
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,d.image)
  gl.uniform1i(loc(p,'imageBank'),0);gl.uniform2f(loc(p,'size'),W,H);gl.uniform1f(loc(p,'fade'),0)
  triangle('develop')
  show('timecode',d.n.toLocaleString('en-US')+' sites · seed '+d.seed+' · tick '+d.tick)
 }
 show('factor',zoom.toFixed(2)+'×')
}
function repaint(){demo.reset=demo.paint=dirty=true}
function galleryZoom(delta){$('magnify').value=+$('magnify').value*Math.exp(-delta*.001);repaint()}
function galleryDrag(x,y){
 if(demo.mode===9){demo.x+=x*.009;demo.y+=y*.009;repaint()}
 if(demo.mode===-1){$('incline').value=+$('incline').value+y*.5;repaint()}
}
function galleryKey(e){
 if(e.code==='Space'){e.preventDefault();if(!e.repeat)$('anim').click()}
 if(e.code==='Period')$('tick').click()
 if(e.code==='KeyR')$('restart').click()
 if(e.code==='ArrowLeft'||e.code==='ArrowRight')openGallery((demo.mode+1+(e.code==='ArrowLeft'?10:1))%11-1)
}
function galleryControls(){
 $('demos').onclick=()=>{releaseInput();$('showroom').showModal()}
 $('closeRoom').onclick=()=>$('showroom').close()
 $('openDisk').onclick=()=>openGallery(-1);$('openAtlas').onclick=()=>openGallery(3)
 $('resumeView').onclick=closeGallery
 $('variant').add(new Option('Black hole',-1))
 atlasModes.forEach(([s],i)=>$('variant').add(new Option(s,i)))
 $('variant').onchange=e=>{openGallery(+e.target.value);e.target.blur()}
 $('heat').oninput=$('incline').oninput=$('magnify').oninput=repaint
 $('anim').onclick=()=>{demo.playing=!demo.playing;show('anim',demo.playing?'Pause':'Play')}
 $('tick').onclick=()=>{demo.playing=false;show('anim','Play');galleryStep()}
 $('restart').onclick=()=>openGallery(demo.mode,demo.seed)
 $('reseed').onclick=()=>openGallery(demo.mode,(demo.seed+1)>>>0)
 $('trail').onclick=e=>{e.target.setAttribute('aria-pressed',String(e.target.getAttribute('aria-pressed')!=='true'));repaint()}
}
