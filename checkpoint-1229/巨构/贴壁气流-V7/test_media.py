from model import *
from pathlib import Path
import hashlib,subprocess as sp,os
def digest(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def md5s(p,frames):
 cmd=['ffmpeg','-nostdin','-v','error','-xerror','-threads','3','-i',str(p),'-an','-vf','scale=400:225:flags=area','-threads','2','-f','framemd5','-']
 proc=sp.run(cmd,capture_output=True,check=True)
 data=[v.split(',')[-1].strip() for v in proc.stdout.decode().splitlines() if not v.startswith('#')]
 assert not proc.stderr and len(data)==len(set(data))==frames,(p,len(data),len(set(data)))
 return data
def probe(path,n):
 s=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,duration,nb_frames','-of','json',str(path)]))['streams'][0]
 assert int(s['nb_frames'])==n and s['r_frame_rate']=='30/1' and s['width']==1600 and s['height']==900
 return dict(s,bytes=path.stat().st_size)
manifest={};fullseq=[];total=0
for i in [11,10,9,7,8,0,1,2,3,4,5,6]:
 k,_,n,title=shots[i]
 f=DST/'分镜'/('%02d_%s.mp4'%(i+1,title))
 assert digest(f)==digest(P/f'V7_{k}.mp4')
 r=probe(f,n)
 if i in (7,9,10,11):
  assert digest(f)==digest(B/f'V5_{k}.mp4')==digest(A/f'V6_{k}.mp4')
  r['V5_byte_equal']=True
 manifest[f.name]=r;total+=n
print('checked all segments',total,flush=True)
for video in sorted(DST.glob('*.mp4')):
 n=1680 if '十二镜' in video.name else 885
 info=probe(video,n)
 hashes=md5s(video,n)
 info['unique_decoded_frames']=len(set(hashes))
 if n==1680:
  ref=md5s(Path('D:/巨构查阅/贴壁气流-V5-5857916/雪线巨拱_全景雪雾V5_十二镜.mp4'),1680)
  assert hashes[:525]==ref[:525]
  info['near_and_water_frames_match']=525
 manifest[video.name]=info
 print(video.name,info,flush=True)
(P/'media.json').write_text(json.dumps(manifest,indent=1,ensure_ascii=False),encoding='utf8')
before=read(P/'before.json')
checked={f:digest(Path(f))==h for f,h in before.items()}
assert all(checked.values())
(P/'unchanged.json').write_text(json.dumps(checked,ensure_ascii=False,indent=1),encoding='utf8')
print('Sources unchanged',len(checked),flush=True)

