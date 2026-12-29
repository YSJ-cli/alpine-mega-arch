from model import *
import numpy as np, subprocess as sp
from PIL import Image, ImageDraw, ImageFont
import sys
prev='V5' if 'v5' in sys.argv else 'V6'
out=DST/(prev+'_与_V6B_移位同帧对比.mp4')
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def digits(n):return ImageFont.truetype('C:/Windows/Fonts/consola.ttf',n)
def source(path):
 return sp.Popen(['ffmpeg','-v','error','-threads','1','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-threads','1','-'],stdout=sp.PIPE)
enc=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1600x900','-r','30','-i','-','-an','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','3','-c:v','libx264','-preset','veryfast','-crf','14','-movflags','+faststart',str(out)],stdin=sp.PIPE)
bg='#0d1822';muted='#a5bbca';paper='#e2ecf3';accent='#9ce2e5'
t1=font(23,True);t2=font(18);t3=digits(21);t4=font(17)
# In a wide shot, the upper pair is uncropped and the lower pair is a 1:1 detail.
order=[(2,324,90),(6,441,260),(1,275,224),(3,490,269),(5,444,248),(8,234,64)]
for j,(sid,x,y) in enumerate(order):
 k,st,n,name=shots[sid];overview=True
 a=source((B if prev=='V5' else A)/f'{prev}_{k}.mp4');b=source(P/f'V6_{k}.mp4')
 im=Image.new('RGB',(1600,900),bg);d=ImageDraw.Draw(im)
 for q,(label,title) in enumerate([(prev,'原版' if prev=='V5' else '首版'),('V6B','分散版')]):
  l=4+q*800
  d.text((l+14,24),label,font=t1,anchor='lm',fill=accent if q else paper)
  d.text((l+93,24),title,font=t2,anchor='lm',fill=paper)
  d.text((l+775,24),f'{sid+1:02d}   /   {name}',font=t2,fill=muted,anchor='rm')
  if overview:
   d.text((l+14,513),'局部放大',font=t4,anchor='lm',fill=muted)
   d.line((l+105,513,l+790,513),fill='#304151')
 d.text((17,876),'雪线巨拱    /    雪雾',font=t2,anchor='lm',fill=paper)
 d.text((800,876),'同帧同步     ·     原速     /     30 FPS',font=t4,anchor='mm',fill=muted)
 for i in range(n):
  for q,v in enumerate([a,b]):
   raw=v.stdout.read(1600*900*3);assert len(raw)==1600*900*3
   pic=Image.frombytes('RGB',(1600,900),raw)
   l=4+800*q
   if overview:
    im.paste(pic.resize((792,446),Image.Resampling.LANCZOS),(l,48))
    im.paste(pic.crop((x,y,x+792,y+314)),(l,534))
   else:im.paste(pic.crop((x,y,x+792,y+800)),(l,48))
  d.rectangle((1300,852,1599,899),fill=bg)
  d.text((1580,877),'F %04d'%(i+st),font=t3,anchor='rm',fill=paper)
  d.rectangle((4,849,1595,851),fill='#273d4b');d.rectangle((4,849,int(4+1591*(i+1)/n),851),fill='#76b4bf')
  enc.stdin.write(im.tobytes())
  if st+i==(797 if k=='valley' else 752):im.save(P/f'pair-{prev}-{k}.jpg',quality=97,subsampling=0)
 assert a.wait()==0 and b.wait()==0
 print(k,st,n,flush=True)
enc.stdin.close();assert enc.wait()==0
print(out,flush=True)

