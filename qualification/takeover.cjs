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
  const checks={device,html:crypto.createHash('sha256').update(fs.readFileSync(page)).digest('hex')}
  const save=()=>fs.writeFileSync(out+'/results.json',JSON.stringify(checks,null,2))
  await click('missions')
  await q.locator('#missionList button').first().click()
  await click('take')
  await q.waitForFunction(()=>trial&&trial.time&&!dirty)
  await shot('overview')
  const fill=(id,value)=>q.locator('#'+id).fill(String(value))
  const read=()=>ev(()=>({t:trial.start,end:trial.end,delta:trial.impulse,
   separation:$('effect').innerText,force:$('force').innerText,offset:$('difference').innerText,
   r:trial.initial,path:trial.burn.points.at(-1).state,base:trial.control.points.at(-1).state}))
  checks.initial=await read()
  checks.projectPath=pages
  const details=await ev(()=>{
   const probes=[0,50400,78240,129600,260040,304800,399480,421200,522600,691200,769680].map(t=>{
    const state=recorded(t)
    return {t,gpu:sampleForce(state,t),wide:orion_force(state.slice(0,3),moonAt(t),sunAt(t),MU)}
   })
   const coasts=[[0,6,[0,0,0]],[421200,6,[25,0,0]],[400137,6,[-80,45,-20]],[200040,72,[25,-10,15]]].map(([t,hour,v])=>{
    const s=scenario(t,v,hour)
    return {t:s.start,end:s.burn.end,initial:s.burn.points[0].state,final:s.burn.points.at(-1).state}
   })
   const grazing=[6378.55,-80,0,0,11,0]
   const dip=coast(0,grazing,30)
   const endCheck=scenario(horizon-240,[0,0,0],240)
   const target=421200,branch=scenario(target,[0,0,0],1)
   const old=OR.orion[target/120+3]
   let blind
   try{
    OR.orion[target/120+3]=[0,0,0,0,0,0]
    blind=JSON.stringify(branch.burn)===JSON.stringify(scenario(target,[0,0,0],1).burn)
   }finally{OR.orion[target/120+3]=old}
   const held=3347*120+41
   const vacuum=scenario(horizon,[0,0,0],6)
   const contactRun=scenario(horizon,[0,-500,0],6)
   const hit=contactRun.burn.points.at(-1)
   return {probes,coasts,blind,grazing:dip.body==='Earth'&&dip.end>0&&dip.end<30&&contact(drive(0,grazing,30),30)===null,
    last:endCheck.end===horizon,vacuum:vacuum.burn.entry&&vacuum.burn.body===null,held:originTime(held),gap:recorded(held)===null,
    surface:mag(hit.state.slice(0,3)),body:contactRun.burn.body,
    exact:OR.orion.every((v,i)=>recorded(i*120).every((a,k)=>a===v[k]))}
  })
  Object.assign(checks,details);save()
  assert(details.blind&&details.gap&&details.exact&&details.held===3347*120)
  assert(details.last&&details.grazing&&details.vacuum&&details.body==='Earth'&&Math.abs(details.surface-6378.137)<.00001)
  await click('zero');await click('fly')
  await q.waitForFunction(()=>!dirty)
  checks.zero=await read();save()
  assert.deepEqual(checks.zero.base,checks.zero.path)
  for(const x of [-100,100]){
   await fill('tangent',x)
   await click('fly');await q.waitForFunction(()=>!dirty)
   checks[x]=await read()
   assert.deepEqual(checks[x].base,checks.zero.base)
   assert.notDeepEqual(checks[x].path,checks.zero.path)
  }
  await shot('branch')
  await click('run')
  await q.waitForFunction(()=>trial.running&&trial.time>trial.start&&trial.time<trial.end)
  await click('run')
  await q.locator('#seek').press('Home')
  await q.waitForFunction(()=>trial.start===trial.time)
  await q.locator('#origin').selectOption('3');await click('fit')
  await q.locator('#departure').press('End');await click('fly')
  await q.waitForFunction(()=>!dirty)
  checks.late=await read()
  assert.equal(checks.late.t,769680);assert.equal(checks.late.offset,'—')
  await q.locator('#milestone').selectOption('0')
  await q.locator('#hours').selectOption('24');await click('fly')
  await shot('earth')
  await click('return')
  assert.equal(await ev(()=>flight.i),181)
  for(const index of [18.75,181.1234]){
   await q.evaluate(i=>replay(i),index)
   await click('take')
   const t=await ev(()=>trial.start)
   assert.equal(t,399480+120*(index===18.75?18:index))
   await click('fly')
   assert.equal(await ev(()=>trial.start),t)
   await click('return')
  }
  await click('return')
  assert.equal(await snapshot(),baseline)
  await q.setViewportSize({width:393,height:852})
  await click('missions');await q.locator('#missionList button').first().click()
  await click('take');await shot('mobile')
  await click('toggleEdit');await fill('normal',15);await click('fly')
  await q.waitForFunction(()=>trial.impulse[2]===15&&!dirty)
  await click('return');await click('return')
  assert.equal(await snapshot(),baseline)
  assert.deepEqual(errors,[]);assert.deepEqual(external,[])
  assert.equal(await ev(()=>gl.getError()),0)
  checks.pass=true;save();console.log(checks.html)
 }finally{if(pages)server.close();await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
