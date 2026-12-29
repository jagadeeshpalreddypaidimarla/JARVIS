// Optional Node integration test for the dashboard scripts. This does not emulate CSS or WebView2.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),cp=require('node:child_process'),assert=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'../dashboard.html'),'utf8');
const python=cp.spawn(process.env.PYTHON || (process.platform==='win32'?'python':'python3'),['-u',path.join(__dirname,'bridge_stdio.py')],{stdio:['pipe','pipe','inherit']});
const callbacks=[];
require('node:readline').createInterface({input:python.stdout}).on('line',line=>callbacks.shift()(JSON.parse(line)));
function invoke(name,...args){return new Promise(resolve=>{callbacks.push(resolve);python.stdin.write(JSON.stringify([name,args])+'\n')})}
let canvas;
try{canvas=require('@napi-rs/canvas')}catch{}
class Element{
 constructor(tag){this.tag=tag;this.value='';this.dataset={};this.type='';this.hidden=false;this.children=[];this.classList={toggle(){}};this.clientWidth=390;this.clientHeight=380}
 add(x){this.children.push(x)}
 appendChild(x){this.add(x)}
 focus(){}
 scrollIntoView(){}
 showModal(){this.open=true}
 close(){this.open=false}
 replaceChildren(...c){this.children=c}
 querySelector(tag){return this.children.find(x=>x.tag===tag)||new Element(tag)}
 getContext(){if(canvas){this.canvas??=canvas.createCanvas(this.clientWidth,this.clientHeight);return this.canvas.getContext('2d')}
 return new Proxy({createRadialGradient(){return {addColorStop(){}}}},{get:(s,k)=>s[k]||(()=>{})})}
}
const dom={},pages=[],quick=[],listeners={};
for(const a of html.matchAll(/\bid="([^"]+)"/g)){assert(!dom[a[1]]);dom[a[1]]=new Element(a[1])}
for(const m of html.matchAll(/data-page="([^"]+)"/g))pages.push({dataset:{page:m[1]},classList:{toggle(){}}});
for(const m of html.matchAll(/data-q="([^"]+)"/g))quick.push({dataset:{q:m[1]}});
function elementById(id){assert.ok(dom[id],'element '+id+' does not exist');return dom[id]}
const scope={console,document:{getElementById:elementById,addEventListener(k,fn){listeners[k]=fn},createElement:t=>new Element(t),
 querySelectorAll:s=>s==='[data-page]'?pages:s==='[data-q]'?quick:[]},
 window:{addEventListener(k,fn){listeners[k]=fn},pywebview:{}},Option:function(){},setTimeout(){},clearTimeout(){},
 requestAnimationFrame(){},devicePixelRatio:1,matchMedia:()=>({matches:false})};
const ctx=vm.createContext(scope);
for(const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g))vm.runInContext(m[1],ctx);
const run=s=>vm.runInContext(s,ctx);
scope.mock=new Proxy({},{get:(_,name)=>(...args)=>invoke(name,...args)});
async function refresh(until){
 for(let i=0;i<100;i++){
  const s=await invoke('snapshot');scope.render(s);if(until(s))return s;
  await new Promise(r=>setTimeout(r,20))
 }
 throw Error('controller timeout')
}
async function main(){
 run('api=mock');await refresh(()=>true);scope.frame(700);scope.frame(2300);
 if(canvas && process.argv[2])fs.writeFileSync(process.argv[2],dom.orb.canvas.toBuffer('image/png'));
 const initial=await invoke('snapshot');
 scope.render({...initial,models:{state:'missing',models:['sample:latest']},desktop:{tray:true,login:true},voice:{status:'Listening',on:true,backend:'Whisper'}});
 assert.equal(dom.hideWindow.disabled,false);
 assert.equal(dom.login.textContent,'Disable sign-in start');
 assert.equal(dom.model.textContent,'Model missing');
 assert(dom.prompt.textContent.includes('Hey Jarvis'));
 dom.request.value='hi';await dom.send.onclick();let greeting=await refresh(s=>!s.busy&&s.chat.length>1);
 assert(greeting.chat.at(-1).text.includes('Hello'));
 await dom.clear.onclick();await refresh(s=>!s.chat.length);
 pages[3].onclick();assert.equal(dom.operations.hidden,false);
 dom.flowName.value='Desk';dom.flowBody.value='What time is it';await dom.makeFlow.onclick();
 await refresh(s=>s.pending);assert(dom.reviewBody.textContent.includes('Desk'));await dom.approve.onclick();await refresh(s=>!s.busy);
 await dom.testFlow.onclick();const ready=await refresh(s=>!s.busy);assert(ready.chat.some(m=>m.text.includes('Validated permissions')));
 assert(dom.agentsLog.textContent.includes('Testing'));
 pages[2].onclick();dom.review.checked=true;await dom.save.onclick();
 const request=async()=>{dom.request.value='Create a folder named Projects';await dom.send.onclick();await refresh(s=>s.pending);assert(dom.reviewBox.open)};
 await request();await dom.cancel.onclick();await refresh(s=>!s.busy);assert(!dom.reviewBox.open);
 await request();await dom.approve.onclick();let s=await refresh(s=>!s.busy);
 assert(s.chat.some(m=>m.text.includes('Folder available')));assert(dom.events.children.length>0);
 pages[1].onclick();pages[0].onclick();await dom.clear.onclick();await refresh(s=>!s.chat.length);
 dom.request.value='Create a file named Sample.txt with <img src=x onerror=alert(1)>';await dom.send.onclick();
 await refresh(s=>s.pending);assert(dom.reviewBody.textContent.includes('<img'));listeners.keydown({key:'Escape',preventDefault(){}});
 await refresh(s=>!s.busy);assert(!dom.reviewBox.open);
 console.log('PASS: simulated DOM and live Python bridge, settings, approval, rejection, journal, clear, literal markup, Escape, animation'+(canvas?' (real canvas)':' (stub canvas)'))
}
main().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{python.stdin.end()});
python.on('exit',c=>{if(c)process.exitCode=1});
