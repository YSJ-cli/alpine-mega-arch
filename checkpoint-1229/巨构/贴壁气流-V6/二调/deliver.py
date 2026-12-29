from model import *
import subprocess as sp,shutil
from PIL import Image,ImageDraw,ImageFont
import numpy as np
clips=DST/'分镜';clips.mkdir(exist_ok=True)
for i,(k,_,n,name) in enumerate(shots):
 src=P/('V6_'+k+'.mp4')
 shutil.copy2(src,clips/('%02d_%s.mp4'%(i+1,name)))
def combine(title,ids):
 seq=[shots[i]for i in ids]
 txt=P/'sequence.txt'
 txt.write_text(''.join("file 'V6_%s.mp4'\n"%k for k,_,_,_ in seq))
 path=DST/(title+'.mp4')
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-f','concat','-safe','0','-i',str(txt),'-c','copy','-movflags','+faststart',str(path)],check=True)
 data=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,duration,nb_frames','-of','json',str(path)]))['streams'][0]
 assert int(data['nb_frames'])==sum(t[2] for t in seq)
 assert data['r_frame_rate']=='30/1' and data['width']==1600 and data['height']==900
 print(title,data,flush=True)
 proc=sp.run(['ffmpeg','-threads','3','-v','error','-i',str(path),'-an','-vf','scale=480:270:flags=area','-threads','2','-f','framemd5','-'],capture_output=True,check=True)
 digests=[v.split(',')[-1].strip() for v in proc.stdout.decode().splitlines() if not v.startswith('#')]
 assert not proc.stderr and len(digests)==len(set(digests))==int(data['nb_frames'])
 print('decode',len(digests),len(set(digests)),flush=True)
 return data
seq=[11,10,9,7,8,0,1,2,3,4,5,6]
res=[combine('雪雾V6B_塔身与全景_原速联看',[2,6,1,3,5,8]),combine('雪线巨拱_全景雪雾V6B_十二镜',seq)]
(P/'decode.json').write_text(json.dumps(res))

