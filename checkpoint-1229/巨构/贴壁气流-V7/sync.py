from model import *
from PIL import Image,ImageFont,ImageDraw
import subprocess as sp
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def digits(n):return ImageFont.truetype('C:/Windows/Fonts/consola.ttf',n)
bg='#0c171f';muted='#b0c2d0';paper='#e8f0f5';accent='#92e2db'
t1=font(25,True);t2=font(18);t3=digits(21);t4=font(17)
overview=[(2,316,490),(6,464,210),(1,260,460),(3,540,200),(5,420,240),(8,140,240)]
labels=[('V6B','分散版'),('V7','六档宽窄')]
def image_pair(sid,x,y):
 k,st,n,name=shots[sid]
 im=Image.new('RGB',(1600,900),bg);d=ImageDraw.Draw(im)
 for q,(label,title) in enumerate(labels):
  l=4+q*800
  d.text((l+13,23),label,font=t1,anchor='lm',fill=accent if q else paper)
  d.text((l+96,24),title,font=t2,anchor='lm',fill=paper)
  d.text((l+777,24),f'{sid+1:02d}    /    {name}',font=t2,fill=muted,anchor='rm')
  d.text((l+13,513),'局部原尺寸',font=t4,anchor='lm',fill=muted)
  d.line((l+122,513,l+786,513),fill='#314553')
 d.text((17,876),'雪线巨拱    /    贴壁雪雾',font=t2,anchor='lm',fill=paper)
 d.text((800,876),'同帧对比     ·     原速     /     30 FPS',font=t4,anchor='mm',fill=muted)
 return im,d
def insert(im,d,i,src,x,y):
 l=4+800*i
 im.paste(src.resize((792,446),Image.Resampling.LANCZOS),(l,48))
 im.paste(src.crop((x,y,x+792,y+314)),(l,534))
 for dx,dy in [(0,0),(1,0),(0,1),(1,1)]:
  a=l+int((x+dx*792)*792/1600);c=48+int((y+dy*314)*446/900)
  pts=[(a+9*(1-2*dx),c),(a,c),(a,c+9*(1-2*dy))]
  d.line(pts,fill='#26353e',width=3)
  d.line(pts,fill=paper,width=1)
def counter(d,st,n,i):
 d.rectangle((1300,852,1599,899),fill=bg)
 d.text((1580,877),'F %04d'%(i+st),font=t3,anchor='rm',fill=paper)
 d.rectangle((4,849,1595,851),fill='#273d4b');d.rectangle((4,849,int(4+1591*(i+1)/n),851),fill='#76b4bf')
def decode(path):
 return sp.Popen(['ffmpeg','-v','error','-threads','1','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-threads','1','-'],stdout=sp.PIPE)
def movie():
 out=DST/'V6B_与_V7_六档宽窄同帧对比.mp4'
 enc=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1600x900','-r','30','-i','-','-an','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','3','-c:v','libx264','-preset','veryfast','-crf','14','-movflags','+faststart',str(out)],stdin=sp.PIPE)
 for sid,x,y in overview:
  k,st,n,name=shots[sid];im,d=image_pair(sid,x,y)
  src=[decode(A/f'V6_{k}.mp4'),decode(P/f'V7_{k}.mp4')]
  for i in range(n):
   for j,reader in enumerate(src):
    raw=reader.stdout.read(1600*900*3);assert len(raw)==1600*900*3
    insert(im,d,j,Image.frombytes('RGB',(1600,900),raw),x,y)
   counter(d,st,n,i)
   enc.stdin.write(im.tobytes())
  assert all(p.wait()==0 for p in src)
  print(k,n,flush=True)
 enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':movie()
