from pathlib import Path
import json,shutil,hashlib,zipfile,re
base=Path(__file__).resolve().parent
old=base.parent/'联合审片-4259322'; out=base.parent/'联合审片-5857916'; out.mkdir(exist_ok=True)
root=Path('D:/巨构查阅/制作交接-5857916'); repo=root/'outputs'; load=lambda f:json.loads(f.read_text('utf-8-sig')); read=lambda f:f.read_text('utf-8-sig')
idx=load(repo/'主片39张审看/审看索引.json')['records']; png=load(repo/'主片39张静帧PNG/静帧索引.json')['records'];plan=load(root/'work/Omini接班/公司续作_1228/frames.json'); obs=load(base/'灯光实测.json');assert len(idx)==len(png)==len(plan['frames'])==39
z=zipfile.ZipFile(root/'handoff/2026-12-28/checkpoints.zip')
for k in ['stage05-start.json','镜头复验/独立核验1.json','镜头复验/续专检过程.txt','build05_191602.log','optics.py','stage05.py','镜头复验/修后光学.py']:
 p=base/'档案摘录'/k;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(z.read('work/Omini接班/'+k))
control=load(base/'档案摘录/镜头复验/独立核验1.json'); build=load(base/'档案摘录/stage05-start.json'); assert plan['source_sha256']==build['in'];assert control['rig']==build['light']['rig']
assert obs['rear_mats']==0 and all(f['dusk'] is None for f in obs['frames'].values())
print('Observed',len(obs['frames']),set((f['sun'][0][1],f['sun'][0][2],f['lamps']) for f in obs['frames'].values()))
for f in [1180,1249,1377,1393,1498,1578]:
 a=obs['frames'][str(f)];assert a['sun'][0][1:3]==[4.8,10.0] and control['test'][str(f)][1:3]==[3.5,0.72]
for k in ['hangar','media','thumb']:
 if not (out/k).exists():shutil.copytree(old/k,out/k)
for k in ['frames.json','review.js','专项总览.jpg']:shutil.copy2(old/k,out/k)
shutil.copytree(base/'film',out/'film',dirs_exist_ok=True)
orig=json.JSONDecoder().raw_decode(read(old/'review.js').split('const review=')[1])[0];assert len(orig['items'])==252
names='风雪中的远望 桥塔与悬索 座舱穿山 飞越拱肋 桥面与塔基 雪幕下的平台 巨拱全景 车队俯拍 开路车侧掠 车队驶远 迎塔逆光 塔下会车 座舱越岭'.split()
extra=[]
for i,(r,a,b,c) in enumerate(zip(idx,png,plan['frames'],orig['frames'])):
 assert all(a[k]==b[k]==c[k]==r[k] for k in ['shot','sample','frame']) and a['sha256']==c['sha256'] and r['file']==a['file'][:-4]+'.jpg'
 j=i+1;n=r['shot']; f=r['frame'];p=out/f'film/{j:02}.jpg';assert 0<p.stat().st_size==r['size']<1000000 and hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==r['sha256'];assert obs['frames'][str(f)]['cam']==a['camera']
 tag='前中后'[i%3]+'段';flag=9<=n<=11; desc='暮色未接入' if flag else '合并实装';title=f'{tag} · {f:04}';
 extra.append(dict(tab=3,group=f'{n:02}　{names[n-1]}',name=title,detail=f'{desc} · {c["spp"]} 采样上限 · JPEG 审看副本',src=f'film/{j:02}.jpg',thumb=f'film/thumb/{j:02}.jpg',dim='2560 × 1440',alpha=False,video=False,shot=n,frame=f,phase=tag,warn=flag))
for i,label in enumerate(['鸟瞰修订','斜掠拱肋','双镜联看']):
 extra.append(dict(tab=0,group='贴壁气流 V3',name=label,detail='独立测试 · '+('14 秒' if i==2 else '7 秒')+' · 30 fps · 无声',video=True,alpha=False,src=f'film/flow{i}.mp4',thumb=f'film/thumb/flow{i}.jpg',dim='1920 × 1080'))
