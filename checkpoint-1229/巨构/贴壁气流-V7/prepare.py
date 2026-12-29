from pathlib import Path
import json,hashlib,shutil
P=Path(__file__).resolve().parent
A=P.parent/'贴壁气流-V6'/'二调'
B=P.parent/'贴壁气流-V5'
old=Path('D:/巨构查阅/贴壁气流-V6-5857916/二调-分散版')
dst=Path('D:/巨构查阅/贴壁气流-V7-5857916')
def digest(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
if not (P/'before.json').exists():
 paths=sorted([*old.rglob('*.mp4'),*old.glob('*.blend'),*A.glob('*.py'),*A.glob('V6_*.mp4'),*[A/k for k in ('domains.json','routes.npy','routes.exr','eddies.png','noise.npy')],*old.parent.parent.glob('贴壁气流-V5-5857916/*V5.blend')])
 hashes={str(p):digest(p) for p in paths}
 (P/'before.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=1),encoding='utf8')
for f in ('routes.npy','routes.exr','eddies.png','noise.npy','regions.py','matchfinal.py'):
 shutil.copyfile(A/f,P/f)
def load(f):return (A/f).read_text(encoding='utf-8-sig')
def write(f,s): (P/f).write_text(s,encoding='utf8')
def change(s):return s.replace('SL06','SL07').replace('SL_AIR_06','SL_AIR_07').replace('V6B','V7').replace('V6','V7')
s=load('model.py').replace('A=P.parent',"A=P.parent/'贴壁气流-V6'/'二调'").replace("A.parent/","P.parent/").replace("贴壁气流-V6-5857916/二调-分散版","贴壁气流-V7-5857916").replace("items=read(P/'domains.json')","items=read((P if (P/'domains.json').exists() else A)/'domains.json')").replace('SL_AIR_06','SL_AIR_07').replace('V6B','V7')
write('model.py',s)
s=change(load('review.py')).replace('149.*style.w','149.*style.w*tune.w').replace('118.*style.w','118.*style.w*tune.w')
s=s.replace("  instances.append(",'''  wy=e['wy']*(1.+adj*(e.get('width',1.)-1.))
  wz=e['wz']*(1.+adj*(e.get('height',1.)-1.))
  grain=1.+adj*(e.get('texture',1.)-1.)
  instances.append(''').replace("*D[:2],e['wy'],e['wz'],","*D[:2],wy,wz,").replace("adj*e.get('lag',0),0]","adj*e.get('lag',0),grain]")
s=s.replace("program['spacing'].value=float(os.environ.get('STEP','1.45'","program['spacing'].value=float(os.environ.get('STEP','1.45'")
write('review.py',s)
s=change(load('kit.py')).replace("ry=mul(prop('sl_ry'),add", """def shape(key):
 return add(1.,mul(weight,sub(prop('sl_'+key),1.)))
grain_scale=shape('texture')
ry=mul(prop('sl_ry'),shape('width'),add""").replace("rz=mul(prop('sl_rz'),add","rz=mul(prop('sl_rz'),shape('height'),add")
s=s.replace('mul(149.,unit)','mul(149.,unit,grain_scale)').replace('mul(118.,unit)','mul(118.,unit,grain_scale)')
s=s.replace("e['wy']*(6.4+11.2*r)","e['wy']*max(1.,e['width'])*(6.4+11.2*r)").replace("e['wz']*(4.5+8.7*r)","e['wz']*max(1.,e['height'])*(4.5+8.7*r)")
s=s.replace(" ob['编号']=e['no']", """ ob['编号']=e['no']
 ob['宽度档']=e['tier']
 ob['横截面']=e['label']""").replace("dict(length=e['L'],","dict(width=e['width'],height=e['height'],texture=e['texture'],length=e['L'],")
s=s.replace("layer['说明']='整组追加。","layer['说明']='V7 六档宽窄。按对象查看宽度档、sl_width、sl_height。沿用 V6B 雾源和中心线。整组追加。")
write('kit.py',s)
s=change(load('assemble.py')).replace('保留原 183 条路径。','沿用 V6B 的 287 个雾域及其路径。雾带分为六档宽窄，每股雾的属性记录宽度档、sl_width、sl_height。').replace('8 股原样外移。','8 股仍在外移位置。')
write('assemble.py',s)
s=change(load('verify.py')).replace("dict(head=e.get('head',1.)", "dict(width=e['width'],height=e['height'],texture=e['texture'],head=e.get('head',1.)").replace(" fprints.append([o['sl_head']", """ assert o['宽度档']==e['tier'] and o['横截面']==e['label']
 fprints.append([o['sl_width'],o['sl_height'],o['sl_texture'],o['宽度档']])
 fprints.append([o['sl_head']""")
write('verify.py',s)
s=change(load('native.py')).replace('s.cycles.samples=10','s.cycles.samples=7').replace("('water',760),('convoy',752),","").replace("('valley',797),('flank',765),","('flank',765),").replace("('cross',800),","")
write('native.py',s)
s=change(load('film.py')).replace("B/f'V5_", "A/f'V6_")
write('film.py',s)
s=change(load('deliver.py'))
write('deliver.py',s)
s=change(load('test_media.py')).replace("read(A/'before.json')","read(P/'before.json')").replace("'V5 unchanged'","'Sources unchanged'").replace("assert digest(f)==digest(B/f'V5_{k}.mp4')","assert digest(f)==digest(B/f'V5_{k}.mp4')==digest(A/f'V6_{k}.mp4')")
write('test_media.py',s)
print('ready', flush=True)
