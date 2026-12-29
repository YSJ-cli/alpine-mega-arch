from model import *
from PIL import Image, ImageDraw, ImageFont
from regions import zones
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
t=font(25,True);a=font(19);c=font(18)
bg='#0d1822';muted='#b4cbd7';paper='#e2ecf3';teal='#9ce2e5'
def make(ids,fn):
 w,h=1000,562
 sheet=Image.new('RGB',(2048,80+(h+52)*len(ids)),bg)
 d=ImageDraw.Draw(sheet)
 for q,label in enumerate(['V5    /    原版','V6    /    塔身减雾']):
  d.text((18+q*1016,20),label,font=t,fill=paper if not q else teal)
 for j,(i,f,x,y) in enumerate(ids):
  k,st,n,name=shots[i];yy=66+j*(h+52)
  for q,dir in enumerate([B,P]):
   xx=16+q*1016
   im=Image.open(dir/f'look-{k}-{f:04}.jpg')
   if x is None:im=im.resize((w,h),Image.Resampling.LANCZOS)
   else:im=im.crop((x,y,x+w,y+h))
   sheet.paste(im,(xx,yy))
   d.text((xx+2,yy+h+10),f'{i+1:02d}    {name}',font=a,fill=muted)
   d.text((xx+w-4,yy+h+12),('全景' if x is None else '局部')+f'    /    F {f:04d}',anchor='rt',font=c,fill=muted)
 sheet.save(DST/fn,quality=97,subsampling=0)
make([(2,752,300,146),(6,752,None,None),(1,800,207,182),(3,800,330,274)],'雪雾V6_塔腰与全景_同帧图.jpg')
make([(9,752,None,None),(10,62,None,None),(11,87,None,None)],'雪雾V6_近景复核.jpg')

