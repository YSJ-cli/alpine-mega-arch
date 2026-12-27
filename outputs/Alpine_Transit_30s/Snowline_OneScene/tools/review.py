"""Offline proof sheet. Read only completed local Blender renders with matching receipts."""
import json,hashlib,os,sys,csv,html,datetime as dt,io,math
from pathlib import Path
from PIL import Image, ImageStat
R=Path(__file__).resolve().parents[1];V=R/'review';I=R/'stage';H=Path('D:/Snowline-Centre-8101583/review/HANDOFF_1K.json')
assert R==Path('D:/Snowline-Final-1K-8101583')==Path.cwd()
def rd(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 assert p.resolve().is_relative_to(R);tmp=p.with_suffix(p.suffix+'.part');tmp.write_bytes(s.encode('utf8') if isinstance(s,str) else s);tmp.replace(p)
def obj(p,d):write(p,json.dumps(d,ensure_ascii=False,indent=2))
def esc(s):return html.escape(str(s))
h=rd(H);a=rd(h['source']['main']);w=rd(h['source']['freight']);accept=V/'acceptance.json'
validated=accept.exists() and rd(accept)['handoff_sha256']==sha(H)
look=rd(V/'visual.json') if (V/'visual.json').is_file() else {}
frames={'S01':78,'S02':31,'S02B':234,'S03':40,'S04':33,'S05':75,'S06':72}
names={'S01':'风口的探险者','S02':'塔冠与桥索','S02B':'侧望雪脊','S03':'擦过栏杆','S04':'穿拱','S05':'机库里的 Atlas','S06':'雪线与机群'}
notes={'S01':'V3 探险者衣料、三件围巾网格和体表附雪。原工程 Oxygen 天光、Stormlight 和 17 组 VDB 密度数据。', 'S02':'48 mm 塔冠机位。沿用锁股钢索、铸造塔身和风化钢板材质，保留体积冷雾。','S02B':'V5 侧望机位。核对舱盖反射、撞雪与融水、探险者可辨性。','S03':'项目 Raptor PBR 机身，原位栏杆采用镀锌钢。以原航线最近点定格。','S04':'24 mm 原推轨机位，PBR 机翼、涂层与尾喷。按原穿拱姿态定格。','S05':'38 mm 机库机位。保留 Atlas B 涂层与玻璃，加宽面冷色反射光。','S06':'原 M06 远景机位，保留雪脊、Atlas 与四架 PBR 飞机的直线航迹取样。', 'T05':'核对锁股钢索、车顶积雪和桥面空气透视。','T06':'核对车身漆面、窗玻璃、轮胎与迎风侧积雪。','T08':'核对罐车金属的粗糙反射和湿路接触阴影。','T09':'西桥 586 原机位。核对双肋落脚、门楣、路面与中央车道透光。近景仅供参考。','T12':'东门出口。核对逆光下车身边缘、道路反射与阴影过渡。'}
if (V/'notes.json').exists():notes.update(rd(V/'notes.json'))
timeline=rd(V/'one_scene.json')['shots'] if (V/'one_scene.json').is_file() else {}
items=[];hashes=set();tech=[]
scope=rd(V/'scope.json');held=scope['held'];queue=rd(V/'queue.json') if (V/'queue.json').is_file() else {}
for sh in h['shots']:
 k=sh['id'];f=frames.get(k);grp=k[0];log=I/(k+'.json');jpeg=I/(k+'.jpg');m=rd(log) if log.exists() else {};src=m.get('source',{});src=src if isinstance(src,dict) else {}
 if grp=='S':
  cut=next(q for q in a['cuts'] if q['shot']==k);f=src.get('F',f);g=(cut['start']+f) if f else None
  label=f'F{f:03d} · G{g:04d}' if f else '待核 V5 侧望帧';source=src.get('source',m.get('blender_frame'));name=names[k]
 else:
  seg=next(q for q in w['segments'] if 'T'+q['shot']==k);g=sh['reference_G'];f=g-seg['G_in']+1;source=sh['reference_scene_frame'];label=f'G{g:04d} · {sh["scene"]} / {source}';name=sh['name']
 if k in timeline:label+=f" · 主工程 {timeline[k]['frame']}"
 row=dict(id=k,group=grp,name=name,frame=label,F=f,G=g,source=source,focus=sh['focus'],materials=notes[k],status='待渲染' if not m else '待实测',visual='未验',file='',bytes=None,sha256='')
 if k in held:
  row.update(status='已暂停，等待明确放行',frame='新航线已登记 · 主工程 474',F=None,G=None,source=None,materials='新航线已登记，等待明确放行。',focus='暂停制作，待上游明确放行。')
  items.append(row);continue
 if k in queue.get('errors',{}):row['status']='待复核'
 elif k in scope['order']:row['status']='已排队' if not m else '待实测'
 if k in scope['order'] and m.get('build')!=scope.get('revision'):
  row['status']='待复核' if k in queue.get('errors',{}) else ('新版制作中' if k==queue.get('submitted') else '新版待渲染')
  items.append(row);continue
 if k=='S02':row['visual']='用户指定的建筑与环境基准'
 if k in timeline:
  row['timeline_frame']=timeline[k]['frame'];row['editor']='Snowline_OneScene.blend'
  row['project_sha256']=m.get('project_sha256','')
  row['render_origin']='单场景主工程' if m.get('project_sha256') else '合并前留存单帧'
 if k.startswith('T'):row['materials']='S02 原塔身、锚具、桥索、山体和 Oxygen 天光。保留车道、车流与机位。'
 if k in ('S03','S04','S06'):row['materials']='S02 统一场景。原航线，消光涂层、氧化金属与短尾喷。'
 if validated and jpeg.is_file() and m.get('finished') and m.get('sha256')==sha(jpeg):
  assert m['shot']==k and m['engine']=='CYCLES' and not m['gpu'] and m['device']=='CPU' and m['priority']==64 and len(m['cores'])==2 and m['material_override']==False
  assert f and g and m['sha256'] not in hashes
  if grp=='T':assert abs(m['blender_frame']-src.get('timeline_frame',source))<.001
  if grp=='S' and k!='S02B':assert src['G']==g and src['camera_error_m']<.001 and len(m['grids'])==17 and all('density' in v for v in m['grids'].values())
  assert jpeg.stat().st_size==m['bytes'] and 0<m['bytes']<1000000
  with Image.open(jpeg) as im:
   assert im.size==(1024,576) and im.format=='JPEG' and im.mode=='RGB';im.load();st=ImageStat.Stat(im);lum=im.convert('L');hist=lum.histogram()
   def pct(hist,q):
    n=sum(hist)*q
    for j,count in enumerate(hist):
     n-=count
     if n<=0:return j
   levels=[pct(hist,q) for q in [.05,.5,.95]];assert levels[2]-levels[0]>10 and max(st.stddev)>4
   if k=='T09':
    roi=tuple(round(v*.8) for v in h['tower']['views']['wide']['roi']);z=lum.crop(roi).histogram();row['portal']={'roi':roi,'p05_50_95':[pct(z,q) for q in [.05,.5,.95]],'near_black_fraction':round(sum(z[:9])/sum(z),4)}
  hashes.add(m['sha256']);tag='F%03d'%f if grp=='S' else 'G%04d'%g
  path=R/grp/(k+'_'+tag+'_1K.jpg')
  if not path.is_file() or sha(path)!=m['sha256']:write(path,jpeg.read_bytes())
  assert sha(path)==m['sha256']
  note=look.get(k,{})
  if note.get('sha256')==m['sha256']:row['visual']=note['review']
  row.update(status='技术通过',file=path.relative_to(R).as_posix(),bytes=m['bytes'],sha256=m['sha256'],resolution=[1024,576],luma_p05_50_95=levels,mean_rgb=[round(v,2) for v in st.mean],render_sec=m['render_sec'],camera=m['camera'],lens_mm=round(m['lens'],4),source_blend=m['blend'],blender_frame=m['blender_frame'],receipt='stage/'+k+'.json',light=m['world'],exposure=round(m['exposure'],4),view=m['view'],max_samples=m['samples_max'])
  tech.append(m['sha256']+'  '+row['file'])
 items.append(row)
batch_frames={'S02B':474,'S06':1002,'T05':1130,'T06':1249,'T08':1356,'T12':1632}
batch_sha='e44205730fa9912455079e11c8b80bec7ccad01dbb963b0da334ab8f17d965f3'
for it in items:
 k=it['id'];it['batch_requested']=k in batch_frames;it['batch_ok']=False
 if not it['file']:continue
 if k in batch_frames:
  rec=rd(R/it['receipt']);ss=rec['source'];expected=batch_frames[k]
  assert rec.get('project_sha256')==batch_sha and Path(rec['blend'])==R/'Snowline_OneScene.blend' and rec['blender_frame']==expected and ss['timeline_frame']==expected and rec['camera']==timeline[k]['camera'],k
  assert rec['scene_name']==rd(V/'one_scene.json')['scene'] and rec['material_override']==False and rec['world']=='Oxygen' and rec['materials']>0 and rec['lights']>0,k
  if k=='S02B':
   audit=ss['postprocess']['audit'];assert audit['contacts']==294 and audit['bursts']==12 and audit['refraction_px']>0 and audit['protected_leak']==audit['air_leak']==audit['hud_leak']==0
   it['materials']='主工程座舱和风挡，Oxygen 天光。按 F234 重算撞雪、融水、折射和风雪。';it['focus']='侧望探险者、舱盖透光和雪粒层次。'
  elif k=='S06':assert len(ss['aircraft']['instances'])==4
  else:assert len(ss['fleet'])==(23 if k=='T12' else 15) and ss['vehicle']=='Unit 313'
  it['batch_ok']=True;it['render_origin']='本轮补渲 · 单场景主工程'
 elif it.get('project_sha256'):it['render_origin']='单场景主工程 · 加长段接入前'
 elif k in scope['retained']:it['render_origin']='用户锁定 · 合并前留存'
 else:it['render_origin']='合并前留存单帧'
obj(V/'batch.json',dict(project='Snowline_OneScene.blend',sha256=batch_sha,requested=batch_frames,completed=[x['id'] for x in items if x['batch_ok']],held=list(held)+['S02B_V5_LONG'],visual='待用户审片',items=[x for x in items if x['batch_requested']]))
assert len(items)==12
now=dt.datetime.now().astimezone().isoformat(timespec='seconds');count=len(tech)
obj(V/'manifest.json',dict(title='雪线巨拱 · 带材质定稿候选，未定稿',revision=h['revision'],updated=now,accepted_inputs=validated,verified_frames=count,items=items,limits=h['limits']))
write(V/'SHA256SUMS.txt','\n'.join(tech)+'\n');csvfile=io.StringIO();fields=['id','name','frame','source','timeline_frame','render_origin','project_sha256','blender_frame','camera','lens_mm','file','resolution','bytes','sha256','status','visual','materials','focus','source_blend','receipt'];writer=csv.DictWriter(csvfile,fields,extrasaction='ignore');writer.writeheader();writer.writerows(items);write(V/'frames.csv','\ufeff'+csvfile.getvalue())
md=['# 雪线巨拱 · 带材质定稿候选，未定稿','',f'实测 {count}/12 · {now} · main 8101583','','主片 F、G 均从 1 起。货车 G 沿用 R4 从 0 起，01 和 02 为原西桥和东桥的帧号标记。编辑统一使用主工程帧。','','| 镜号 | 镜名 | 帧位 | 图片 | 技术 | 视觉 |','|---|---|---|---|---|---|']
for q in items:md.append('| '+' | '.join(str(v) for v in [q['id'],q['name'],q['frame'],q['file'] or '—',q['status'],q['visual']])+' |')
md.extend(['','S02B 仅放行正式段 F234 单帧，V5 加长备选停渲。','未验项包括动态连续性、风向随时间变化、运动模糊连续性和用户最终签认。','Blender 5.2.4 打开较新 503.31 工程有兼容性警告。未回存源工程。'])
write(V/'checklist.md','\n'.join(md))
page=(R/'tools/review.html').read_text('utf8').replace('@DATA@',json.dumps(items,ensure_ascii=False).replace('</','<\\/')).replace('@COUNT@',str(count)).replace('@STAMP@',now).replace('@AUDIT@','<a href="review/acceptance.json">交接校验 ↗</a>' if validated else '交接校验中')
if not held:page=page.replace('S02B 与 S03 保留原航线，原切点位置差 319.471 米。','S02B 使用新版航线第 234 帧，S03 沿用原航线。V5 加长段停渲。')
if held:
 page=page.replace('技术通过　','S02B 已暂停　·　技术通过　').replace('S02B 与 S03 保留原航线，原切点位置差 319.471 米。','S02B 新航线已登记，等待明确放行。S03 采用原航线 F040。')
if (R/'Snowline_OneScene.blend').exists() and (V/'one_scene.json').exists():
 page=page.replace('<footer>','<footer><a href="Snowline_OneScene.blend">唯一编辑工程 ↗</a><a href="review/one_scene.md">切镜与编辑 ↗</a><a href="review/one_scene.json">联动验证 ↗</a>')
page=page.replace('<footer>', '<footer><a href="review/queue.json">当前队列 ↗</a>')
def compare():
 old=R/'archive/before-unification/T/T09_G0711_1K.jpg'
 assert old.stat().st_size<1000000 and sha(old)==rd(R/'archive/before-unification/stage/T09.json')['sha256']
 by={q['id']:q for q in items};t=by['T09'];new=t['file'];ref=by['S02']['file'];assert ref
 audit=V/'surface_audit.json';d=rd(audit) if audit.exists() else {}
 report='共用工程的材质和灯光复核中。'
 if d.get('pass'):report=f"复核通过 · {d['node_graphs_tested']} 份材质、{d['source_bindings_tested']} 个建筑构件和 {d['lights_checked']} 盏原灯光。画面质感待确认。"
 elif d:report='共用工程的复核记录中有差异，待排查。'
 if new:report+=f"　T09 新图 {t['bytes']:,} 字节。"
 cmp=dict(reference=ref,previous=old.relative_to(R).as_posix(),new=new,report=report,audit=bool(d))
 write(R/'tower.html',(R/'tools/tower.html').read_text('utf8').replace('@COMPARE@',json.dumps(cmp,ensure_ascii=False)))
compare()
page=page.replace('<footer>','<footer><a href="tower.html">S02 与 T09 塔身对照 ↗</a>')
write(R/'index.html',page);print('REVIEW',count,'of 12',now)

