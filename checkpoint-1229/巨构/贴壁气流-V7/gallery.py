from sync import *
import numpy as np
def save(im,name):
 for quality in (95,92,89,86,83,80):
  target=DST/(name+'.jpg')
  im.save(target,quality=quality,subsampling=0,optimize=True)
  if target.stat().st_size<985000:break
 assert 0<target.stat().st_size<1000000
 print(name,im.size,quality,target.stat().st_size,flush=True)
for sid,x,y in overview:
 k,st,n,name=shots[sid];f=797 if k=='valley' else 752
 im,d=image_pair(sid,x,y)
 for j,parent in enumerate([A,P]):
  insert(im,d,j,Image.open(parent/f'look-{k}-{f:04}.jpg'),x,y)
 counter(d,st,n,f-st)
 save(im,'同帧_%02d_%s'%(sid+1,name))
for mask in [False,True]:
 sheet=Image.new('RGB',(1600,1048),bg)
 d=ImageDraw.Draw(sheet)
 for j,(version,title) in enumerate(labels):
  x=j*800
  d.text((x+22,31),version,font=font(31,True),anchor='lm',fill=accent if j else paper)
  d.text((x+118,32),title,font=font(22),anchor='lm',fill=paper)
  d.text((x+777,32),'独立雾层' if mask else '雪线巨拱',font=font(19),fill=muted,anchor='rm')
 for i,(k,fx,fy,code,title)in enumerate([('crown',530,154,4,'塔冠上下'),('flank',310,385,3,'侧看塔腰')]):
  y=64+i*493
  for j,parent in enumerate([A,P]):
   l=j*800+4
   if mask:
    a=1-np.exp(-np.load(parent/f'tau-{k}-0752.npy').astype('f'))
    a=np.clip(a[fy:fy+438,fx:fx+792]*2.1,0,1)**.7
    col=np.array([11.,21.,31.])+a[:,:,None]*np.array([219.,222.,222.])
    pic=Image.fromarray(col.round().astype('uint8'))
   else:
    pic=Image.open(parent/f'look-{k}-0752.jpg').crop((fx,fy,fx+792,fy+438))
   sheet.paste(pic,(l,y))
   d.text((l+15,y+463),f'{code:02d}    /    {title}',font=font(20),fill=paper,anchor='lm')
   d.text((l+776,y+463),'F 0752',font=t3,fill=muted,anchor='rm')
 save(sheet,'V6B_与_V7_雾层局部' if mask else 'V6B_与_V7_塔冠塔腰同帧')

