'use strict';
const $=s=>document.querySelector(s);
const groups=window.snowlineAssets;
const num=n=>String(n).padStart(2,'0');
const wrap=(n,total)=>((n%total)+total)%total;
const icon=id=>{const node=document.createElementNS('http://www.w3.org/2000/svg','svg');node.innerHTML='<use href="#'+id+'"/>';node.setAttribute('aria-hidden','true');return node};
const button=(target,name,action)=>{
  const b=document.createElement('button');b.type='button';b.textContent=name;b.onclick=action;
  target.append(b);return b;
};
function select(target,i){
  Array.from(target.children).forEach((b,k)=>b.setAttribute('aria-pressed',k===i));
  const tile=target.children[i];
  if(!tile||target.clientWidth>=target.scrollWidth)return;
  const rect=tile.getBoundingClientRect(),rail=target.getBoundingClientRect();
  if(rect.left<rail.left+4||rect.right>rail.right-4)target.scrollLeft+=rect.left-rail.left+(rect.width-rail.width)/2;
}
const videoFile=s=>/\.(mp4|webm)(\?|#|$)/i.test(s);
function thumb(b,path,badge){
  const t=document.createElement('div');t.className='thumb';
  if(path&&!videoFile(path)){
    const im=new Image();im.alt='';im.onerror=()=>im.replaceWith(icon('frame'));im.src=path;t.append(im);
  }else t.append(icon('frame'));
  if(badge)t.append(icon(badge));b.prepend(t);
}
const world=$('#world'),photo=$('#photo'),player=$('#motion'),grid=$('.grid'),box=$('#searchBox'),input=$('input');
let stage,group=0,index=0,variant=0,version=0,mode3=false,preferred3=true,noticeTimer,unavailable=false;
const byGroup=()=>groups[group];
const model=()=>byGroup().models?.[variant];
const with3=g=>!!g.models?.length&&!unavailable;
function notice(s){
  const el=$('#notice');clearTimeout(noticeTimer);el.hidden=false;el.textContent=s;
  noticeTimer=setTimeout(()=>el.hidden=true,4200);
}
function state(name,value){
  if(name==='detail'){
    document.body.classList.toggle('closeup',!!value);
    $('#focusPanel').hidden=!value;$('.gesture').hidden=!!value;
    $('#focusPanel span').textContent=value?.name||'';
    const k=value?byGroup().slides.findIndex(s=>s.label===value.slide):-1;
    $('#detailLink').hidden=k<0;
    $('#detailLink').onclick=()=>switchMode(false,k);
  }else if(name==='lost'){
    unavailable=true;switchMode(false);notice('图形设备暂不可用，已切换到影像');
  }else $('#'+name).setAttribute('aria-pressed',!!value);
}
function remember(){
  const hash=mode3?'#3d-'+model().id:'#'+(group+1)+'-'+(index+1);
  if(location.hash!==hash)history.replaceState(null,'',hash);
}
function heading(){
  const g=byGroup(),m=mode3?model():null;
  $('h1').textContent=m?.name||g.subtitle;
  $('h1').classList.toggle('long',$('h1').textContent.length>8);
  $('h2').textContent=m?.caption||g.title;
  $('#code').textContent=num(group+1)+'  /  '+g.tag.split(' / ')[0];
  $('#summary').textContent=(m&&g.brief)||g.description;
  $('#hint').textContent=m?.pins?.length?' · 点标记聚焦':'';
  document.title=(m?.name||g.name)+' · 雪线巨拱';
  const variants=$('.variants');variants.replaceChildren();variants.hidden=!m||g.models.length<2;
  if(!variants.hidden){
    g.models.forEach((entry,i)=>button(variants,entry.name,()=>{if(variant!==i){variant=i;switchMode(true)}}));
    select(variants,variant);
  }
}
function show(i){
  const slides=byGroup().slides;
  player.pause();
  $('#prev').disabled=$('#next').disabled=slides.length<2;
  if(!slides.length){
    photo.hidden=player.hidden=$('#full').hidden=true;
    $('#empty').hidden=false;$('output').textContent='00 / 00';$('strong').textContent='';index=0;remember();return;
  }
  index=wrap(i,slides.length);
  const {label,src,poster}=slides[index];
  const video=videoFile(src);
  $('#full').hidden=false;
  $('#empty').hidden=true;player.hidden=!video;photo.hidden=video;
  if(video){
    player.poster=poster||'';player.src=src;player.setAttribute('aria-label',label);
  }else{
    photo.src=src;photo.alt=label;
  }
  $('#full').href=src;$('#full').textContent=video?'原片':'原图';$('#full').append(icon('out'));
  $('output').textContent=num(index+1)+' / '+num(slides.length);
  $('strong').textContent=label;
  select(grid,index);remember();
}
function onMissing(){
  if(mode3||this.hidden)return;
  this.hidden=true;$('#empty').hidden=false;$('#full').hidden=true;
}
photo.onerror=player.onerror=onMissing;
async function switchMode(use3,slide=index){
  const stamp=++version;
  mode3=!!(use3&&with3(byGroup()));
  player.pause();
  stage?.pause();
  document.body.classList.toggle('mode3',mode3);
  $('#mode3').disabled=!with3(byGroup());
  $('#mode3').title=$('#mode3').disabled?'本组当前提供影像审片':'查看立体模型';
  $('#mode3').setAttribute('aria-pressed',mode3);
  $('#mode2').setAttribute('aria-pressed',!mode3);
  $('#keys').textContent=mode3?'切换资产':'切换画面';
  document.body.classList.remove('closeup');
  $('#focusPanel').hidden=true;$('.gesture').hidden=false;
  $('#still').hidden=$('.review').hidden=mode3;
  world.hidden=!mode3;world.style.visibility='hidden';
  $('#busy').hidden=!mode3;
  $('#notice').hidden=true;
  heading();
  if(!mode3){show(slide);return}
  remember();
  try{
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    if(version!==stamp)return;
    if(!stage){
      try{stage=new window.SnowlineStage(world,state)}
      catch(error){unavailable=true;throw error}
    }
    if(!await stage.load(model())||stamp!==version)return;
    world.style.visibility='visible';$('#busy').hidden=true;
  }catch(e){
    if(stamp!==version)return;
    console.warn('3D 预览不可用',e);
    switchMode(false);notice('模型暂时不可用，已切换到影像');
  }
}
function openGroup(i,j=0,use3=preferred3,v=0){
  group=wrap(i,groups.length);index=j;variant=v;
  const g=byGroup();select($('nav'),group);
  const links=$('.links');links.replaceChildren();grid.replaceChildren();grid.scrollLeft=0;
  for(const {label,href} of g.links||[]){
    const a=document.createElement('a');a.href=href;
    const file=/\.(blend|glb|zip)$/i.test(href);
    if(file)a.download='';else {a.target='_blank';a.rel='noopener'}
    a.append(icon(file?'down':'out'),label);
    links.append(a);
  }
  g.slides.forEach(({label,src,poster},i)=>{
    const b=button(grid,label,()=>show(i));b.title=label;thumb(b,poster||src,videoFile(src)?'play':null);
  });
  return switchMode(use3,j);
}
function expand(){
  const on=document.body.classList.toggle('immersive');
  $('#expandView').setAttribute('aria-label',on?'退出沉浸':'沉浸查看');
  $('#expandView').setAttribute('aria-pressed',on);
  $('#expandView use').setAttribute('href',on?'#close':'#expand');
  select($('nav'),group);select(grid,index);
}
groups.forEach((g,i)=>{
  const b=button($('nav'),g.name,()=>openGroup(i));b.dataset.order=num(i+1);
  b.title=g.name+' · '+g.slides.length+' 个预览';
  thumb(b,g.cover||g.slides[0]?.poster||g.slides[0]?.src,g.models?.length?'cube':null);
});
$('#total').textContent=num(groups.length);
$('#mode3').onclick=()=>{preferred3=true;if(!mode3)switchMode(true)};
$('#mode2').onclick=()=>{preferred3=false;if(mode3)switchMode(false)};
$('#back').onclick=()=>openGroup(group-1);
$('#forward').onclick=()=>openGroup(group+1);
$('#prev').onclick=()=>show(index-1);
$('#next').onclick=()=>show(index+1);
$('#expandView').onclick=expand;
photo.onclick=()=>{if(!moved)expand()};
for(const key of ['wire','night','auto'])$('#'+key).onclick=()=>stage?.toggle(key);
$('#return').onclick=$('#home').onclick=()=>stage?.home();
function results(){
  const list=$('.results');list.replaceChildren();
  const query=input.value.trim().toLowerCase();
  groups.forEach((g,i)=>{
    const m=g.models?.findIndex(m=>m.name.toLowerCase().includes(query))??-1;
    const s=g.slides.findIndex(s=>s.label.toLowerCase().includes(query));
    const match=m>=0||[g.name,g.title,g.keywords,g.subtitle,g.tag,g.description].join(' ').toLowerCase().includes(query);
    if(!match&&s<0)return;
    const b=button(list,g.name,()=>{box.close();openGroup(i,match?0:s,match&&with3(g),Math.max(0,m))});
    b.prepend(icon(match&&with3(g)?'cube':'frame'));
    const sub=document.createElement('small');sub.textContent=match?g.title:g.slides[s].label;b.append(sub);
  });
  if(!list.childElementCount)list.textContent='没有找到匹配的资产';
}
$('#find').onclick=()=>{input.value='';results();box.showModal();input.focus()};
input.oninput=results;
$('form').onsubmit=e=>{e.preventDefault();if(e.submitter?.value==='close')box.close()};
input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();$('.results button')?.click()}};
box.onclick=e=>{if(e.target===box)box.close()};
let swipe,moved=false;
photo.onpointerdown=e=>{swipe=e.clientX;moved=false};
photo.onpointerup=e=>{
  if(Math.abs(swipe-e.clientX)>46){
    show(index+(swipe>e.clientX?1:-1));
    moved=true;
  }
};
document.addEventListener('keydown',e=>{
  if(box.open||e.ctrlKey||e.metaKey||e.altKey||e.target.tagName==='VIDEO')return;
  if(e.key==='Escape'){
    if(document.body.classList.contains('immersive'))expand();
    else if(mode3)stage?.home();
  }else if(e.key==='/'){e.preventDefault();$('#find').click()}
  else if(/^[0-9]$/.test(e.key)){const i=(Number(e.key)||10)-1;if(groups[i])openGroup(i)}
  else if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    e.preventDefault();const n=e.key==='ArrowRight'?1:-1;
    if(mode3||e.shiftKey)openGroup(group+n);else show(index+n);
  }else if(e.key.toLowerCase()==='f')expand();
  else if(mode3&&stage){
    if(e.key.toLowerCase()==='r')stage.home();
    if(e.key==='+'||e.key==='=')stage.magnify(1.22);
    if(e.key==='-')stage.magnify(1/1.22);
  }
});
function route(){
  const hash=location.hash.slice(1);
  if(hash.startsWith('3d-')){
    const id=hash.slice(3),g=groups.findIndex(g=>g.models?.some(m=>m.id===id));
    if(g>=0){preferred3=true;return openGroup(g,0,true,groups[g].models.findIndex(m=>m.id===id))}
  }
  const [g,i]=hash.split('-').map(Number);
  preferred3=!groups[g-1];
  return openGroup(groups[g-1]?g-1:0,Number.isSafeInteger(i)&&i>0?i-1:0,preferred3);
}
window.addEventListener('hashchange',route);route();
