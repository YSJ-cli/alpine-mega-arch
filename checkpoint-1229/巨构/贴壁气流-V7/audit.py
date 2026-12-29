from model import *
from regions import zones
from collections import Counter
import numpy as np
from PIL import Image
ref=read(A/'domains.json')
assert np.array_equal(np.load(P/'routes.npy'),np.load(A/'routes.npy'))
for a,b in zip(ref,items):
 assert all(b[k]==a[k] for k in a if k not in ('lo','hi')) and factor(a)==factor(b)
 if b['group'] in (4,7,8,9,14):assert b['width']==b['height']==b['texture']==1.
for group in (1,2):assert {e['tier']for e in items if e['group']==group}==set(range(1,7))
levels=[]
for i in range(7):
 e0=[e for e in items if e['tier']==i]
 w=np.array([e['width']for e in e0])
 levels.append(dict(level=i,name=e0[0]['label'],count=len(e0),width=[float(w.min()),float(np.median(w)),float(w.max())]))
print('counts',[l['count']for l in levels])
results={}
for k,st,n,name in shots:
 x,y,X,Y=zones.get(k,(340,180,1260,720))
 rows=[]
 for f in ((713,752,800) if platepath(k)==V else (st+12,st+61,st+103)):
  fn=f'tau-{k}-{f:04}.npy'
  q=np.stack([1-np.exp(-np.load(folder/fn).astype('f'))for folder in (A,P)])
  sides=np.concatenate([q[:,:,:470],q[:,:,1130:]],axis=2)
  mean=lambda x:x.mean((1,2),dtype='f8')
  a,b=q
  crop=q[:,y:Y,x:X]
  planes=q.reshape(2,9,100,16,100).mean((2,4))
  ims=np.stack([np.array(Image.open(folder/f'look-{k}-{f:04}.jpg')).astype('i2')for folder in (A,P)])
  rgb=np.abs(ims[1]-ims[0]).mean(2)
  rows.append([mean(q),mean(crop),mean(sides>.05),mean(planes>.02),mean(q>.3),[float(abs(a-b).mean()),float(abs(crop[0]-crop[1]).mean())],[float((rgb>3).mean()),float((rgb>9).mean())]])
  if k in ('water','convoy','camp','explorer'):print(k,f,'max delta',float(abs(a-b).max()),float(rgb.max()))
 m=np.mean(rows,axis=0)
 print(k,'full core sides blocks >30 delta rgb',np.round(m*100,2).tolist(),flush=True)
 results[k]=dict(region=[x,y,X,Y],mean=m.tolist(),frames=np.array(rows).tolist())
(P/'audit.json').write_text(json.dumps(dict(levels=levels,rows=['opacity full','opacity core','sides gt .05','100px blocks gt .02','gt .30','absolute delta full / core','pixel change over 3 / 9 levels'],data=results),ensure_ascii=False,indent=1),encoding='utf8')