(out/'film.js').write_text('const film='+json.dumps(extra,ensure_ascii=False, separators=(',',':'))+';\nreview.items.push(...film);\n','utf8')
html=read(old/'index.html').replace('4259322','5857916').replace('<script src="viewer.js">','<script src="film.js"></script><script src="viewer.js">').replace('主片索引','灯光与帧号').replace('<div class="tabs"><button data-tab="0">专项<small>11','<div class="tabs"><button data-tab="3">正片<small>39</small></button><button data-tab="0">专项<small>14').replace('主片静帧索引','正片灯光与帧号').replace('2560 × 1440 无损 PNG','2560 × 1440 JPEG 审看副本').replace('下载原始索引','下载 PNG 索引').replace('制作机 · 贴壁气流 V3','专项 · 贴壁气流 V3').replace('已记录技术核验，视频未随分支交付。','可从专项分组查看三段测试片。').replace('本机暂未载入原图','点帧号打开 JPEG 审看图。无损 PNG 留在制作机。').replace('本机版 · 5857916','本机版 · 5857916')
html=re.sub(r'<p>制作机已完成 39 张.*?</p>', '''<section class="lightnote"><h2>09–11 镜仍是日光版</h2><p>这 39 张来自《合并实装》。第 09 至 11 镜应在第 1180 帧切入暮色，第 1579 帧恢复日光。当前工程没有这次切换。第 11 镜的光心右移和车背压暗也未接入。</p><div class="pair"><div><b>本批画面</b>10° 冷色日光　强度 4.8</div><div><b>独立测试记录</b>3.5° 暮色　强度 0.72</div></div><p>两盏营地暖灯已是每盏 52.92 W。暮色方案只通过了独立测试，《实装 05》在保存前报错。当前没有同机位的暮色成图。下方帧号对应本批画面，第 06–13 镜采样上限为 1。</p><button class="outline" id="check11">查看第 11 镜 · 第 1486 帧 →</button></section>''',html)
html=html.replace('<div class="tool">','<div class="tool"><button id="light" hidden>灯光差异</button>').replace('</style>','''
:root{--rail:clamp(344px,27vw,475px)}.film .grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.film .tile span:last-child{font:12px/1.5 "Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;text-align:center}.film h3 small{margin-left:auto}.film h3.hot small,#light,.hot td:first-child{color:var(--warm)}.film h3:after{display:none!important}.film h3{letter-spacing:.4px}.film h3.hot small{font:11px "Microsoft YaHei",sans-serif}#light{border:1px solid #685237;padding:4px 9px;min-height:28px;white-space:nowrap}.tabs small{margin-left:3px}.lightnote{margin:24px 0 18px;padding:20px 24px;background:var(--panel);border-left:3px solid var(--warm)}#record .lightnote h2{margin:0 0 10px;color:var(--warm)}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0;font-size:17px}.pair b{display:block;color:var(--muted);font-size:12px;font-weight:400;margin-bottom:4px}.lightnote button{margin-top:12px}.hot{background:#ffffff03}.idx a{display:inline-block;padding:3px 0}.idx a:hover{color:#fff}#viewer:has(.film) #dimensions{font-variant-numeric:tabular-nums}.film h3{scroll-margin:15px}
@media(max-width:790px){.film .tile span:last-child{font-size:11px}.film .grid{gap:9px}#light{font-size:11px;padding:3px 5px}.pair{grid-template-columns:1fr;gap:12px}.lightnote{padding:14px}.crumb>span:first-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.crumb{gap:4px}.brand small{padding-left:8px}.tabs button{font-size:13px}.hd{gap:4px}#theater:has(#light:not([hidden])) .crumb i,#theater:has(#light:not([hidden])) #desc{display:none}#dimensions{line-height:1.5}nav button{gap:4px}}
@media(max-width:390px){.brand small{display:none}header{padding-inline:12px}.tabs{padding-inline:8px}.tool button,.tool a{min-width:28px}.meta p{font-size:10px}.film .grid{gap:7px}}
@media(max-height:520px) and (orientation:landscape){.film .tile span:last-child{font-size:10px}.film .grid{gap:6px}#light{font-size:11px}.brand small{display:none}}
</style>''')
(out/'index.html').write_text(html,'utf8')
js=read(old/'viewer.js').replace("{g:'',i:0}];","{g:'',i:0},{g:'',i:0}];").replace("a.src.split('.').pop().toUpperCase()","(a.type||a.src.split('.').pop()).toUpperCase()").replace("$('#where').textContent=a.group;$('#title').textContent=a.name;","""$('#where').textContent=a.group;$('#title').textContent=tab===3?a.phase+'　帧 '+String(a.frame).padStart(4,'0'):a.name;
  $('#light').hidden=!a.warn;
  if(tab===3){img.alt=a.group+' '+a.name; if(scroll&&panel.scrollHeight>panel.clientHeight)panel.scrollTop=panel.scrollTop;}
""").replace("h.textContent=a.group;s.textContent=num(list.filter(x=>x.group===a.group).length);","h.textContent=a.group;s.textContent=tab===3?(a.warn?'暮色未接入':''):num(list.filter(x=>x.group===a.group).length);h.classList.toggle('hot',!!a.warn);").replace("tab=n;const items", "tab=n;panel.classList.toggle('film',n===3);const items").replace("i===tab));","Number(b.dataset.tab)===tab));").replace("'全部历史参考'][tab]","'全部历史参考','正片全览　13 镜'][tab]").replace('()=>switchTab(i)','()=>switchTab(Number(b.dataset.tab))').replace("const tr=tb.insertRow();", "const tr=tb.insertRow();if(i>=24&&i<33)tr.className='hot';").replace("a=document.createElement(loaded.has(r.file)?'a':'span');","a=document.createElement('a');a.href=film[j].src;a.target='_blank';a.rel='noopener';").replace("a.title=r.file;","a.title=loaded.has(r.file)?r.file:r.file.replace('.png','.jpg');").replace("rows();switchTab(0);", """function openStill(index){memory[3]={g:'',i:index}; setView('viewer');switchTab(3);show(index);}
function route(){const m=/^#f(\\d{1,4})$/.exec(location.hash);const n=m?film.findIndex(a=>a.frame===Number(m[1])):-1;if(location.hash==='#lights')setView('record');else if(location.hash==='#flow'){memory[0].g='贴壁气流 V3';setView('viewer');switchTab(0)}else openStill(Math.max(0,n))}
$('#light').onclick=()=>setView('record');$('#check11').onclick=()=>openStill(31);
rows(); if(location.hash==='#lights')switchTab(3);route();window.addEventListener('hashchange',route);""").replace(' if(scroll&&panel.scrollHeight>panel.clientHeight)panel.scrollTop=panel.scrollTop;','')
(out/'viewer.js').write_text(js,'utf8');print(out,len(extra))

