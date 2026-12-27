'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),url=require('node:url'),crypto=require('node:crypto');
const {chromium}=require(path.join(os.homedir(),'.cache','codex-runtimes','codex-primary-runtime','dependencies','node','node_modules','playwright'));
const root=path.resolve(__dirname,'..'),dest=path.join(root,'review'),manifest=JSON.parse(fs.readFileSync(path.join(dest,'manifest.json'),'utf8'));const ids=manifest.items.map(x=>x.id);assert.deepEqual(ids,['S01','S02','S02B','S03','S04','S05','S06','T05','T06','T08','T09','T12']);
const records=[],errors=[],sizes=[375,768,1280,1600];
(async()=>{
 const browser=await chromium.launch({headless:true,channel:'chrome',args:['--disable-gpu','--disable-webgl','--disable-accelerated-2d-canvas','--disable-gpu-compositing','--disable-background-networking','--disable-component-update','--disable-extensions','--disable-sync','--mute-audio','--renderer-process-limit=1','--disable-crash-reporter','--disable-breakpad']});
 try {
 const page=await browser.newPage({offline:true,viewport:{width:1280,height:880}});page.setDefaultTimeout(10000);page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
 await page.goto(url.pathToFileURL(path.join(root,'index.html')).href);assert.equal(await page.locator('#shots button').count(),12);
 for (const width of sizes){await page.setViewportSize({width,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'overflow '+width)}
 for(const item of manifest.items){await page.locator('#shots button').nth(ids.indexOf(item.id)).click();assert.equal(await page.locator('#shots [aria-pressed=true]').innerText(),item.id);assert.equal(await page.locator('#plate img').count(),item.file?1:0);assert.equal(await page.locator('#zoom').isEnabled(),!!item.file);
 if(item.file){const p=path.join(root,item.file),len=fs.statSync(p).size;assert(len>0&&len<1000000&&len===item.bytes);const hash=crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');assert.equal(hash,item.sha256);const frame=await page.locator('#plate img').evaluate(async im=>{await im.decode();return [im.naturalWidth,im.naturalHeight,im.getAttribute('src')]});assert.deepEqual(frame,[1024,576,item.file]);await page.locator('#zoom').click();assert.equal(await page.locator('#plate img').evaluate(i=>i.clientWidth),2048);await page.locator('#zoom').click();assert.equal(await page.locator('#detail a').first().getAttribute('href'),item.file);assert(fs.existsSync(path.join(root,item.receipt)));records.push({id:item.id,bytes:len,hash,frame})}}
 await page.keyboard.press('ArrowRight');assert.equal(await page.locator('#shots [aria-pressed=true]').innerText(),'S01');await page.keyboard.press('ArrowLeft');assert.equal(await page.locator('#shots [aria-pressed=true]').innerText(),'T12');for(const p of await page.locator('footer a').evaluateAll(list=>list.map(i=>i.getAttribute('href'))))assert(fs.existsSync(path.join(root,p)),p);
 assert.deepEqual(errors,[]);assert.equal(records.length,manifest.verified_frames);
 const result={checked:new Date().toISOString(),offline:true,viewports:sizes,nav:ids,decoded:records.length,records,errors,scope:'本地页面与图片解码、尺寸、哈希、按键及放大交互。视觉验收待确认。'};fs.writeFileSync(path.join(dest,'webcheck.json'),JSON.stringify(result,null,2));console.log('WEB OK',records.length,ids.length);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
