'use strict';
const $=q=>document.querySelector(q), $$=q=>Array.from(document.querySelectorAll(q));
const panel=$('#shelf'),group=$('#group'),frame=$('#frame'),img=$('#photo'),movie=$('#movie'),num=n=>String(n).padStart(2,'0');
let current=0,tab=0,list=[],dx=0,dy=0,down=null,zoom=false;
const memory=[{g:'',i:0},{g:'',i:0},{g:'',i:0},{g:'',i:0}];
function setView(id){
  for(const n of ['viewer','hangar','record'])$('#'+n).hidden=n!==id;
  $$('nav button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===id));
  if(id!=='viewer')movie.pause();
  if(id==='hangar')$('#hangar').src='hangar/index.html';
  else $('#hangar').removeAttribute('src');
  window.scrollTo(0,0);
}
$$('nav button').forEach(b=>b.onclick=()=>setView(b.dataset.view));
function move(){
  const mx=Math.max(0,(img.naturalWidth-frame.clientWidth)/2),my=Math.max(0,(img.naturalHeight-frame.clientHeight)/2);
  dx=Math.min(mx,Math.max(-mx,dx));dy=Math.min(my,Math.max(-my,dy));
  img.style.transform='translate('+dx+'px,'+dy+'px)';
}
function original(on){
  zoom=on&&!img.hidden;frame.classList.toggle('big',zoom);
  $('#zoomBtn').setAttribute('aria-pressed',zoom);$('#zoomBtn span').textContent=zoom?'适应窗口':'原像素';
  dx=dy=0;move();
}
function show(i,scroll=true){
  i=(list.length+i)%list.length;current=i;memory[tab].i=i;
  const a=list[i];movie.pause();movie.hidden=!a.video;img.hidden=a.video;original(false);
  if(a.video){movie.src=a.src;movie.poster=a.thumb;movie.setAttribute('aria-label',a.name)}
  else{movie.removeAttribute('src');movie.load();img.src=a.src;img.alt=a.name;img.classList.toggle('alpha',a.alpha)}
  $('#zoomBtn').hidden=a.video;$('#openBtn').href=a.src;$('#openBtn span').textContent=a.video?'原片':'打开';
  $('#where').textContent=a.group;$('#title').textContent=tab===3?a.phase+'　帧 '+String(a.frame).padStart(4,'0'):a.name;
  $('#light').hidden=!a.warn;
  if(tab===3){img.alt=a.group+' '+a.name;}

  $('#desc').textContent=a.detail.split('·')[0].trim();
  $('#dimensions').textContent=[a.dim,(a.type||a.src.split('.').pop()).toUpperCase(),...a.detail.split('·').slice(1).map(s=>s.trim())].join('   /   ');
  $('#count').innerHTML='<b>'+num(i+1)+'</b> / '+num(list.length);
  $$('.tile.active').forEach(x=>x.classList.remove('active'));
  let tile=$('#tile'+i);tile.classList.add('active');
  if(scroll&&panel.scrollHeight>panel.clientHeight+1) {
    let a=tile.getBoundingClientRect(),b=panel.getBoundingClientRect();
    if(a.bottom>b.bottom||a.top<b.top)panel.scrollTop+=a.top-b.top-panel.clientHeight*.38;
  }
  for(const b of $$('.float,.step button'))b.disabled=list.length<2;
}
function rebuild(){
  list=review.items.filter(a=>a.tab===tab&&(!group.value||a.group===group.value));
  const sections=new Map();panel.replaceChildren();
  list.forEach((a,i)=>{
    if(!sections.has(a.group)){
      const h=document.createElement('h3'),s=document.createElement('small');
      h.textContent=a.group;s.textContent=tab===3?(a.warn?'暮色未接入':''):num(list.filter(x=>x.group===a.group).length);h.classList.toggle('hot',!!a.warn);h.append(s);
      const cards=document.createElement('div');cards.className='grid';panel.append(h,cards);sections.set(a.group,cards);
    }
    const b=document.createElement('button');b.className='tile';b.id='tile'+i;b.title=a.name;
    const box=document.createElement('span');box.className='still';
    let t=new Image();t.loading='lazy';t.src=a.thumb;t.alt='';if(a.alpha||parseInt(a.dim)<parseInt(a.dim.split('×')[1])*1.25)t.className='contain';box.append(t);
    if(a.video)box.insertAdjacentHTML('beforeend','<i><svg><use href="#play"/></svg></i>');
    const caption=document.createElement('span');caption.textContent=a.name;
    b.append(box,caption);b.onclick=()=>{show(i,false);if(window.innerWidth<791&&innerHeight<520)window.scrollTo(0,0)};
    sections.get(a.group).append(b);
  });
  panel.scrollTop=0;show(memory[tab].i);
}
function switchTab(n){
  tab=n;panel.classList.toggle('film',n===3);const items=review.items.filter(a=>a.tab===tab);
  $$('.tabs button').forEach((b,i)=>b.setAttribute('aria-pressed',Number(b.dataset.tab)===tab));
  group.replaceChildren(new Option(['全部专项','全部资产','全部历史参考','正片全览　13 镜'][tab]+'  ·  '+items.length,''));
  for(const g of new Set(items.map(a=>a.group)))group.add(new Option(g+'  ·  '+items.filter(a=>a.group===g).length,g));
  group.value=memory[tab].g;rebuild();
}
group.onchange=()=>{memory[tab]={i:0,g:group.value};rebuild()};
$$('.tabs button').forEach((b,i)=>b.onclick=()=>switchTab(Number(b.dataset.tab)));
$('#prev').onclick=$('#bb').onclick=()=>show(current-1);
$('#next').onclick=$('#ff').onclick=()=>show(current+1);
$('#zoomBtn').onclick=()=>original(!zoom);
async function full(){
  try{if(document.fullscreenElement)await document.exitFullscreen();else if(frame.requestFullscreen)await frame.requestFullscreen();else window.open(list[current].src,'_blank','noopener')}
  catch{window.open(list[current].src,'_blank','noopener')}
}
$('#leave').onclick=$('#full').onclick=full;
window.addEventListener('resize',move);
document.addEventListener('keydown',e=>{
  if($('#viewer').hidden||e.target.matches('select,input,video')||e.shiftKey||e.ctrlKey||e.altKey||e.metaKey)return;
  const actions={arrowleft:()=>show(current-1),arrowright:()=>show(current+1),f:full,z:()=>original(!zoom),escape:()=>original(false)};
  const run=actions[e.key.toLowerCase()];if(run){e.preventDefault();run()}
});
img.onpointerdown=e=>{if(e.button!==0)return;down={x:e.clientX,y:e.clientY,dx,dy};img.setPointerCapture(e.pointerId)};
img.onpointermove=e=>{if(down&&zoom){dx=down.dx+e.clientX-down.x;dy=down.dy+e.clientY-down.y;move()}};
img.onpointercancel=()=>down=null;
img.onpointerup=e=>{
  if(!down)return;
  const x=e.clientX-down.x,y=e.clientY-down.y;down=null;
  if(Math.hypot(x,y)<6)original(!zoom);
  else if(!zoom&&Math.abs(x)>48&&Math.abs(x)>Math.abs(y))show(current+(x<0?1:-1));
};
const loaded=new Map(),all=review.frames;
function rows(){
  const tb=$('.idx');tb.replaceChildren();
  for(let i=0;i<39;i+=3){
    const tr=tb.insertRow();if(i>=24&&i<33)tr.className='hot';tr.insertCell().textContent=num(i/3+1);tr.insertCell().textContent=all[i].camera.split(' | ')[0];
    for(let j=i;j<i+3;j++){
      const r=all[j],cell=tr.insertCell(),a=document.createElement('a');a.href=film[j].src;a.target='_blank';a.rel='noopener';
      if(loaded.has(r.file)){a.href=loaded.get(r.file);a.target='_blank';a.rel='noopener'}
      a.textContent=String(r.frame).padStart(4,'0');a.title=loaded.has(r.file)?r.file:r.file.replace('.png','.jpg');const sm=document.createElement('small');sm.textContent=r.spp+' 采样';cell.append(a,sm);
    }
  }
}
$('#pick').onclick=()=>$('#files').click();
$('#files').onchange=async e=>{
 const files=Array.from(e.target.files);let skip=0;$('#pick').disabled=true;
 try{
  for(const [n,file] of files.entries()){
    $('#check').textContent='正在核对 '+(n+1)+' / '+files.length;
    const r=all.find(q=>q.file===file.name&&q.size===file.size);
    if(!r){skip++;continue}
    const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer()))).map(x=>x.toString(16).padStart(2,'0')).join('');
    if(h!==r.sha256){skip++;continue}
    if(loaded.has(r.file))URL.revokeObjectURL(loaded.get(r.file));
    loaded.set(r.file,URL.createObjectURL(file));
  }
  $('#check').textContent='已匹配 '+loaded.size+' / 39 张，点亮的帧号可看原图。本次跳过 '+skip+' 个不匹配的文件。';
 }catch{$('#check').textContent='当前浏览器无法完成验证，请在本机 Chrome 或 Edge 中打开。'}
 finally{rows();$('#pick').disabled=false;e.target.value=''}
};
function openStill(index){memory[3]={g:'',i:index}; setView('viewer');switchTab(3);show(index);}
function route(){const m=/^#f(\d{1,4})$/.exec(location.hash);const n=m?film.findIndex(a=>a.frame===Number(m[1])):-1;if(location.hash==='#lights')setView('record');else if(location.hash==='#flow'){memory[0].g='贴壁气流 V3';setView('viewer');switchTab(0)}else openStill(Math.max(0,n))}
$('#light').onclick=()=>setView('record');$('#check11').onclick=()=>openStill(31);
rows(); if(location.hash==='#lights')switchTab(3);route();window.addEventListener('hashchange',route);

