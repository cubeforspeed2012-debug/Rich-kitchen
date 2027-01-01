const {chromium}=require('playwright');const http=require('http'),fs=require('fs'),path=require('path');
const ty={'.html':'text/html','.js':'text/javascript','.woff2':'font/woff2','.jpg':'image/jpeg'};
const srv=http.createServer((q,r)=>{const u=(u=>u==='/'?'index.html':u)(q.url.split('?')[0]);const f=u.startsWith('/fonts/')?path.join(__dirname,'../../assets',u):path.join(__dirname,'src',u);fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}r.writeHead(200,{'content-type':ty[path.extname(f)]||'application/octet-stream'});r.end(d)})});
(async()=>{await new Promise(r=>srv.listen(0,r));const url='http://localhost:'+srv.address().port+'/';
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:1080,height:1920},deviceScaleFactor:process.argv[2]==='card'?2:1});p.on('console',m=>console.log('>',m.text().slice(0,300)));p.on('pageerror',e=>console.log('ERR',e.message));
const E=process.env,qs=new URLSearchParams();if(process.argv[2]==='card')qs.set('q',2);if(E.VLANG)qs.set('lang',E.VLANG);if(E.LAYER)qs.set('layer',E.LAYER);const T=E.LAYER==='text',ext=T?'png':'jpg',opt=T?{type:'png',omitBackground:true}:{type:'jpeg',quality:97};await p.goto(url+'?'+qs);await p.evaluate(()=>window.ready);
if(process.argv[2]==='card')for(const [k,h] of [['post',1350],['story',1920]]){await p.evaluate(k=>renderCard(k),k);await p.evaluate(k=>renderCard(k),k);await p.screenshot({path:`out/card-${k}.png`,clip:{x:0,y:0,width:1080,height:h}})}
else if(process.argv[2]==='frames'){const [,,,a,z,step,fps,dir]=process.argv;for(let i=+a;i<+z;i+=+step){const f=`${dir}/${String(i).padStart(5,'0')}.${ext}`;if(fs.existsSync(f))continue;await p.evaluate(t=>renderAt(t),i/+fps);await p.screenshot({path:f+'.tmp',...opt});fs.renameSync(f+'.tmp',f)}}
else for(const t of process.argv.slice(2)){const s=Date.now();await p.evaluate(t=>renderAt(t),+t);await p.screenshot({path:`out/t${t}.png`});console.log(t,Date.now()-s,'ms')}
await b.close();srv.close()})();
