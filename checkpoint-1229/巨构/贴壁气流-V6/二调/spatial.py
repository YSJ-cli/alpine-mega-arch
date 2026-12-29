from review import *
import review as v
from regions import zones
from scatter import src,move,write,D,C
assert scale==10
ids=['waist','flank','crown','wide','cross','valley','arch','table']
cand=items[len(src):]
n=len(cand);K=len(ids)
dat=np.zeros((n,K,18,32),'f')
maxp=np.zeros((n,K),'f')
pre=np.zeros((K,18,32),'f')
R=np.random.default_rng(532238)
for j,k in enumerate(ids):
 camera(k)
 raw=np.frombuffer(buf.read(),dtype='f').reshape(-1,28)[:v.count].copy()
 ix=np.round(raw[:,16]*len(items)-.5).astype(int)
 def render(row):
  v.count=len(row);buf.write(row.tobytes())
  draw(752);q=1-np.exp(-alpha());draw(800);p=1-np.exp(-alpha())
  return ((p+q)*.5).reshape(18,5,32,5).mean((1,3)),max(q.max(),p.max())
 pre[j],_=render(raw[ix<len(src)])
 for i,b in zip(ix,raw):
  if i>=len(src):dat[i-len(src),j],maxp[i-len(src),j]=render(b[None])
 print(k,round(pre[j].mean(),4), (maxp[:,j]>.08).sum(),flush=True)
np.savez('projection.npz',dat=dat,maxp=maxp,pre=pre)

