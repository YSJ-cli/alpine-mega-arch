import os
os.environ['STEPPIX']='5'
os.environ['STEP']='2.25'
import review as r
from review import *
from regions import zones
items[:]=read(A/'domains.json')
used=[0,1,2,3,5,6,10,11,12,13]
weights=[];labels=[]
for k,st,n,name in shots:
 if k in ('camp','explorer','convoy','water'):continue
 camera(k,lambda e:e['group'] in used)
 data=np.frombuffer(buf.read(),dtype='f').reshape(-1,28)[:r.count].copy()
 frames=[713,752,800] if k!='valley' else [748,797,839]
 x,y,X,Y=[int(a/scale) for a in zones.get(k,(340,180,1260,720))]
 detail=np.zeros((len(items),len(frames),3))
 r.count=1
 for row in data:
  idx=int(row[16]*len(items))
  buf.write(row.tobytes())
  for j,f in enumerate(frames):
   draw(f)
   q=1-np.exp(-alpha())
   detail[idx,j]=[q.sum(),q[y:Y,x:X].sum(),q[:,:94].sum()+q[:,-94:].sum()]
 weights.append(detail)
 labels.append(k);print(k,len(data),np.round(detail.sum(axis=0)[:,0]),flush=True)
np.savez(P/'weights.npz',data=weights,labels=labels)
