const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict'),url=require('node:url')
const [pw,binary,page,out]=process.argv.slice(2)
;(async()=>{
 fs.mkdirSync(out)
 const b=await require(pw).chromium.launch({executablePath:binary,headless:true})
 try{
  const q=await b.newPage({viewport:{width:1440,height:900}}),errors=[],external=[]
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
  const result=await q.evaluate(()=>{
   const raw=()=>[sim.bodiesRaw,sim.velRaw,sim.accRaw],points={prime:raw()}
   for(const [step,k] of [['half','kick'],['drift','drift'],['refresh','accel'],['step1','kick']]){
    sim.pass(k);sim.read();points[step]=raw()
   }
   sim.advance(7);points.step8=raw();sim.advance(56);points.step64=raw()
   sim.reset();return points
  })
  fs.writeFileSync(out+'/states.json',JSON.stringify(result))
  const oracle=JSON.parse(fs.readFileSync(__dirname+'/cpu.json')),err={}
  for(const [n,rows] of Object.entries(oracle)){
   err[n]=rows.map((row,b)=>{
    const a=result[n][b];assert.equal(a.length,40)
    assert(a.every(Number.isFinite))
    const e=Math.max(...a.map((v,k)=>Math.abs(v-row[k])))
    assert(e<=[.00005,.000005,.000002][b])
    if(b<2)assert(a.every((v,k)=>k%4!==3||v===row[k]))
    return e
   })
  }
  fs.writeFileSync(out+'/error.json',JSON.stringify(err))
  const year=await q.evaluate(async()=>{
   const measure=()=>{
    let energy=0
    for(let i=0;i<N;i++){
     const m=sim.bodiesRaw[i*4+3]
     energy+=.5*m*dot(sim.vel[i],sim.vel[i])
     for(let j=0;j<i;j++){
      const d=sub(sim.bodies[i],sim.bodies[j])
      energy-=D.g*m*sim.bodiesRaw[j*4+3]/Math.sqrt(dot(d,d)+D.eps2)
     }
    }
    return {energy,earth:mag(sub(sim.bodies[3],sim.bodies[0])),moon:mag(sub(sim.bodies[9],sim.bodies[3]))}
   }
   const initial=measure(),observations=[]
   for(let i=1;i<=1461;){
    const n=Math.min(24,1462-i);sim.advance(n);i+=n
    observations.push(measure())
    await new Promise(r=>setTimeout(r,0))
   }
   const peak=Math.max(...observations.map(v=>Math.abs(v.energy/initial.energy-1)))
   const frames=sim.steps
   sim.reset()
   return {frames,peak,initial,observations}
  })
  fs.writeFileSync(out+'/year.json',JSON.stringify(year))
  assert(year.frames===1461&&year.peak<.001&&year.observations.every(v=>v.earth>.95&&v.earth<1.05&&v.moon>.002&&v.moon<.0032))
  for(const name of ['Earth','Mars','Jupiter','Moon','Saturn','Venus','Neptune','Uranus','Mercury','Sun']){
   await q.getByRole('button',{name,exact:true}).click()
   await q.waitForFunction(x=>document.querySelector('h1').innerText===x,name,{timeout:5000})
   if(['Earth','Jupiter','Moon'].includes(name))await shot(name)
  }
  await click('map');await shot('map')
  const pt=await q.evaluate(()=>{const a=markers.find(v=>v.id===8);return [a.x/dpr,(H-a.y)/dpr]})
  await q.mouse.click(...pt);await q.waitForFunction(()=>document.querySelector('h1').innerText==='Neptune',null,{timeout:6000})
  await click('step');assert.equal(await q.evaluate(()=>sim.steps),1)
  await click('reset');await click('play')
  await q.waitForFunction(()=>sim.steps>1);await click('play')
  await click('about');await q.locator('summary').click();await click('close')
  await q.mouse.move(650,360);await q.mouse.down();await q.mouse.move(850,470);await q.mouse.up()
  await q.mouse.wheel(0,-180)
  await q.waitForFunction(()=>zoom>1)
  await click('experiment')
  await q.locator('#mass').press('Home')
  const prev=await q.evaluate(()=>({v:sim.velRaw,p:sim.bodiesRaw,a:sim.accRaw}))
  const after=await q.evaluate(()=>{document.querySelector('#apply').click();return {v:sim.velRaw,p:sim.bodiesRaw,a:sim.accRaw}})
  assert.equal(after.p[3],.25);prev.p[3]=.25
  assert.deepEqual(after.p,prev.p);assert.deepEqual(after.v,prev.v);assert.notDeepEqual(after.a,prev.a)
  await q.waitForFunction(()=>sim.steps>6);await click('reset')
  assert.equal(await q.evaluate(()=>sim.mass),1)
  await q.setViewportSize({width:393,height:852})
  await q.getByRole('button',{name:'Saturn',exact:true}).click()
  await shot('mobile')
  assert.deepEqual(errors,[]);assert.deepEqual(external,[])
  assert.equal(await q.evaluate(()=>gl.getError()),0)
  const info={massTest:true,yearPeak:year.peak,engine:b.version(),device,errors,external,html:crypto.createHash('sha256').update(fs.readFileSync(page)).digest('hex')}
  fs.writeFileSync(out+'/result.json',JSON.stringify(info,null,2));console.log(info)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
