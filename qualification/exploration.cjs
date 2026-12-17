const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict'),url=require('node:url')
const [pw,binary,page,out]=process.argv.slice(2)
;(async()=>{
 fs.mkdirSync(out)
 const b=await require(pw).chromium.launch({executablePath:binary,headless:true})
 try{
  const q=await b.newPage({viewport:{width:1200,height:760}}),errors=[],external=[]
  q.on('pageerror',e=>errors.push(e.message))
  q.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,450))})
  await q.route('**/*',r=>{if(r.request().url().startsWith('file:'))return r.continue();external.push(r.request().resourceType());return r.abort()})
  await q.goto(url.pathToFileURL(page).href)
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
  const travel=async name=>{
   await q.getByRole('button',{name,exact:true}).click()
   await q.waitForFunction(n=>!journey&&D.names[focus]===n&&atlas===0,name)
  }
  const record={device,html:crypto.createHash('sha256').update(fs.readFileSync(page)).digest('hex'),flights:[]}
  function save(){fs.writeFileSync(out+'/checks.json',JSON.stringify(record,null,2))}
  await travel('Earth')
  await click('approach')
  await q.waitForFunction(()=>zoom===goal&&camera.low>.95)
  await shot('lowEarth')
  const start=await ev(()=>pitch)
  await q.keyboard.down('w');await q.waitForTimeout(500);await q.keyboard.up('w')
  assert.notEqual(await ev(()=>pitch),start)
  await click('map');await q.waitForFunction(()=>!journey&&atlas===1)
  record.mapAligned=await ev(()=>camera.low===0&&camera.ray[8]===1&&markers.some(m=>m.id===3))
  assert(record.mapAligned)
  await click('map');await q.waitForFunction(()=>!journey&&atlas===0&&camera.low>.95)
  await click('approach');await q.waitForFunction(()=>zoom===1)
  await click('eclipse');await click('play')
  await ev(()=>{shadow.phase=0;dirty=true})
  await shot('eclipse')
  await click('eclipse')
  await travel('Moon')
  await click('approach')
  await q.waitForFunction(()=>zoom===goal&&camera.low>.95)
  await shot('lowMoon')
  await click('home')
  assert.equal(await snapshot(),baseline)
  const lens=async()=>{
   await q.waitForFunction(()=>!dirty&&flight.inset)
   return ev(()=>{
    const {x,y,r}=flight.inset
    const sample=off=>ink.getImageData(Math.round(x),Math.round(y+off*r),1,1).data[0]
    return [sample(-.55),sample(.55)]
   })
  }
  for(let i=0;i<4;i++){
   await click('missions')
   await q.locator('#missionList button').nth(i).click()
   await shot('path'+i)
   await click('ride')
   await shot('ride'+i)
   const stats=await ev(()=>{
    const {m,i,dark}=flight
    let maxError=0,matched=0
    for(let j=0;j<m.orbit.length;j++){
     const {r,v}=readTrack(m,j)
     const row=m.orbit[j]
     if(mag(sub(convert(row),r))===0&&mag(sub(convert(row.slice(3)),v))===0)matched++
     if(j&&j<m.orbit.length-1){
      const test=interpolate([m.orbit[j-1],m.orbit[j+1]],.5,240)
      maxError=Math.max(maxError,mag(sub(test.slice(0,3),row.slice(0,3))))
     }
    }
    return {title:m.title,matched,count:m.orbit.length,maxError,dark,i,range:mag(readTrack(m,i).r),stamp:$('trackStamp').value}
   })
   record.flights.push(stats);save()
   assert.equal(stats.matched,stats.count)
   if(stats.dark>=0){
    await click('shadow')
    await shot('solar'+i)
    assert.equal(await ev(()=>instant().eclipse),'Total eclipse')
    stats.full=await lens()
    assert(stats.full.every(red=>red<32))
    await click('shadow')
    await shot('contact'+i)
    assert.equal(await ev(()=>instant().eclipse),'Partial eclipse')
    stats.partial=await lens()
    assert(stats.partial[0]>220&&stats.partial[1]<32)
   }
   if(i===0){
    await ev(()=>{$('scrub').value=18.5;$('scrub').dispatchEvent(new Event('input'))})
    assert(await ev(()=>instant().gap))
   }
   await click('closest');await click('replay')
   await q.waitForFunction(()=>flight.i>flight.m.nearest+1)
   await click('replay');await click('return')
   assert.equal(await snapshot(),baseline)
  }
  await click('experiment')
  await q.locator('#target').selectOption('3')
  await q.locator('#impulse').press('End')
  const impulse=await ev(()=>{
   $('apply').click();pause(true)
   const before=sim.velRaw.slice()
   advance(8)
   const position=sim.bodies[3]
   sim.reset();const initial=sim.velRaw.slice();sim.advance(8)
   return {changed:before.map((v,i)=>v!==initial[i]?i:-1).filter(i=>i>=0),delta:mag(sub(before.slice(12,15),initial.slice(12,15)))*D.au/86400,km:mag(sub(position,sim.bodies[3]))*D.au}
  })
  record.impulse=impulse;save()
  assert(impulse.changed.every(i=>i>=12&&i<15)&&Math.abs(impulse.delta-5)<.00001&&impulse.km>1000)
  await click('reset')
  assert.equal(await snapshot(),baseline)
  await q.setViewportSize({width:393,height:852})
  await click('missions')
  for(const i of [0,2,3]){
   await q.locator('#missionList button').nth(i).click()
   if(!i)await shot('mobile')
   await click('shadow')
   await q.waitForFunction(()=>!dirty&&flight.solar)
   assert((await lens()).every(red=>red<32))
   await click('shadow')
   await shot('mobileContact'+i)
   const [bright,dark]=await lens()
   assert(bright>220&&dark<32)
   await click('return')
   if(i!==3)await click('missions')
  }
  assert.deepEqual(errors,[]);assert.deepEqual(external,[])
  assert.equal(await ev(()=>gl.getError()),0)
  record.interaction='PASS';save();console.log(record)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
