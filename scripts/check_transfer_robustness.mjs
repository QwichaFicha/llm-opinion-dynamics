// Isolated offline-viewer check using Node built-ins and native headless Chrome.
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const qa=path.join(root,'reports','qa','transfer-robustness');await fs.mkdir(qa,{recursive:true});
const profile=await fs.mkdtemp(path.join(qa,'chrome-'));
const chrome=spawn(process.argv[2]||'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',[
 '--headless=new','--disable-gpu','--disable-background-networking','--disable-component-update',
 '--disable-sync','--no-first-run','--no-default-browser-check','--disable-extensions',
 '--disable-crash-reporter','--disable-breakpad','--remote-debugging-address=127.0.0.1',
 '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:['ignore','ignore','pipe']});
let stderr='',socket;chrome.stderr.on('data',x=>stderr+=x.toString());
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
try{
 let port;for(let i=0;i<120;i++){
  try{port=Number((await fs.readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0]);break;}catch{}
  if(chrome.exitCode!==null)throw Error('Chrome exited before CDP started');await sleep(150);
 }
 if(!port)throw Error('No debugging port');
 const tabs=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 socket=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
 await new Promise((r,j)=>{socket.addEventListener('open',r,{once:true});socket.addEventListener('error',j,{once:true})});
 let next=0;const pending=new Map();
 socket.addEventListener('message',event=>{const d=JSON.parse(event.data);if(pending.has(d.id)){const p=pending.get(d.id);clearTimeout(p.timer);pending.delete(d.id);d.error?p.reject(Error(JSON.stringify(d.error))):p.resolve(d.result)}});
 const command=(method,params={})=>new Promise((resolve,reject)=>{const id=++next;const timer=setTimeout(()=>{pending.delete(id);reject(Error(method+' timed out'))},30000);pending.set(id,{resolve,reject,timer});socket.send(JSON.stringify({id,method,params}))});
 const evaluate=async expression=>{const r=await command('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value};
 await command('Page.enable');await command('Runtime.enable');const verification=[];
 for(const [layout,width,height,mobile] of [['desktop',1280,1400,false],['mobile',420,1900,true]]){
  await command('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile});
  await command('Page.navigate',{url:pathToFileURL(path.join(root,'demo','transfer_robustness.html')).href});
  let ready=false;for(let i=0;i<100;i++){if(await evaluate('Boolean(document.documentElement.dataset.selection)')){ready=true;break}await sleep(50)}
  if(!ready)throw Error('Viewer did not render');
  const result=await evaluate(`(()=>{
   const d=document,checks=[],ok=(name,value)=>{checks.push({name,passed:Boolean(value)});if(!value)throw Error(name)};
   const change=(id,value)=>{d.getElementById(id).value=String(value);d.getElementById(id).dispatchEvent(new Event('change'))};
   ok('exact viewport',innerWidth===${width});ok('two routes',PACK.models.length===2);
   ok('108 decisions per route',PACK.models.every(m=>Object.values(m.runs).reduce((n,r)=>n+r.rows.length,0)===108));
   let exact=true,noOverflow=true,selections=0;
   for(let model=0;model<2;model++)for(let holder=0;holder<2;holder++)for(let repeat=1;repeat<=2;repeat++)for(let agent=0;agent<4;agent++)for(let round=0;round<=2;round++){
    for(const [id,value] of Object.entries({model,holder,repeat,agent,round}))change(id,value);
    for(const [panel,price] of [['low',44],['high',144]]){
     const raw=PACK.models[model].runs['price'+price+'_holder'+holder+'_rep'+repeat],row=raw.rows.find(r=>r.agent===agent&&r.round===round);
     exact=exact&&d.getElementById(panel).textContent.includes(row.action.message)&&d.getElementById(panel).textContent.includes(row.action.reason);
    }
    noOverflow=noOverflow&&d.documentElement.scrollWidth<=innerWidth;selections++;
   }
   ok('96 selection combinations',selections===96);ok('all exact recorded public answers and reasons',exact);ok('no horizontal overflow in any combination',noOverflow);
   change('model',0);change('holder',0);change('repeat',1);change('agent',3);change('round',0);
   ok('initial uninformed unknown retained',d.getElementById('low').textContent.includes('null')&&d.getElementById('high').textContent.includes('null'));
   change('agent',0);ok('holder receives private bulletin',d.getElementById('low').textContent.includes('свой официальный бюллетень'));
   ok('all four price contrasts displayed',d.querySelectorAll('#summary tr').length===4);
   ok('silent control displayed',d.getElementById('control').textContent.includes('1/4'));
   ok('no connections permitted',d.querySelector('meta[http-equiv="Content-Security-Policy"]').content.includes("connect-src 'none'"));
   ok('no external resources',performance.getEntriesByType('resource').length===0);
   change('model',1);change('holder',0);change('repeat',1);change('agent',3);change('round',2);
   ok('earlier price evidence displayed from actual memory',d.getElementById('low').textContent.includes('Цена из полученных ранее сведений')&&PACK.models[1].runs.price44_holder0_rep1.rows.find(r=>r.agent===3&&r.round===2).price_memory.length>0);
   return {checks,viewport:innerWidth,overflow:d.documentElement.scrollWidth>innerWidth};
  })()`);
  verification.push({layout,...result});
  const metrics=await command('Page.getLayoutMetrics');
  const shot=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width,height:Math.ceil(metrics.cssContentSize.height),scale:1}});
  await fs.writeFile(path.join(qa,layout+'.png'),Buffer.from(shot.data,'base64'));
 }
 await fs.writeFile(path.join(qa,'verification.json'),JSON.stringify(verification,null,2));console.log(JSON.stringify(verification,null,2));
 await command('Browser.close').catch(()=>{});
}catch(error){await fs.writeFile(path.join(qa,'stderr.txt'),stderr);throw error}
finally{if(socket)socket.close();if(chrome.exitCode===null)chrome.kill()}
