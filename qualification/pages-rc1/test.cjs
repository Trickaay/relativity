// Run with Node + Playwright + sharp. No remote host or deployment token required.
const fs = require('node:fs'), path = require('node:path'), url = require('node:url')
const http = require('node:http'), assert = require('node:assert/strict'), crypto = require('node:crypto')
const { chromium } = require('playwright'), sharp = require('sharp')
const dir = path.resolve(process.argv[2]), out = path.resolve(process.argv[3])
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex')
const rc = '4e78175ee048f7396d0956e07419a9fa244056688307fe154f7d07a8e41f3d40'
const movie = 'a5708969480b0c6fe2e73a475a68f958c20e692d924ba1d07ae714d8ac92965f'
const record = { rc, movie, browser: '', sizes: [], views: {}, errors: [], outside: [], requests: [] }
const write = () => fs.writeFileSync(path.join(out,'results.json'),JSON.stringify(record,null,2))
const names = fs.readdirSync(dir,{recursive:true,withFileTypes:true}).filter(x=>x.isFile())
const assets = new Map(names.map(e=>{
  const file = path.join(e.parentPath,e.name)
  return ['/relativity/'+path.relative(dir,file).replaceAll('\\','/'),file]
}))
const types={ html:'text/html; charset=utf-8',css:'text/css',js:'text/javascript',svg:'image/svg+xml',jpg:'image/jpeg',webp:'image/webp',mp4:'video/mp4' }
const server=http.createServer((req,res)=>{
  let p=new URL(req.url,'http://127.0.0.1').pathname
  if(p.endsWith('/'))p+='index.html'
  const file=assets.get(p)
  if(!file){res.writeHead(404);res.end();record.errors.push(p);return}
  record.requests.push(p)
  const length=fs.statSync(file).size
  const range=req.headers.range?.match(/^bytes=(\d+)-(\d*)$/)
  const start=range?+range[1]:0, end=range?.[2]?Math.min(+range[2],length-1):length-1
  if(range)res.setHeader('Content-Range','bytes '+start+'-'+end+'/'+length)
  res.writeHead(range?206:200,{'Content-Type':types[path.extname(file).slice(1)],'Content-Length':end-start+1,'Accept-Ranges':'bytes'})
  fs.createReadStream(file,{start,end}).pipe(res)
})
async function run(){
  fs.mkdirSync(out)
  assert.equal(sha(fs.readFileSync(path.join(dir,'simulator/index.html'))),rc)
  assert.equal(sha(fs.readFileSync(path.join(dir,'media/relativity-720.mp4'))),movie)
  record.files=Object.fromEntries([...assets.entries()].map(([name,p])=>[name.slice('/relativity/'.length),sha(fs.readFileSync(p))]))
  await new Promise(ok=>server.listen(0,'127.0.0.1',ok))
  const root='http://127.0.0.1:'+server.address().port+'/relativity/'
  const fileRoot=url.pathToFileURL(dir+'/').href
  const b=await chromium.launch({executablePath:process.env.EDGE_EXE,headless:true})
  record.browser=b.version()
  try{
    const q=await b.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'})
    q.setDefaultTimeout(15000)
    q.on('pageerror',e=>record.errors.push(e.message))
    let negative=false
    record.expectedDiagnostics=[]
    q.on('console',m=>{
      if(m.type()!=='error')return
      const first=m.text().split('\n')[0]
      if(negative && first==='Error: Enable WebGL 2 and floating-point colour buffers in a hardware-accelerated browser.'){
        record.expectedDiagnostics.push(first)
      }else record.errors.push(m.text())
    })
    await q.route('**/*',r=>{
      const u=r.request().url()
      if(u.startsWith(root)||u.startsWith(fileRoot))return r.continue()
      record.outside.push(u)
      return r.abort()
    })
    const shot=async (name,fullPage=false)=>{
      const data=await q.screenshot({path:path.join(out,name+'.png'),fullPage})
      await sharp(data).resize({width:1024,withoutEnlargement:true}).png().toFile(path.join(out,name+'-small.png'))
    }
    await q.goto(root)
    await q.evaluate(()=>Promise.all(Array.from(document.images,img=>img.decode())))
    assert.ok(!record.requests.some(n=>n.endsWith('.mp4')||n.includes('simulator')))
    for(const [width,height] of [[1440,900],[390,844],[320,660],[768,1024],[1024,768],[1280,720],[1920,1080],[2560,1440]]){
      await q.setViewportSize({width,height})
      const layout=await q.evaluate(()=>({
        width:document.documentElement.scrollWidth,
        height:document.documentElement.scrollHeight,
        introBottom:document.querySelector('.intro').getBoundingClientRect().bottom,
        switchTop:document.querySelector('.switcher').getBoundingClientRect().top
      }))
      record.sizes.push([width,height,layout])
      assert.equal(layout.width,width)
      await shot('width'+width,[1440,390].includes(width))
    }
    await q.setViewportSize({width:390,height:844})
    await q.click('#next')
    await q.waitForFunction(()=>document.querySelector('#planet').currentSrc.endsWith('/earth-small.webp'))
    await q.evaluate(()=>document.querySelector('#planet').decode())
    await shot('mobile-earth')
    await q.click('#previous')
    await q.waitForFunction(()=>document.querySelector('#world').textContent==='Saturn')
    await q.setViewportSize({width:1366,height:768})
    await q.click('#controls')
    await q.keyboard.press('Escape')
    assert(await q.isHidden('#guide'))
    await q.evaluate(()=>{document.querySelector('video').muted=true})
    await q.click('#watch')
    await q.waitForFunction(()=>document.querySelector('video').currentTime>.25)
    record.trailer=await q.evaluate(()=>{
      const v=document.querySelector('video')
      return {duration:v.duration,width:v.videoWidth,height:v.videoHeight}
    })
    assert.equal(record.trailer.duration,32)
    await q.evaluate(()=>{document.querySelector('video').currentTime=23})
    await q.waitForFunction(()=>document.querySelector('video').currentTime>23.15)
    await shot('trailer')
    await q.click('#trailer button')
    await q.waitForFunction(()=>document.querySelector('video').paused && document.querySelector('video').currentTime===0)
    for(const name of ['Earth','Moon','Mars','Jupiter','Saturn']){
      await q.click('#next')
      await q.waitForFunction(n=>document.querySelector('#world').textContent===n,name)
      assert((await q.getAttribute('#launch','href')).endsWith('='+name.toLowerCase()))
    }
    await q.click('#previous')
    await q.waitForFunction(()=>document.querySelector('#world').textContent==='Jupiter')
    await q.click('[data-source=shader]')
    assert(await q.isVisible('#shader'))
    await q.click('[data-source=kernel]')
    assert(await q.isVisible('#kernel'))
    for(const d of await q.locator('.notes summary').all()){await d.click();await d.click()}
    write()
    async function scene(name,selector){
      if(selector) await q.click(selector)
      else await q.goto(root+'play.html?view='+name)
      await q.waitForURL('**/play.html?view='+name)
      const iframe=await q.waitForSelector('iframe')
      const f=await iframe.contentFrame()
      await f.waitForSelector('body[data-ready=yes]')
      await f.waitForFunction(()=>!!camera&&!journey)
      await f.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok()))))
      const state=await f.evaluate(()=>({
        world:D.names[focus], demo:demo?.mode, mission:flight?.m.title, inspector:!$('diag').hidden,
        error:!$('fail').hidden, gl:gl.getError(), renderer:$('hardware').textContent
      }))
      record.views[name+'-'+q.viewportSize().width]=state
      write()
      console.log(name, JSON.stringify(state).slice(0,155))
      await shot(name+'-'+q.viewportSize().width)
      assert.equal(await q.textContent('#notice'),'')
      assert.ok(!state.error && state.gl===0)
      if(name==='disk'||name==='atlas')assert.equal(state.demo,name==='disk'?-1:9)
      else if(name==='artemis')assert.match(state.mission,/Artemis II/)
      else if(name==='pipeline'){
        assert(state.inspector)
        await f.evaluate(()=>checkGravity())
        assert(await f.evaluate(()=>diag.checked.passed))
        await q.keyboard.press('Escape')
        await f.waitForSelector('#diag',{state:'hidden'})
      }else assert.equal(state.world.toLowerCase(),name)
      if(name==='saturn'){
        await q.keyboard.press('F2')
        await f.waitForSelector('#diag',{state:'visible'})
        await q.keyboard.press('Escape')
        await f.waitForSelector('#diag',{state:'hidden'})
        if(await q.isVisible('#expand')){
          await q.click('#expand')
          await q.waitForFunction(()=>document.fullscreenElement===document.querySelector('iframe'))
          await q.evaluate(()=>document.exitFullscreen())
          record.fullscreen=true
        }
      }
      if(selector){
        await q.click('#back')
        await q.waitForURL(root)
      }
    }
    await q.goto(root)
    await scene('saturn','#launch')
    for(const n of ['earth','artemis','disk','atlas','pipeline'])await scene(n,'a[href="play.html?view='+n+'"]')
    for(const n of ['mars','moon','jupiter'])await scene(n)
    await q.setViewportSize({width:390,height:844})
    await q.goto(root)
    await scene('atlas','a[href="play.html?view=atlas"]')
    await scene('artemis','a[href="play.html?view=artemis"]')
    await q.goto(root+'play.html?view=__proto__')
    const unknown=await (await q.waitForSelector('iframe')).contentFrame()
    await unknown.waitForSelector('body[data-ready=yes]')
    assert.equal(await unknown.evaluate(()=>D.names[focus]),'Saturn')
    record.unknown='default'
    await q.goto(fileRoot+'index.html')
    await q.click('#launch')
    const f=await (await q.waitForSelector('iframe')).contentFrame()
    await f.waitForSelector('body[data-ready=yes]')
    record.file=await f.evaluate(()=>D.names[focus])
    assert.equal(record.file,'Saturn')
    await q.goto(fileRoot+'play.html?view=disk')
    const local=await (await q.waitForSelector('iframe')).contentFrame()
    await local.waitForSelector('body[data-ready=yes]')
    record.localDisk=await local.evaluate(()=>demo?.mode===-1)
    if (!record.localDisk) assert.match(await q.textContent('#notice'),/Black hole/)
    assert.deepEqual(record.errors,[])
    negative=true
    await q.addInitScript(()=>{
      const get=HTMLCanvasElement.prototype.getContext
      HTMLCanvasElement.prototype.getContext=function(type,...args){
        return type==='webgl2'?null:get.call(this,type,...args)
      }
    })
    await q.goto(root)
    await q.evaluate(()=>{document.querySelector('video').muted=true})
    await q.click('#watch')
    await q.waitForFunction(()=>document.querySelector('video').currentTime>.25)
    await q.keyboard.press('Escape')
    await q.click('#launch')
    await q.waitForFunction(()=>document.querySelector('#notice')?.textContent.includes('WebGL 2'))
    record.noWebGL='trailer available, simulator warning'
    await shot('unavailable')
    assert.equal(record.expectedDiagnostics.length,1)
    assert.deepEqual(record.errors,[])
    assert.deepEqual(record.outside,[])
    record.status='PASS'
    console.log('PASS')
  } finally {await b.close()}
}
if(fs.existsSync(out))throw Error('Choose an unused output directory')
run().catch(e=>{record.status='FAIL';console.error(e);process.exitCode=1}).finally(()=>{server.close();write()})
