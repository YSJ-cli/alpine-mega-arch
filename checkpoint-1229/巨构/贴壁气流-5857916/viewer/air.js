'use strict';
const $=id=>document.getElementById(id), all=s=>Array.from(document.querySelectorAll(s));
const palette={拱肋:'#78e7f7',桥塔:'#ffbb72',承台:'#b8e991'}, rows=AIR.items, pad=n=>('0'+n).slice(-2);
const cv=$('overlay'),st=$('stage'),ctx=cv.getContext('2d'),bg=$('bridge');
const data=(s,T)=>new T(Uint8Array.from(atob(s),v=>v.charCodeAt(0)).buffer);
const verts=data(MODEL[0],Int16Array),ix=data(MODEL[1],Uint32Array),edges=data(MODEL[2],Int16Array);
let w=0,h=0,scale=1,dpr=1,X,Y,Z,target,zoom=1,yaw=-.31,pitch=.285,group='全部',selected=1,single=false;
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], sub=(a,b)=>a.map((e,i)=>e-b[i]),avg=(a,b)=>a.map((e,i)=>(e+b[i])*.5);
function point(p){let v=sub(p,target);return [w/2+scale*dot(v,X),h/2-scale*dot(v,Y),dot(v,Z)]}
function gpu(){
 const g=bg.getContext('webgl2',{antialias:true,alpha:true,preserveDrawingBuffer:true});
 if(!g)return null;
 const p=g.createProgram();
 function attach(type,src){let sh=g.createShader(type);g.shaderSource(sh,src);g.compileShader(sh);if(!g.getShaderParameter(sh,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(sh));g.attachShader(p,sh)}
 attach(g.VERTEX_SHADER,`#version 300 es
 layout(location=0) in vec3 v;
 uniform vec3 X,Y,Z,O;
 uniform vec2 S;
 out vec3 world;
 out float depth;
 void main(){world=v/16.;vec3 r=world-O;depth=dot(r,Z);
 gl_Position=vec4(dot(r,X)*S.x,dot(r,Y)*S.y,-depth/3200.,1.);}`);
 attach(g.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec3 world;
 in float depth;
 out vec4 color;
 void main(){
 vec3 n=normalize(cross(dFdx(world),dFdy(world)));
 float key=.36+.47*dot(n,normalize(vec3(-.44,-.37,1.)))+.1*abs(n.x);
 float fade=1.-.64*smoothstep(300.,980.,abs(depth));
 vec3 shade=mix(vec3(.10,.159,.224),vec3(.50,.63,.72),clamp(key,0.,1.));
 float tail=smoothstep(-158.,45.,world.z);
 color=vec4(mix(vec3(.073,.128,.183),shade,fade*(.22+.78*tail)),1.);}`);
 g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));g.useProgram(p);
 const attr=n=>g.getUniformLocation(p,n),loc=['X','Y','Z','O','S'].map(attr);
 g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,verts,g.STATIC_DRAW);
 g.vertexAttribPointer(0,3,g.SHORT,false,0,0);g.enableVertexAttribArray(0);
 g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ELEMENT_ARRAY_BUFFER,ix,g.STATIC_DRAW);
 g.enable(g.DEPTH_TEST);
 return ()=>{g.viewport(0,0,bg.width,bg.height);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
 [X,Y,Z,target].forEach((v,i)=>g.uniform3fv(loc[i],v));g.uniform2f(loc[4],scale*2/w,scale*2/h);
 g.drawElements(g.TRIANGLES,ix.length,g.UNSIGNED_INT,0)}
}
let paint;try{paint=gpu()}catch(e){console.warn(e)}
const ln=(a,b)=>{ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1])};
function steel(){
 ctx.beginPath();
 for(let i=0;i<edges.length;i+=6)ln(point([edges[i]/16,edges[i+1]/16,edges[i+2]/16]),point([edges[i+3]/16,edges[i+4]/16,edges[i+5]/16]));
 ctx.strokeStyle=paint?'#9ac8de2e':'#92adc682';ctx.lineWidth=paint?.45:.92;ctx.stroke();
}
const filtered=()=>rows.filter(v=>group==='全部'||group===v.region);
const pairs=[[0,1],[1,2],[2,3],[3,0],[0,4],[1,5],[2,6],[3,7],[4,5],[5,6],[6,7],[7,4]];
let hits=[],dirty=true,af;
function invalidate(full=true){dirty=dirty||full;if(!af)af=requestAnimationFrame(render)}
function render(){
 af=null;if($('spatialPage').hidden)return;
 const cp=Math.cos(pitch),sp=Math.sin(pitch),c=Math.cos(yaw),s=Math.sin(yaw);
 X=[c,s,0];Y=[-s*sp,c*sp,cp];Z=[s*cp,-c*cp,sp];
 const m=single?360:group==='桥塔'?625:group==='承台'?920:1840;
 scale=zoom*Math.min(w/m,(h-98)/(single?265:group==='桥塔'?470:group==='承台'?410:735));
 if(dirty&&paint)paint();dirty=false;
 ctx.clearRect(0,0,w,h);
 ctx.lineWidth=.7;ctx.strokeStyle='#b3cdd714';ctx.beginPath();
 for(let i=-1200;i<=1200;i+=100){ln(point([i,-1100,0]),point([i,1100,0]));ln(point([-1200,i,0]),point([1200,i,0]))}
 ctx.stroke();steel();
 let ruler=[1,2,5,10,20,50,100,200,500].filter(i=>i*scale<86).at(-1)||1;
 $('meter').style.width=ruler*scale+'px';$('scale').textContent=ruler+' m';
 hits=[];
 const active=rows[selected-1],shown=single?[active]:[...filtered().filter(x=>x!==active),active];
 for(const r of shown){
   const a=r.corners.map(point),o=point(r.xyz),picked=r===active,col=palette[r.region];
   ctx.lineWidth=picked?1.55:1;ctx.strokeStyle=col+(picked?'ff':'a0');
   ctx.fillStyle=col+(picked?'31':'0e');
   for(const face of [[0,1,2,3],[4,5,6,7],[0,4,5,1],[1,5,6,2],[2,6,7,3],[3,7,4,0]]){
    ctx.beginPath();face.forEach(i=>ctx.lineTo(a[i][0],a[i][1]));ctx.closePath();ctx.fill();
   }
   ctx.beginPath();for (const [i,j] of pairs)ln(a[i],a[j]);ctx.stroke();
   const center=avg(a[0],a[6]);hits.push({p:o,center,r});
 }
 for (const {p:[x,y],r} of hits){
   const picked=r===active,col=palette[r.region];
   ctx.beginPath();ctx.arc(x,y,picked?5.5:3.6,0,Math.PI*2);ctx.fillStyle=col;ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle='#0d1823';ctx.stroke();
   if(!picked)continue;
   let lab=pad(r.id)+'  '+r.name+'   '+r.mps+' m/s';ctx.font='600 13px "Microsoft YaHei",sans-serif';
   let tw=ctx.measureText(lab).width+24,tx=Math.min(w-tw-12,Math.max(12,x+32)),ty=y-83;
   if(ty<64)ty=y+36;ty=Math.min(ty,h-95);
   if(x<0||y<0||x>w||y>h)continue;
   ctx.beginPath();ln([x,y],[tx+12,ty+16]);ctx.strokeStyle=col;ctx.lineWidth=1;ctx.stroke();
   ctx.fillStyle='#09151ff5';ctx.beginPath();ctx.roundRect(tx,ty,tw,32,5);ctx.fill();ctx.stroke();
   ctx.fillStyle=col;ctx.fillText(lab,tx+12,ty+21);
 }
}
function size(){
 if($('spatialPage').hidden)return;w=st.clientWidth;h=st.clientHeight;dpr=Math.min(devicePixelRatio||1,2);
 for(const c of [cv,bg]){c.width=Math.round(w*dpr);c.height=Math.round(h*dpr)}
 ctx.setTransform(dpr,0,0,dpr,0,0);invalidate();
}
function reset(){
 const r=rows[selected-1];zoom=1;yaw=-.31;pitch=.285;
 target=single?avg(r.corners[0],r.corners[6]):group==='桥塔'?[0,-23,236]:group==='承台'?[-60,-64,90]:group==='拱肋'?[0,0,325]:[0,0,208];invalidate();
}
function magnify(f){zoom=Math.max(.5,Math.min(8,zoom*f));invalidate()}
const local=e=>{let rect=cv.getBoundingClientRect();return [e.clientX-rect.left,e.clientY-rect.top]};
function hit(pt){
 let id=null,d=20;
 for(const v of hits)for(const p of [v.p,v.center]){
    let dist=Math.hypot(p[0]-pt[0],p[1]-pt[1]);if(dist<d){id=v.r.id;d=dist}
 }
 return id
}
let press=null;
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);press={p:local(e),yaw,pitch,target,pan:e.shiftKey||e.button===2}};
cv.oncontextmenu=e=>e.preventDefault();
cv.onpointermove=e=>{
 const p=local(e);
 if(!press){cv.style.cursor=hit(p)?'pointer':'grab';return}
 let dx=p[0]-press.p[0],dy=p[1]-press.p[1];if(Math.hypot(dx,dy)<3)return;
 if(press.pan)target=press.target.map((v,i)=>v+(-dx*X[i]+dy*Y[i])/scale);
 else {yaw=press.yaw-dx*.006;pitch=Math.max(-1.45,Math.min(1.57079,press.pitch+dy*.006))}
 invalidate()
};
cv.onpointerup=e=>{const p=local(e);if(press&&Math.hypot(p[0]-press.p[0],p[1]-press.p[1])<4){const id=hit(p);if(id)select(id)}press=null};
cv.onpointercancel=()=>press=null;
cv.addEventListener('wheel',e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.0013))},{passive:false});
$('plus').onclick=()=>magnify(1.3);$('minus').onclick=()=>magnify(1/1.3);
$('front').onclick=()=>{yaw=0;pitch=0;invalidate()};$('top').onclick=()=>{yaw=0;pitch=Math.PI*.5;invalidate()};
$('isolate').onclick=()=>{single=!single;$('isolate').setAttribute('aria-pressed',single);reset()};
$('home').onclick=()=>{single=false;$('isolate').setAttribute('aria-pressed',false);reset()};

for(const [region,col] of Object.entries(palette)){
 const opt=document.createElement('optgroup');opt.label=region;$('pick').append(opt);
 const line=document.createElement('div');line.className='line';line.style.setProperty('--accent',col);
 const tag=document.createElement('span');tag.textContent=region;tag.style.color=col;line.append(tag);
 $('sources').append(line);
 for(const r of rows.filter(v=>v.region===region)){
    let b=document.createElement('button');b.textContent=pad(r.id);b.dataset.id=r.id;b.title=r.name+' · '+r.mps+' m/s';
    b.onclick=()=>select(r.id);line.append(b);
    opt.append(new Option(pad(r.id)+'　'+r.name,r.id));
 }
}
function select(id){
 selected=Number(id);const r=rows[selected-1];let change=group!=='全部'&&group!==r.region;if(change)group=r.region;
 $('pick').value=selected;$('mps').textContent=r.mps;
 $('subset').textContent=r.region+' · '+pad(r.id);
 document.documentElement.style.setProperty('--accent',palette[r.region]);
 all('[data-g]').forEach(b=>b.classList.toggle('active',group===b.dataset.g));
 all('[data-id]').forEach(b=>b.classList.toggle('active',+b.dataset.id===selected));
 $('params').replaceChildren();
 for(let [k,v] of Object.entries(r.values)){
   if(k==='流速')continue;
   let el=document.createElement('div');el.append(k);let val=document.createElement('strong');
   val.textContent=v;
   if(!['相位','峰值消光'].includes(k)){let unit=document.createElement('small');unit.textContent=' m';val.append(unit)}
   el.append(val);$('params').append(el)
 }
 if(change||single)reset();else if(zoom>1.25){target=avg(r.corners[0],r.corners[6]);invalidate()}else invalidate(false);
}
$('pick').onchange=e=>select(e.target.value);
function step(dir){let a=filtered();select(a[(a.findIndex(r=>r.id===selected)+dir+a.length)%a.length].id)}
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);
all('[data-g]').forEach(b=>{
 if(b.querySelector('i'))b.querySelector('i').style.background=palette[b.dataset.g];
 b.onclick=()=>{group=b.dataset.g;single=false;$('isolate').setAttribute('aria-pressed','false');select(filtered().some(r=>r.id===selected)?selected:filtered()[0].id);reset()}
});
const movie=$('movie');let looping=false,segment=0;
function tab(film){
 $('spatialPage').hidden=film;$('moviePage').hidden=!film;
 $('film').classList.toggle('active',film);$('spatial').classList.toggle('active',!film);
 if(film){movie.play().catch(()=>{})}else{movie.pause();size()}
}
$('spatial').onclick=$('see').onclick=()=>tab(false);
$('watch').onclick=$('film').onclick=()=>tab(true);
const shots=all('[data-time]');
function readTime(){
 let t=movie.currentTime;
 if(looping&&!movie.paused&&(t>=segment+7||t<segment-.05)){movie.currentTime=segment;t=segment}
 const n=Math.min(420,Math.floor(t*30+.0001)+1);
 $('frame').textContent=String(n).padStart(3,'0')+' / 420';
 shots.forEach(b=>b.classList.toggle('active',+b.dataset.time===(t<7?0:7)));
}
movie.ontimeupdate=movie.onseeked=readTime;
movie.onended=()=>{if(looping){movie.currentTime=segment;movie.play().catch(()=>{})}};
shots.forEach(b=>b.onclick=()=>{segment=+b.dataset.time;movie.currentTime=segment;readTime();movie.play().catch(()=>{})});
function move(dir){movie.pause();let n=Math.max(0,Math.min(419,Math.floor(movie.currentTime*30+.0001)+dir));movie.currentTime=(n+.15)/30;segment=n<210?0:7;readTime()}
$('back').onclick=()=>move(-1);$('forth').onclick=()=>move(1);
$('slow').onclick=()=>{movie.playbackRate=movie.playbackRate===1?.5:1;$('slow').setAttribute('aria-pressed',movie.playbackRate===.5)};
$('loop').onclick=()=>{segment=movie.currentTime<7?0:7;looping=!looping;$('loop').setAttribute('aria-pressed',looping)};
window.addEventListener('keydown',e=>{
 if(e.target.tagName==='SELECT'||e.target===movie)return;
 if(['ArrowLeft','ArrowRight'].includes(e.key)){let dir=e.key==='ArrowLeft'?-1:1;e.preventDefault();if($('moviePage').hidden)step(dir);else move(dir)}
});
select(1);reset();size();new ResizeObserver(size).observe(st);
if(location.hash==='#film')tab(true);

