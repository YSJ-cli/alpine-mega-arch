from model import *
import subprocess as sp,shutil
from PIL import Image,ImageDraw,ImageFont
import numpy as np
clips=DST/'分镜';clips.mkdir(exist_ok=True)
for i,(k,_,n,name) in enumerate(shots):
 src=P/('V5_'+k+'.mp4')
 shutil.copy2(src,clips/('%02d_%s.mp4'%(i+1,name)))
def combine(title,ids):
 seq=[shots[i]for i in ids]
 txt=P/'sequence.txt'
 txt.write_text(''.join("file 'V5_%s.mp4'\n"%k for k,_,_,_ in seq))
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
res=[combine('雪线巨拱_全景雪雾V5_十二镜',seq),combine('雪雾V5_新增五镜',seq[:5]),combine('雪雾V5_原七镜',seq[5:])]
(P/'decode.json').write_text(json.dumps(res))
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def board():
 w,h=800,450
 sheet=Image.new('RGB',(2*w+44,3*h+148),(13,22,32));d=ImageDraw.Draw(sheet)
 d.text((16,14),'雪线巨拱    /    全景雪雾',font=font(27,True),fill='#e3ecf2')
 d.text((2*w+27,20),'V5     ·     50%     /     75°',anchor='rt',font=font(22),fill='#a7bed1')
 for i,(id,f)in enumerate([(11,87),(10,62),(9,794),(7,711),(8,797),(0,752)]):
  k,_,_,name=shots[id];x=16+(i%2)*(w+12);y=65+(i//2)*(h+28)
  im=Image.open(P/f'look-{k}-{f:04}.jpg')
  sheet.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
  d.text((x+2,y+h+2),name,font=font(15),fill='#c7d9e7')
  d.text((x+w-2,y+h+4),'F %04d'%f,font=font(14),fill='#9ab2c7',anchor='rt')
 sheet.save(DST/'雪雾V5_近景与环境.jpg',quality=96,subsampling=0)
def compare():
 w,h=1016,490
 canvas=Image.new('RGB',(w*2+48,h*3+111),(14,23,33));d=ImageDraw.Draw(canvas)
 for i,txt in enumerate(['V4     /     原气流','V5     /     雪雾     ·     50%']):
  d.text((16+i*(w+16),12),txt,font=font(25,True),fill='#dce8ee')
 for j,(k,f,x,y) in enumerate([('flank',752,400,90),('arch',752,175,405),('crown',800,333,320)]):
  for i,dr in enumerate((V,P)):
   im=Image.open(dr/f'look-{k}-{f:04}.jpg').crop((x,y,x+w,y+h))
   canvas.paste(im,(16+i*(w+16),59+j*(h+16)))
 canvas.save(DST/'雪雾V5_同帧对比.jpg',quality=97,subsampling=0)
board();compare()

