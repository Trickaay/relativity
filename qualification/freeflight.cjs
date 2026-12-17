const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict'),url=require('node:url')
const [pw,binary,page,out]=process.argv.slice(2)
;(async()=>{
 fs.mkdirSync(out)
 const pages=process.argv.includes('--pages')
 const http=require('node:http')
 const server=http.createServer((req,res)=>{
  if(req.url!=='/relativity/'){res.writeHead(404);res.end();return}
  res.writeHead(200,{'Content-Type':'text/html; charset=UTF-8'});res.end(fs.readFileSync(page))
 })
 if(pages)await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
 const address=pages?'http://127.0.0.1:'+server.address().port+'/relativity/':url.pathToFileURL(page).href
 const b=await require(pw).chromium.launch({executablePath:binary,headless:true})
 try{
  const q=await b.newPage({viewport:{width:1360,height:860}}),errors=[],external=[]
  q.on('pageerror',e=>errors.push(e.message))
  q.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,450))})
  await q.route('**/*',r=>{if(r.request().url()===address)return r.continue();external.push(r.request().resourceType());return r.abort()})
  await q.goto(address)
  await q.waitForFunction(()=>document.body.dataset.ready==='yes'||!document.getElementById('fail').hidden)
  if(!await q.locator('#fail').isHidden())throw Error(await q.locator('#fail').innerText())
  const click=id=>q.locator('#'+id).click({timeout:5500})
  const shot=async name=>{await q.waitForTimeout(750);await q.screenshot({path:out+'/'+name+'.png'})}
  await click('reset');await shot('saturn')
  const device=await q.evaluate(()=>{
   const ext=gl.getExtension('WEBGL_debug_renderer_info')
   return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)
  })
  const ev=fn=>q.evaluate(fn)
  const snapshot=()=>ev(()=>{sim.read();return JSON.stringify([sim.steps,sim.mass,sim.bodiesRaw,sim.velRaw,sim.accRaw])})
  const baseline=await snapshot()
  const record={html:crypto.createHash('sha256').update(fs.readFileSync(page)).digest('hex'),device,engine:b.version(),projectPath:pages,errors,external}
  function save(){fs.writeFileSync(out+'/flight.json',JSON.stringify(record,null,2))}
  save()
  await click('inspect');await click('checkGPU')
  await q.waitForFunction(()=>identityStatus('accel').includes('match build'))
  await click('expandTrace')
  await q.selectOption('#language','gravity.rfrk')
  await shot('pipeline')
  assert((await q.locator('#shaderText').textContent()).includes('kernel accel'))
  const values=record.probe=await ev(async()=>{
   const hashes={}
   for(const [k,s] of Object.entries(D.trace))hashes[k]=await digestText(s)===D.build.files[k]
   const r=diag.checked,bad=sim.accRaw.slice();bad[27]+=.001
   const rejected=!accelerationCheck({accRaw:bad,bodiesRaw:sim.bodiesRaw}).passed
   const old=D.expected.accel[1]
   D.expected.accel[1]='corrupt'
   const mutation=identityStatus('accel')
   D.expected.accel[1]=old
   return {hashes,peak:r.peak,lanes:r.gpu.length,rejected,mutation}
  })
  save()
  assert(values.peak<=2e-6&&values.lanes===40&&values.rejected&&values.mutation==='Source mismatch'&&Object.values(values.hashes).every(Boolean))
  assert.equal(await snapshot(),baseline)
  await click('expandTrace');await q.keyboard.press('F2')
  await click('board');await click('pads')
  await click('inspect');await shot('flight');await click('hideDiag');await click('pads')
  // Deterministic substeps independent of browser frame timing. The real events follow.
  record.calibration=await ev(()=>{
   const p=pilot,id=p.id
   const relative=()=>sub(p.pos,p.world[id].r)
   const hold=relative();fly(.11)
   const tracking=mag(sub(hold,relative()))
   releaseLock();p.vel=[3,4,0]
   const a=p.pos;fly(.125);const coast=mag(sub(p.pos,add(a,[.375,.5,0])))
   $('power').value=1;arrest();fly(.2);const braking=mag(p.vel)
   fly(.5);const stopped=mag(p.vel)
   const gain=[]
   for(const power of [0,2]){
    $('power').value=power;keys.add('KeyW');p.vel=[0,0,0];fly(.1);gain.push(mag(p.vel));keys.clear()
   }
   const translations=['KeyD','KeyR','KeyS','KeyA','KeyF','KeyW'].map(k=>{
    keys.add(k);p.vel=[0,0,0];fly(.01);keys.clear();return matrix(p.axes,p.vel)
   })
   const rotations=['ArrowLeft','ArrowUp','KeyQ'].map(k=>{
    const axes=p.axes.slice();keys.add(k);fly(.1);keys.clear()
    return p.axes.map((a,i)=>mag(sub(a,axes[i])))
   })
   for(let i=0;i<3000;i++)steer(.005,-.018,.014)
   const [x,y,z]=p.axes
   const orthogonal=Math.max(Math.abs(dot(x,y)),Math.abs(dot(y,z)),Math.abs(dot(x,z)),mag(sub(cross(x,y),z)),...p.axes.map(a=>Math.abs(mag(a)-1)))
   matchTarget(true)
   const offset=relative(),r=mag(offset),v=mag(sub(p.vel,p.world[id].v))
   const mu=D.g*sim.bodiesRaw[4*id+3]*D.au**3/86400**2
   fly(2)
   const orbitError=Math.max(Math.abs(mag(relative())/r-1),Math.abs(v*v*r/mu-1))
   const moved=mag(sub(relative(),offset))
   const center=p.world[id].r,R=D.radii[id]
   const hit=sweep(add(center,[R*5,0,0]),sub(center,[R*5,0,0]),p.world,p.world)
   const end=add(center,[R+600,0,0])
   const curved=sweepThrust(end,end,p.world,p.world,[1250,0,0])
   const miss=sweepThrust(end,end,p.world,p.world,[250,0,0])
   keys.add('KeyW');held.set(1,'KeyR');arrest();fly(.01)
   const heldBrake=p.braking&&!keys.size&&!held.size
   keys.add('KeyA');matchTarget();fly(.01)
   const heldMatch=!!p.lock&&!keys.size
   const before=relative()
   fly(21600)
   const boundary=mag(sub(before,relative()))
   return {tracking,coast,braking,stopped,gain,translations,rotations,orthogonal,orbitError,moved,
    curved:curved?.i,miss:!!miss,heldBrake,heldMatch,surface:hit?.i,heightRatio:mag(hit.offset)/R,boundary,steps:p.gravity.steps}
  })
  save()
  const m=record.calibration
  assert(m.tracking<1e-5&&m.coast<1e-5&&Math.abs(m.braking-3)<1e-9&&m.stopped===0&&m.orthogonal<1e-10)
  assert(Math.abs(m.gain[1]/m.gain[0]-100)<1e-7)
  m.translations.forEach((row,i)=>row.forEach((v,k)=>assert(Math.abs(v-(i%3===k?(i<3?1:-1):0))<1e-8)))
  m.rotations.forEach((row,i)=>row.forEach((v,k)=>assert(k===[1,0,2][i]?v<1e-10:v>.1)))
  assert(m.curved===6&&!m.miss&&m.heldBrake&&m.heldMatch)
  assert(m.orbitError<1e-8&&m.moved>1&&m.surface===6&&m.heightRatio>1.00019&&m.boundary<1e-5&&m.steps===2)
  await click('leave');assert.equal(await snapshot(),baseline)
  await click('board')
  await q.keyboard.down('w');await q.waitForFunction(()=>!pilot.lock&&mag(sub(pilot.vel,pilot.world[6].v))>1)
  await q.keyboard.press('Space');await q.waitForFunction(()=>mag(pilot.vel)===0);await q.keyboard.up('w')
  await q.keyboard.press('m');await q.waitForFunction(()=>!!pilot.lock)
  await q.selectOption('#destination','3')
  record.routes=await ev(()=>{
   const original=pilot
   const routes=[]
   // Every ordered pair at a fixed epoch. The live run below also advances the bodies.
   for(let i=0;i<N;i++)for(let j=0;j<N;j++)if(i!==j){
    pilot={...original,id:j,pos:add(original.world[i].r,scale([0,0,1],D.radii[i]*4)),route:null}
    beginRoute()
    const r=pilot.route,initial=pilot.pos
    let prev=initial,contact=null,jump=0
    const distance=mag(sub(pilot.world[j].r,initial))
    for(let k=0;k<=120;k++){
     const pos=routePoint(pilot,k/120)
     const hit=sweep(prev,pos,pilot.world,pilot.world)
     if(hit)contact=hit.i
     jump=Math.max(jump,mag(sub(pos,prev))/distance)
     prev=pos
    }
    routes.push({from:i,to:j,jump,contact,miss:Math.abs(mag(sub(prev,pilot.world[j].r))/D.radii[j]-(j===6?6:3.65))})
   }
   pilot=original
   return routes
  })
  save()
  assert(record.routes.length===90&&record.routes.every(r=>r.contact===null&&r.miss<1e-5&&r.jump<.12))
  await click('cruise')
  await q.waitForFunction(()=>pilot.route?.time>.3)
  await click('cruise');assert(await ev(()=>!pilot.route&&!!pilot.lock))
  await click('cruise')
  await q.waitForFunction(()=>pilot.route?.time>3)
  const state=()=>ev(()=>JSON.stringify([pilot.seconds,pilot.id,pilot.pos,pilot.vel,pilot.axes,pilot.route,sim.steps]))
  await click('demos');const paused=await state()
  await click('openDisk');await click('anim');await shot('disk')
  const pixels=()=>ev(()=>{
   const rgba=new Uint8Array(W*H*4)
   gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
   let h=0,n=0
   for(let i=0;i<rgba.length;i+=4){
    const x=rgba[i]+rgba[i+1]+rgba[i+2]
    if(x>90)n++
    h=Math.imul(h^x,16777619)
   }
   return {h,n,error:gl.getError()}
  })
  const first=await pixels()
  await q.locator('#heat').press('End')
  await q.waitForFunction(()=>!dirty)
  const hot=await pixels()
  assert(first.h!==hot.h&&hot.n>1000)
  record.disk={first,hot}
  assert.equal(await state(),paused)
  const guided=await ev(async()=>(await evidence()).preview)
  assert(guided.mode==='guided'&&guided.velocityKmS===null)
  await click('resumeView')
  assert(await ev(()=>pilot.route!==null))
  await q.waitForFunction(()=>!pilot.route,{},{timeout:45000})
  await shot('earth')
  record.arrival=await ev(()=>({id:pilot.id,relative:mag(sub(pilot.vel,pilot.world[3].v)),
   radius:mag(sub(pilot.pos,pilot.world[3].r))/D.radii[3],time:pilot.seconds}))
  save()
  assert(record.arrival.id===3&&record.arrival.relative===0&&Math.abs(record.arrival.radius-3.65)<1e-5)
  await click('demos')
  const held=await state()
  await click('openAtlas')
  record.scenes=[]
  for(let i=0;i<10;i++){
   const probe=await q.evaluate(i=>{
    openGallery(i);demo.playing=false;renderGallery()
    function banks(){
     const d=demo,arr=new Float32Array(128*d.height*4)
     gl.bindFramebuffer(gl.FRAMEBUFFER,d.banks[0].fbo)
     let h=0,bad=0
     for(let j=0;j<3;j++){
      gl.readBuffer(gl.COLOR_ATTACHMENT0+j)
      gl.readPixels(0,0,128,d.height,gl.RGBA,gl.FLOAT,arr)
      const bits=new Uint32Array(arr.buffer)
      for(let k=0;k<4*d.n;k++){
       if(!Number.isFinite(arr[k]))bad++
       h=Math.imul(h^bits[k],16777619)
      }
     }
     gl.bindFramebuffer(gl.FRAMEBUFFER,null)
     return {h,bad,error:gl.getError()}
    }
    const initial=banks()
    const run=()=>{for(let j=0;j<5;j++)galleryStep();renderGallery();return banks()}
    const after=run()
    openGallery(i);demo.playing=false
    const repeat=run()
    return {name:atlasModes[i][0],n:demo.n,initial,after,repeat}
   },i)
   const before=await pixels()
   await click('tick');await q.waitForFunction(()=>!dirty)
   const after=await pixels()
   record.scenes.push({...probe,beforeFrame:before,afterFrame:after})
   save()
   assert.deepEqual(probe.after,probe.repeat)
   assert(probe.initial.h!==probe.after.h&&probe.after.bad===0&&probe.after.error===0)
   assert(before.n>100&&after.n>100&&before.h!==after.h&&!before.error&&!after.error)
   if([3,5,7,9].includes(i)){
    await ev(()=>{for(let j=0;j<17;j++){galleryStep();renderGallery()}})
    await shot('atlas'+i)
   }
  }
  assert.equal(await state(),held)
  await click('inspect')
  const download=q.waitForEvent('download')
  await click('exportGPU')
  await (await download).saveAs(out+'/pipeline.json')
  const receipt=JSON.parse(fs.readFileSync(out+'/pipeline.json'))
  assert(Object.values(receipt.programs).every(x=>x.status==='Linked · both sources match build'))
  assert(Object.keys(receipt.programs).length===11&&receipt.gravitySample.passed)
  await click('hideDiag');await click('resumeView');await click('leave')
  assert.equal(await snapshot(),baseline)
  await click('missions');await q.locator('#missionList button').first().click()
  await click('take');await q.waitForFunction(()=>trial&&trial.time&&!dirty)
  await click('inspect')
  record.orion=await ev(async()=>(await evidence()).programs.flight_force)
  assert(record.orion.draws>0&&record.orion.status==='Linked · both sources match build')
  await click('hideDiag');await click('return');await click('return')
  await q.setViewportSize({width:390,height:844})
  await click('board');await click('pads');await shot('mobile')
  const forward=q.locator('#pad button').first(),rect=await forward.boundingBox()
  await q.mouse.move(rect.x+12,rect.y+9);await q.mouse.down()
  await q.waitForFunction(()=>!pilot.lock);await q.mouse.up()
  await click('sync');await click('demos');await click('openAtlas')
  await q.selectOption('#variant','9');await shot('mobile-atlas')
  await click('resumeView');await click('leave')
  assert.equal(await snapshot(),baseline)
  await q.getByRole('button',{name:'Moon',exact:true}).click()
  await q.waitForFunction(()=>focus===9&&!journey)
  await click('approach');await q.waitForFunction(()=>!dirty&&zoom===goal)
  await q.setViewportSize({width:844,height:390})
  await q.waitForFunction(()=>W>H&&!dirty)
  record.rotateHeight=await ev(()=>camera.h)
  assert(record.rotateHeight>=.00023-1e-10)
  assert.deepEqual(errors,[]);assert.deepEqual(external,[])
  assert.equal(await ev(()=>gl.getError()),0)
  record.pass=true;record.isolation=true;save();console.log(record.html)
 }finally{if(pages)server.close();await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
