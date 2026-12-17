const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict'),url=require('node:url')
const [pw,binary,page,out]=process.argv.slice(2)
;(async()=>{
 fs.mkdirSync(out)
 const b=await require(pw).chromium.launch({executablePath:binary,headless:true})
 try{
  const q=await b.newPage({viewport:{width:860,height:600}}),errors=[],external=[]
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
  const record={device,html:crypto.createHash('sha256').update(fs.readFileSync(page)).digest('hex')}
  const save=()=>fs.writeFileSync(out+'/lighting.json',JSON.stringify(record,null,2))
  record.test=await ev(()=>{
   const src=D.body.replace('__MATERIAL__',D.kernels.sample)
   const test=src.slice(0,src.indexOf('void main()'))+
    'void main(){color=vec4(visibility(observer),relative_flux(2.,1.),air_density(8.,8.),1.);}'
   const cases=[[0,0,0],[0,50,.6],[.009,50,.5],[0,50,.25],[.021,50,.5],[0,150,3],[Math.PI,50,2]]
   const capture=code=>{
    const prog=program(code),target=texture(null)
    sim.target(target);gl.viewport(0,0,1,1);gl.useProgram(prog)
    gl.uniform3f(loc(prog,'star'),0,0,100)
    gl.uniform1f(loc(prog,'solarRadius'),1)
    const out=cases.map(([angle,radius,size])=>{
     gl.uniform3f(loc(prog,'blocker'),radius*Math.sin(angle),0,radius*Math.cos(angle))
     gl.uniform1f(loc(prog,'blockRadius'),size)
     gl.drawArrays(gl.TRIANGLES,0,3)
     const raw=new Float32Array(4)
     gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,raw)
     return Array.from(raw)
    })
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.deleteProgram(prog);gl.deleteTexture(target)
    return out
   }
   return {cases,good:capture(test),mutant:capture(test.replace('visibility(observer)','1.'))}
  })
  save()
  function independent([angle,range,size]){
   if(!size||range>=100||angle>=Math.PI/2)return 1
   const a=Math.asin(.01),b=Math.asin(size/range)
   let area=0
   for(let i=0;i<50000;i++){
    const x=a*((i+.5)/25000-1)
    area+=2*Math.sqrt(Math.max(0,Math.min(a*a-x*x,b*b-(x-angle)**2)))*a/25000
   }
   return 1-area/(Math.PI*a*a)
  }
  const expected=record.test.cases.map(independent)
  const residual=data=>Math.max(...data.map((row,i)=>Math.abs(row[0]-expected[i])))
  record.test.expected=expected;record.maxDelta=residual(record.test.good)
  record.rejected=residual(record.test.mutant)>.9;save()
  assert(record.maxDelta<.0001&&record.rejected)
  for(const [v,f,d,a] of record.test.good)assert(f===.25&&Math.abs(d-1/Math.E)<1e-5&&a===1)
  record.graphics=await ev(()=>{
   const image=()=>{
    draw(performance.now())
    const raw=new Uint8Array(W*H*4)
    gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,raw)
    return raw
   }
   const diff=(a,b)=>{
    let count=0,x=0,sum=0
    for(let i=0;i<a.length;i+=4){
     const d=b[i]+b[i+1]+b[i+2]-a[i]-a[i+1]-a[i+2]
     if(d>10){count++;x+=d*(i/4%W);sum+=d}
    }
    return {count,centroid:sum?x/sum:0}
   }
   choose(3,false,true);eclipseDemo();shadow.running=false
   const shots=[-.27,0,.27].map(a=>{shadow.phase=a;return image()})
   shadow=null
   const clear=image(),motion=shots.map(a=>diff(a,clear))
   airOn=false;const dry=image();airOn=true
   choose(9,false,true)
   const bare=image();airOn=false;const control=image();airOn=true
   return {motion,earthAir:diff(dry,clear),moonMatch:bare.every((v,i)=>v===control[i])}
  })
  save()
  const g=record.graphics
  assert(g.earthAir.count>500&&g.moonMatch&&g.motion.every(s=>s.count>100))
  assert(g.motion[2].centroid-g.motion[0].centroid>50)
  record.sweep=await ev(()=>{
   const results=[]
   for(const i of [1,2,3,4,5,6,7,8,9]){
    choose(i,false,true);descend()
    let lastHeight=Infinity,ticks=0
    while(zoom!==goal&&ticks++<400){
     motion(performance.now(),1/60)
     const h=metrics(i).home/zoom
     if(h>lastHeight||h<.00022||!Number.isFinite(h))throw Error('height')
     lastHeight=h
    }
    const h=lastHeight;descend()
    while(zoom!==1&&ticks++<800){
     motion(performance.now(),1/60)
     if(metrics(i).home/zoom<lastHeight)throw Error('return')
     lastHeight=metrics(i).home/zoom
    }
    if(zoom!==1||ticks>=800)throw Error('duration')
    results.push({id:i,h,ticks})
   }
   return results
  })
  assert.deepEqual(errors,[]);assert.deepEqual(external,[])
  assert.equal(await ev(()=>gl.getError()),0)
  record.lighting='PASS';save();console.log(record)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
