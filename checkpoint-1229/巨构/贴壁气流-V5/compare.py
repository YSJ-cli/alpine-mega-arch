from model import *
import numpy as np
from PIL import Image,ImageFont,ImageDraw
import subprocess as sp
W,H=1920,650
out=DST/'雪雾V5_同帧动态对比.mp4'
writer=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-an','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','3','-c:v','libx264','-preset','veryfast','-crf','15','-movflags','+faststart',str(out)],stdin=sp.PIPE)
def openclip(path):
 return sp.Popen(['ffmpeg','-v','error','-threads','1','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-threads','1','-'],stdout=sp.PIPE)
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
im=Image.new('RGB',(W,H),(12,21,31));d=ImageDraw.Draw(im)
d.text((20,13),'V4    原气流',font=font(26,True),fill='#d3dce7')
d.text((W//2+22,13),'V5    雪雾    /    50%',font=font(26,True),fill='#e2effc')
count=0
for j,x,y in [(2,368,103),(0,128,360),(3,340,290)]:
 k,st,num,name=shots[j]
 left=openclip(V/('V4_'+k+'.mp4'));right=openclip(P/('V5_'+k+'.mp4'))
 d.rectangle((0,592,W,649),fill=(12,21,31))
 d.text((21,604),'雪线巨拱     /     '+name,font=font(21),fill='#bbcedf')
 d.text((W-22,606),'75°     /     30 FPS',anchor='rt',font=font(19),fill='#a8c5d8')
 for i in range(num):
  for h,p in enumerate([left,right]):
   ar=np.frombuffer(p.stdout.read(1600*900*3),dtype=np.uint8).reshape(900,1600,3)
   im.paste(Image.fromarray(ar[y:y+534,x:x+951]),(6+h*958,57))
  writer.stdin.write(im.tobytes());count+=1
 assert left.wait()==right.wait()==0
 print(name,count,flush=True)
writer.stdin.close();assert writer.wait()==0
r=sp.run(['ffmpeg','-threads','2','-v','error','-i',str(out),'-f','null','-'],capture_output=True,check=True)
assert not r.stderr
print(count,'ok',flush=True)
