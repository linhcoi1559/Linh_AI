import {readFileSync,mkdirSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {dirname,resolve} from 'node:path'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {createServer} from 'vite'
import react from '@vitejs/plugin-react'
import {chromium} from 'playwright-core'
const root=dirname(fileURLToPath(import.meta.url))
const [config,out]=process.argv.slice(2);if(!config||!out)throw Error('Usage: node render.mjs scene.json output.mp4')
const scene=JSON.parse(readFileSync(config,'utf8'))
const kit=resolve(root,'../../.claude/skills/stageshow/kit')
const server=await createServer({root,configFile:false,plugins:[react(),{name:'nova-scene',resolveId:id=>id==='virtual:scene'?'\0nova-scene':null,load:id=>id==='\0nova-scene'?`export default ${JSON.stringify(scene)}`:null}],resolve:{alias:[{find:'@stageshow/clock',replacement:resolve(kit,'clock.ts')},{find:'@stageshow',replacement:resolve(kit,'index.ts')}],dedupe:['react','react-dom']},server:{host:'127.0.0.1',port:0,fs:{allow:[root,kit]}}})
await server.listen();const address=server.httpServer.address()
const browser=await chromium.launch({channel:'chrome',headless:true})
let ff
try{
 const page=await browser.newPage({viewport:{width:scene.width,height:scene.height},deviceScaleFactor:1})
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 await page.goto(`http://127.0.0.1:${address.port}`,{waitUntil:'networkidle'})
 await page.waitForSelector('.ss-stage',{timeout:20000})
 await page.evaluate(async()=>{await document.fonts.ready;await window.__stageshow.clock.settle();await window.__stageshow.clock.flushLayout()})
 mkdirSync(dirname(out),{recursive:true})
 ff=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-framerate',String(scene.fps),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',out],{windowsHide:true,stdio:['pipe','ignore','pipe']})
 let stderr='';ff.stderr.on('data',d=>stderr+=d)
 const frames=Math.round(scene.duration*scene.fps)
 for(let i=0;i<frames;i++){
  if(i)await page.evaluate(()=>window.__stageshow.clock.step())
  const png=await page.screenshot({type:'png',animations:'allow'})
  if(!ff.stdin.write(png))await once(ff.stdin,'drain')
 }
 ff.stdin.end();const [code]=await once(ff,'close');if(code!==0)throw Error(stderr)
 if(errors.length)throw Error(errors.join('\n'))
 console.log(`Stageshow rendered ${frames} frames: ${out}`)
}finally{if(ff&&ff.exitCode===null)ff.kill();await browser.close();await server.close()}
