from pathlib import Path
import sys, json, hashlib, csv, subprocess as sp, datetime as dt, os
from PIL import Image
from collections import Counter
import numpy as np
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');V=R/'review'
def rd(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(name,content):
 p=V/name;t=p.with_suffix('.part');t.write_text(content,'utf8');t.replace(p)
m=rd(V/'manifest.json');a=rd(V/'acceptance.json');h=rd(a['handoff']);assert a['handoff_sha256']==sha(a['handoff']) and sha(h['tower']['model'])==a['tower']
assert sha(h['source']['master'])==a['master']
for p,rec in rd(V/'inputs.json')['assets'].items():assert Path(p).stat().st_mtime_ns==rec['mtime'] and sha(p)==rec['sha256'],p
refs={r['sha256'] for s in rd(h['source']['freight'])['segments'] for r in s['references']}
keys=[i['id'] for i in h['shots']];assert keys==[i['id'] for i in m['items']] and len(keys)==len(set(keys))==12
results={};files=set();digests=set();review=[]
for row in m['items']:
 k=row['id'];f=row.get('file')
 if not f:continue
 p=R/f;d=rd(R/row['receipt']);src=d['source'];assert p.parent==R/k[0] and p.name.startswith(k+'_')
 assert d['shot']==k and row['G']==src['G'] and row['F']==src['F'] and abs(d['blender_frame']-src.get('timeline_frame',src['source']))<.001
 assert src['camera_error_m']<.001 and src['rotation_dot']>.999999 and d['cores']==[14,15] and d['device']=='CPU'
 assert 0<p.stat().st_size==row['bytes']==d['bytes']<1000000 and sha(p)==row['sha256']==d['sha256'] and d['sha256'] not in refs|digests
 digests.add(d['sha256']);files.add(f)
 with Image.open(p) as im:
  assert im.size==(1024,576) and im.format=='JPEG';im.load();rgb=np.array(im,dtype=np.float32)
 y=rgb@np.array([.2126,.7152,.0722],dtype=np.float32)
 def stats(z):return dict(p05_50_95=np.percentile(z,[5,50,95]).round(2).tolist(),mean=round(float(z.mean()),2),black_percent=round(float((z<=8).mean())*100,3),clipped_percent=round(float((z>=250).mean())*100,3))
 diag=dict(frame=stats(y),camera_error_m=src['camera_error_m'],magenta_pixel_count=int(((rgb[:,:,0]>195)&(rgb[:,:,1]<50)&(rgb[:,:,2]>190)).sum()),bytes=p.stat().st_size,sha256=d['sha256'])
 if k=='S01':
  assert len(src['scarf'])==3 and src['crystals']==[3200,240]
  diag['scarf_bounds']=stats(y[187:291,134:469]);diag['tower_bounds']=stats(y[240:346,561:668]);diag['zones_rgb']=[z.mean((0,1)).round(2).tolist() for z in np.array_split(rgb,3,axis=1)]
 if k=='S02B':
  au=src['postprocess']['audit'];assert src['F']==234 and au['contacts']==294 and au['bursts']==12 and au['hud_leak']==au['air_leak']==au['protected_leak']==0 and au['refraction_px']>0 and au['min_dx_1280']>0
  diag['canopy']=au
 if k in ('S03','S04','S06'):
  air=src['aircraft'];assert sha(air['asset'])==air['sha256'] and air['group']=='F22 / Raptor PBR' and all(t['translation_error_m']<.001 and t['quaternion_dot']>.999999 for t in air['instances']);diag['jets']=len(air['instances'])
 if k[0]=='T':
  assert src['tower']['sha256']==a['tower'] and src['source']==a['checks'][k]['source'] and sha(src['source_blend'])==src['source_sha256'];diag['fleet_size']=len(src['fleet']);diag['centre_materials']=src['lighting']['rebound_centre']
 if k=='T09':
  assert (d['camera']==h['tower']['views']['wide']['camera'] or d['camera'].startswith('T09 |')) and src['source']==586 and row['G']==711
  x1,y1,x2,y2=row['portal']['roi'];roi=y[y1:y2,x1:x2];diag['portal']=stats(roi);diag['lintel']=stats(y[y1-4:y1+3,x1:x2]);diag['portal_row_medians']=np.median(roi,axis=1).round(1).tolist()
  if diag['portal']['black_percent']>15 or np.ptp(np.percentile(roi,[5,95]))<12 or diag['lintel']['black_percent']>30:review.append(k+' 门洞或门楣有过暗风险')
 if diag['magenta_pixel_count']>100 or diag['frame']['black_percent']>20 or diag['frame']['clipped_percent']>8:review.append(k+' 需要排查异常颜色或曝光')
 results[k]=diag
assert files=={p.relative_to(R).as_posix() for g in 'ST' for p in (R/g).glob('*.jpg')}
batch=rd(V/'batch.json');required={'S02B':474,'S06':1002,'T05':1130,'T06':1249,'T08':1356,'T12':1632}
assert batch['requested']==required and set(batch['completed'])==set(required) and batch['sha256']==rd(V/'one_ready.json')['validated_sha256']
assert sha(R/batch['project'])==batch['sha256']
for it in batch['items']:
 k=it['id'];assert it['batch_ok'] and it['project_sha256']==batch['sha256'] and it['blender_frame']==required[k] and it['sha256']==results[k]['sha256']
 results[k].update(project_sha256=it['project_sha256'],timeline_frame=it['timeline_frame'],new_render=True)
assert results['S06']['jets']==4 and all(results[k]['fleet_size']==(23 if k=='T12' else 15) for k in ('T05','T06','T08','T12'))
web=rd(V/'webcheck.json') if (V/'webcheck.json').is_file() else {};web_ok=web.get('decoded')==len(results) and web.get('errors')==[] and {x['hash'] for x in web['records']}==digests
held=rd(V/'scope.json')['held'];assert set(held).isdisjoint(results)
missing=[k for k in keys if k not in results and k not in held]
status=dict(updated=dt.datetime.now().isoformat(),complete=not missing and not held and web_ok and not review,active_scope_complete=not missing and web_ok and not review,held=held,missing=missing,offline_page=web_ok,technical_measures=results,review_flags=review,visual='未人工逐图签认',input_hashes_unchanged=True)
write('technical.json',json.dumps(status,indent=2,ensure_ascii=False));print('QA',len(results),'web',web_ok,'missing',missing,'flags',review,flush=True)
lines=['# 雪线巨拱 · 带材质定稿候选，未定稿','',f'自主片与货车的 12 个现用镜头中，已实测 {len(results)} 张。逐镜视觉验收和用户签认待完成。','', '原图为 1024 × 576 的独立 JPEG。主片按镜内帧 F、总帧 G 从 1 计，货车按 R4 的 G 从 0 计。点击审片页的原图或渲染记录可核查。','','|镜号|帧位|工程帧|字节|亮度 5% / 50% / 95%|','|---|---|---:|---:|---|']
for it in m['items']:
 k=it['id'];z=results.get(k)
 if z:lines.append(f"|{k}|{it['frame']}|{it['blender_frame']:.4f}|{it['bytes']}|"+' / '.join(map(str,z['frame']['p05_50_95']))+'|')
lines+=['','## 核验范围','', '主工程、塔座、输入文件和交接单已复核哈希。主片外景采用原工程材质和冷雾。S03、S04、S06 按原航线指定时刻定格。货车与飞机均使用 S02 建筑和天光。Centre 提供路面、门洞与标牌，R6 提供车队和原机位。','', '本轮从同一版主工程补渲 S02B、S06、T05、T06、T08、T12。S01、S02、S03、T09 沿用合并前已出图，S04、S05 沿用加长段接入前主工程出图。S02B 仅放行正式机位 F234。V5 加长备选停渲。保留原 S03。未采用临时 34 帧。Blender 5.2.4 读取 503.31 文件有版本兼容提示。未回存。运动风向、连续性和视觉效果待验。']
if 'T09' in results:lines+=['', 'T09 门洞区域 5%、50%、95% 亮度为 '+str(results['T09']['portal']['p05_50_95'])+'。门楣接近黑色的像素占 '+str(results['T09']['lintel']['black_percent'])+'%。接缝和遮挡仍需放大核对。']
lines+=['','离线审片页测试'+('通过。' if web_ok else '待通过。'),*review]
write('report.md','\n'.join(lines));assert status['active_scope_complete'],(missing,review,web_ok)

